"""선택한 2안의 분류 및 유형별 비서 그래프."""
import json
import os
import re
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Annotated, TypedDict

from dotenv import dotenv_values
from fastmcp import Client
from fastmcp.client.group import ClientGroup
from fastmcp.client.transports import StdioTransport
from langchain.agents import create_agent
from langchain.agents import AgentState
from langchain.agents.middleware import wrap_tool_call
from langchain.mcp import MCPAdapter
from langchain_core.messages import AIMessage, ToolMessage, SystemMessage
from langchain_typesafe import Choice, TypeSafeClassifier
from langchain_upstage import ChatUpstage
from langgraph.graph import START, END, StateGraph
from langgraph.graph.message import add_messages
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from tool_policy import build_approval, select_tools, reaction_allowed

HERE = Path(__file__).resolve().parent


class State(TypedDict, total=False):
    messages: Annotated[list, add_messages]
    request_type: str
    recommendation: str
    target_channel_id: str
    read_message_ids: list[tuple[str, str]]


CHOICE = Choice(
    instructions="현재 요청을 분류하라. '방금 추천한 내용'처럼 기존 내용을 다시 보내는 요청은 디스코드다. 새 추천을 만들면서 보내 달라는 경우만 추천·발송이다.",
    criteria={
        "일정·할 일": "할 일 CRUD, 공휴일, 남은 날, 전송 없는 추천",
        "디스코드": "채널 조회와 요약 또는 이미 정해진 내용의 전송. 방금 추천한 내용을 다른 채널에 보내기도 포함",
        "추천·발송": "할 일을 새로 추천해 달라는 요청과 디스코드 전송을 동시에 요청",
        "일반 대화": "인사와 잡담",
        "자료 조사": "유튜브 영상 검색과 검색한 영상의 채널 공유",
        "이미지 만들기": "그림, 배너, 이미지 생성",
    },
)


class ToolState(AgentState):
    read_message_ids: list[tuple[str, str]]
    target_channel_id: str
    recommendation: str


@asynccontextmanager
async def connect(todo_db=None, checkpoint_db=None):
    import sys
    sys.path.insert(0, str(HERE.parent / "utils"))
    from env_tools import find_env
    values = dotenv_values(find_env(HERE))
    settings = json.loads((HERE / "mcp.json").read_text(encoding="utf-8"))["mcpServers"]
    clients = {}
    for name, setting in settings.items():
        env = {"DISCORD_TOKEN": values["DISCORD_TOKEN"]} if name == "discord" else {}
        if name == "assistant" and values.get("YOUTUBE_API_KEY"):
            env["YOUTUBE_API_KEY"] = values["YOUTUBE_API_KEY"]
        if name == "assistant":
            env["DISCORD_TOKEN"] = values["DISCORD_TOKEN"]
        if name == "assistant" and todo_db:
            env["ASSISTANT_TODO_DB_PATH"] = str(todo_db)
        clients[name] = Client(StdioTransport(**setting, cwd=str(HERE), env=env),
                               timeout=240 if name == "image" else 90)
    async with MCPAdapter(ClientGroup(clients)) as adapter:
        tools = select_tools(await adapter.list_tools())
        async with AsyncSqliteSaver.from_conn_string(str(checkpoint_db or HERE / "checkpoint.db")) as saver:
            yield build_graph(tools, values, saver), tools


def build_graph(tools, values, saver):
    alert_id = values.get("DISCORD_ALERT_CHANNEL_ID", "")
    solar = ChatUpstage(model="solar-mini-4-5", api_key=values["UPSTAGE_API_KEY"],
                        base_url="https://api.upstage.ai/v1", temperature=0)
    jev = TypeSafeClassifier(model="jev", api_key=values["TIMELY_API_KEY"],
                             base_url="https://api.timelyrouter.ai")

    @wrap_tool_call
    async def track_reads(request, handler):
        call = request.tool_call
        if call["name"] in ("discord_send_message", "assistant_send_file"):
            target = request.state.get("target_channel_id")
            if target and call["args"].get("channelId") != target:
                return ToolMessage(content="요청한 대상 채널과 전송 채널이 다릅니다.",
                                   tool_call_id=call["id"])
        if call["name"] == "discord_add_reaction":
            if (not request.state.get("target_channel_id")
                or call["args"].get("channelId") != request.state["target_channel_id"]
                or not reaction_allowed(call["args"], request.state.get("read_message_ids", []))):
                return ToolMessage(content="이번 요약에서 읽은 메시지의 👀 반응만 허용합니다.",
                                   tool_call_id=call["id"])
        result = await handler(request)
        if (call["name"] == "discord_read_messages" and isinstance(result, ToolMessage)
            and result.status != "error"
            and call["args"].get("channelId") == request.state.get("target_channel_id")):
            ids = re.findall(r"ID: (\d+)", str(result.content))
            pairs = [(call["args"]["channelId"], mid) for mid in ids]
            from langgraph.types import Command
            return Command(update={"messages": [result], "read_message_ids": pairs})
        return result

    def agent(names, prompt):
        chosen = [tool for tool in tools if tool.name in names]
        return create_agent(solar, chosen, state_schema=ToolState,
            system_prompt=f"오늘은 {date.today()}. {prompt} 도구 결과로만 사실을 확인한다. "
                          f"연습 서버 guildId는 1584442902413709365이다. 알림 채널 ID는 {alert_id}. "
                          "서버 ID와 채널 ID를 구분한다. 삭제 도구가 없으면 삭제할 수 없다고 답한다.",
            middleware=[track_reads, build_approval(chosen, alert_id)])

    schedule = agent([t.name for t in tools if t.name.startswith("assistant_") and t.name not in ("assistant_search_videos", "assistant_send_file")],
                     "일정과 할 일을 처리한다.")
    discord = agent([t.name for t in tools if t.name.startswith("discord_")],
                    "디스코드 요청을 처리한다. "
                    "요청한 채널을 정확히 확인하고 요청한 줄 수대로 요약한다. 읽은 모든 메시지에 각각 👀 반응을 단다.")
    recommend = agent(["assistant_list_todos", "assistant_find_public_holidays",
                       "assistant_days_until"],
                      "역할은 할 일 추천 문장 작성뿐이다. 요청에 포함된 채널 이름은 다음 발송 노드가 처리한다. "
                      "채널을 조회하거나 전송을 시도하지 않는다. 최종 답은 채널에 게시할 추천 본문만 작성하고 "
                      "도구 제공 여부나 전송 가능 여부 안내를 포함하지 않는다.")
    sender = agent(["discord_send_message"], "앞에서 만든 추천을 요청된 채널에 정확히 한 번 전송한다.")
    research = agent(["assistant_search_videos", "discord_list_channels", "discord_send_message"],
                     "유튜브 영상을 검색하고 제목과 영상 URL을 정리한다. 요청받으면 대상 채널에 공유한다.")
    image = agent(["image_generate_image", "assistant_send_file"],
                  "설명에 맞는 이미지를 생성하고 저장 경로를 알려 준다. 파일 이름은 영문 숫자 하이픈으로 짓는다. "
                  "사용자가 채널 공유를 요청하면 생성 성공 도구 결과의 실제 PNG 경로로 assistant_send_file을 호출해 파일 자체를 첨부한다. "
                  "대상 채널이 생략된 공유 요청은 알림 채널을 사용한다. 생성 실패 시 경로를 전송하지 않는다.")

    async def classify(state):
        import asyncio
        import requests
        latest = next(msg.content for msg in reversed(state["messages"]) if msg.type == "human")
        def resolve_channel():
            headers = {"Authorization": f"Bot {values['DISCORD_TOKEN']}"}
            guilds = requests.get("https://discord.com/api/v10/users/@me/guilds", headers=headers, timeout=10)
            guilds.raise_for_status()
            matches = []
            for guild in guilds.json():
                if guild["id"] != "1584442902413709365":
                    continue
                channels = requests.get(f"https://discord.com/api/v10/guilds/{guild['id']}/channels",
                                        headers=headers, timeout=10)
                channels.raise_for_status()
                aliases = {"study": "공부", "alerts": "알림", "general": "일반", "news": "뉴스",
                           "guide": "이용안내", "schedule": "자동화일정", "project": "프로젝트",
                           "team-chat": "팀채팅", "tasks": "업무관리", "dev-log": "개발로그"}
                for channel in channels.json():
                    name = re.sub(r"^[^\w]+", "", channel["name"]).lower()
                    names = "|".join(map(re.escape, (name, aliases.get(name, name))))
                    if channel["type"] == 0 and (channel["id"] in latest or
                        re.search(rf"(?:^|\s|#)(?:{names})\s*채널", latest, re.I)):
                        matches.append(channel["id"])
            return matches[0] if len(matches) == 1 else ""
        result = await jev.ainvoke({"state": latest,
                                   "questions": {"유형": CHOICE}})
        kind = result.choices["유형"].choice
        target = await asyncio.to_thread(resolve_channel) if kind in ("디스코드", "추천·발송", "자료 조사", "이미지 만들기") else ""
        return {"request_type": kind,
                "recommendation": "", "target_channel_id": target, "read_message_ids": []}

    async def general(state):
        answer = await solar.ainvoke(state["messages"])
        return {"messages": [answer]}

    async def recommendation(state):
        instruction = SystemMessage(content="지금은 추천 작성 단계다. 등록된 할 일을 조회해 오늘 할 일 추천 본문만 작성하라.")
        result = await recommend.ainvoke({**state, "messages": [*state["messages"], instruction]})
        return {"messages": [message for message in result["messages"] if not isinstance(message, SystemMessage)],
                "recommendation": str(result["messages"][-1].content)}

    async def send_recommendation(state, config):
        if not state.get("target_channel_id") or not state.get("recommendation"):
            return {"messages": [AIMessage(content="추천을 보낼 채널을 이름이나 ID로 알려 주세요.")]}
        instruction = SystemMessage(content=(
            f"이번 발송의 확정 channelId는 {state['target_channel_id']}이다. "
            f"다음 추천 문장을 수정 없이 한 번 전송하라: {state['recommendation']}"
        ))
        result = await sender.ainvoke({**state, "messages": [*state["messages"], instruction]}, config)
        return {"messages": [message for message in result["messages"]
                             if not isinstance(message, SystemMessage)]}

    builder = StateGraph(State)
    builder.add_node("분류", classify)
    builder.add_node("일정·할 일", schedule)
    builder.add_node("디스코드", discord)
    builder.add_node("일반 대화", general)
    builder.add_node("할 일 추천", recommendation)
    builder.add_node("추천 발송", send_recommendation)
    builder.add_node("자료 조사", research)
    builder.add_node("이미지 만들기", image)
    builder.add_edge(START, "분류")
    builder.add_conditional_edges("분류", lambda s: s["request_type"], {
        "일정·할 일": "일정·할 일", "디스코드": "디스코드",
        "일반 대화": "일반 대화", "추천·발송": "할 일 추천",
        "자료 조사": "자료 조사", "이미지 만들기": "이미지 만들기"})
    builder.add_edge("할 일 추천", "추천 발송")
    for name in ("일정·할 일", "디스코드", "일반 대화", "추천 발송", "자료 조사", "이미지 만들기"):
        builder.add_edge(name, END)
    return builder.compile(checkpointer=saver)
