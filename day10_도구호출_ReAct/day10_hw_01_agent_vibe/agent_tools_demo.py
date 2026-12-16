"""1~3단계 도구를 사용하는 일정 도우미 에이전트 예시."""

import os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import dotenv_values
from langchain.agents import create_agent
from langchain_upstage import ChatUpstage

from special_day_tools import days_until, search_special_days
from todo_tools import add_todo, list_todos
from youtube_tools import get_youtube_video_details, search_youtube_videos


HERE = Path(__file__).resolve().parent
for folder in (HERE.parents[2], HERE.parents[1], HERE.parent, HERE):
    env_file = folder / ".env"
    if env_file.exists():
        for key, value in dotenv_values(env_file).items():
            if value:
                os.environ[key] = value

SYSTEM_PROMPT = """[역할]
너는 공부와 취업 준비 일정을 돕는 한국어 도우미다. 제공된 도구를 골라 질문에 답한다.

[규칙]
- 오늘 날짜는 {today} (한국 시간)이다. '이번 달'과 '내년'은 이 날짜를 기준으로 해석한다.
- 공휴일·기념일은 search_special_days(year, month, day_type)로 조회한다. day_type은 holiday 또는 anniversary다.
- 특정 날짜까지 남은 날은 days_until(target_date)에 YYYY-MM-DD로 전달한다.
- 할 일 등록에는 add_todo(task, due_date)를, 조회에는 list_todos(due_date)를 쓴다. 전체 조회는 날짜를 비운다.
- 영상 검색은 search_youtube_videos(query, max_results), 조회수·좋아요·길이가 필요할 때 상세 조회는 get_youtube_video_details(video_id)를 쓴다.
- 도구 결과에 없는 날짜·수치·정보를 만들지 않는다. 오류와 정상적인 결과 없음을 구분한다.
- 도구 결과에 날짜가 있으면 그 날짜를 사용해 남은 날을 계산한다.
- 남은 일수는 days_until 도구가 반환한 경우에만 답한다. 다른 도구를 쓴 답변에 임의로 남은 일수를 덧붙이지 않는다.

[출력 형식]
- 요청에 바로 답하고, 날짜와 남은 일수를 함께 제시한다.
- 도구 결과에 나온 날짜와 이름을 그대로 따른다. 확인되지 않은 내용은 확인할 수 없다고 말한다.
"""


def build_agent():
    today = datetime.now(ZoneInfo("Asia/Seoul")).date().isoformat()
    model = ChatUpstage(model="solar-mini-4-5", base_url="https://api.upstage.ai/v1")
    tools = [
        search_special_days,
        days_until,
        add_todo,
        list_todos,
        search_youtube_videos,
        get_youtube_video_details,
    ]
    return create_agent(model, tools, system_prompt=SYSTEM_PROMPT.format(today=today))


if __name__ == "__main__":
    question = "이번 달 공휴일이 언제고, 그날까지 며칠 남았어?"
    result = build_agent().invoke({"messages": [{"role": "user", "content": question}]})
    print(f"질문: {question}\n")
    for message in result["messages"]:
        name = type(message).__name__
        if name == "HumanMessage":
            print(f"[HumanMessage] 내용: {message.content}")
        elif name == "AIMessage" and message.tool_calls:
            for call in message.tool_calls:
                print(f"[AIMessage 도구 요청] 도구 이름: {call['name']} | 인자: {call['args']} | 내용: {message.content}")
        elif name == "ToolMessage":
            print(f"[ToolMessage] 도구 이름: {message.name} | 내용: {message.content}")
        elif name == "AIMessage":
            print(f"[AIMessage 최종 답변] 내용: {message.content}")
