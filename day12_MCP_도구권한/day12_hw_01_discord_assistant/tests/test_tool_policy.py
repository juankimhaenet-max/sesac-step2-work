"""모델이나 실제 디스코드 전송 없이 3단계 권한 정책을 검증한다."""

import sys
from pathlib import Path
from types import SimpleNamespace

from langchain_core.messages import AIMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.types import Command

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tool_policy import build_approval, build_interrupt_on, reaction_allowed, select_tools

ALERT_ID = "100"
OTHER_ID = "200"
ALLOWED = (
    "assistant_send_file",
    "assistant_search_videos",
    "image_generate_image",
    "assistant_list_todos",
    "assistant_find_public_holidays",
    "assistant_days_until",
    "assistant_add_todo",
    "assistant_update_todo",
    "assistant_delete_todo",
    "discord_list_channels",
    "discord_read_messages",
    "discord_add_reaction",
    "discord_send_message",
)
APPROVAL = (
    "assistant_send_file",
    "image_generate_image",
    "assistant_add_todo",
    "assistant_update_todo",
    "assistant_delete_todo",
    "discord_send_message",
)


def check_send(tools, alert_id, arguments, should_pause, label, decision=None):
    """준비한 도구 호출을 실제 승인 미들웨어와 테스트 전송 노드에 넘긴다."""
    calls = []
    approval = build_approval(tools, alert_id)

    def send(state):
        messages = state["messages"]
        last_ai = max(index for index, msg in enumerate(messages) if isinstance(msg, AIMessage))
        message = messages[last_ai]
        answered_ids = {
            msg.tool_call_id for msg in messages[last_ai + 1:] if isinstance(msg, ToolMessage)
        }
        for call in message.tool_calls:
            assert call["name"] == "discord_send_message"
            if call["id"] not in answered_ids:
                calls.append(call["args"])
        return {}

    builder = StateGraph(MessagesState)
    builder.add_node("approval", approval.after_model)
    builder.add_node("send", send)
    builder.add_edge(START, "approval")
    builder.add_edge("approval", "send")
    builder.add_edge("send", END)
    graph = builder.compile(checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": "policy-test"}}
    message = AIMessage(id="message-send", content="", tool_calls=[
        {"name": "discord_send_message", "args": arguments, "id": "call-send"}
    ])
    result = graph.invoke({"messages": [message]}, config=config)
    stopped = bool(result.get("__interrupt__"))
    assert stopped == should_pause
    assert calls == ([] if stopped else [arguments])
    print(f"{label} → {'승인 대기' if stopped else '바로 실행'}, 실행 {len(calls)}회")
    if decision:
        resumed = graph.invoke(Command(resume={"decisions": [{"type": decision}]}), config=config)
        assert not resumed.get("__interrupt__")
        assert calls == ([arguments] if decision == "approve" else [])
        print(f"  {'승인' if decision == 'approve' else '거절'} 후 → 실행 {len(calls)}회")


def main():
    excluded = ("discord_delete_message", "discord_send_private_message", "discord_unknown")
    tools = [SimpleNamespace(name=name) for name in (*ALLOWED, *excluded)]
    allowed = [tool.name for tool in select_tools(tools)]
    interrupts = build_interrupt_on(tools, ALERT_ID)
    assert tuple(allowed) == ALLOWED
    assert tuple(interrupts) == APPROVAL

    print("에이전트에 넘길 도구")
    for name in allowed:
        print(f"- {name}")
    print("\n승인 설정을 적용할 도구")
    for name in interrupts:
        condition = "알림 채널 외에는 승인" if name in ("discord_send_message", "assistant_send_file") else "항상 승인"
        print(f"- {name} ({condition})")
    print(f"금지·미등록 도구 제외 확인 → {', '.join(excluded)}")

    print("\n메시지 전송 정책 확인")
    check_send(tools, ALERT_ID, {"channelId": ALERT_ID}, False, "알림 채널")
    check_send(tools, ALERT_ID, {"channelId": OTHER_ID}, True, "다른 채널", "approve")
    check_send(tools, ALERT_ID, {"channelId": OTHER_ID}, True, "다른 채널", "reject")
    check_send(tools, None, {"channelId": ALERT_ID}, True, "알림 채널 ID 미설정")
    check_send(tools, ALERT_ID, {}, True, "대상 채널 ID 누락")

    read = {(OTHER_ID, "300")}
    reaction = {"channelId": OTHER_ID, "messageId": "300", "emoji": "👀"}
    assert reaction_allowed(reaction, read)
    assert not reaction_allowed({**reaction, "messageId": "301"}, read)
    assert not reaction_allowed({**reaction, "channelId": ALERT_ID}, read)
    assert not reaction_allowed({**reaction, "emoji": "👍"}, read)
    print("\n반응 조건 → 읽은 메시지의 👀 허용, 다른 채널·메시지·이모지 차단")
    print("3단계 테스트 통과")


if __name__ == "__main__":
    main()
