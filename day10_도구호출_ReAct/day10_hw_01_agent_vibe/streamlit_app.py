"""Streamlit 대화 화면 기본 예시: Solar 와 대화합니다. 6단계에서 답을 만드는 자리에 4단계 에이전트를 연결합니다.

이 폴더에서 실행합니다: uv run python -m streamlit run streamlit_app.py
"""

import os
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

import streamlit as st
from dotenv import dotenv_values
from langchain.agents import create_agent
from langchain_upstage import ChatUpstage

from special_day_tools import days_until, search_special_days
from todo_tools import add_todo, list_todos
from youtube_tools import get_youtube_video_details, search_youtube_videos

HERE = Path(__file__).resolve().parent  # 이 과제 폴더. 실행한 위치가 아니라 이 파일 위치를 기준으로 삼습니다
for folder in (HERE.parents[2], HERE.parents[1], HERE.parent, HERE):  # 저장소 맨 위, 내작업, 10일차 폴더, 과제 폴더의 .env 를 차례로 읽습니다
    if (folder / ".env").exists():
        for key, value in dotenv_values(folder / ".env").items():
            if value:  # 빈 값은 건너뛰어, 같은 키는 가까운 폴더의 값이 남습니다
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
- 남은 일수는 days_until 도구가 반환한 경우에만 답한다.

[출력 형식]
- 요청에 바로 답하고, 도구 결과에 나온 날짜와 이름을 그대로 따른다.
- 확인되지 않은 내용은 확인할 수 없다고 말한다.
"""


@st.cache_resource
def load_agent(today):
    """도구와 Solar 모델을 연결한 에이전트를 만듭니다."""
    model = ChatUpstage(model="solar-mini-4-5", base_url="https://api.upstage.ai/v1")
    tools = [search_special_days, days_until, add_todo, list_todos,
             search_youtube_videos, get_youtube_video_details]
    return create_agent(model, tools, system_prompt=SYSTEM_PROMPT.format(today=today))


def make_reply(messages):
    """에이전트를 호출하고 반환된 전체 메시지 기록을 돌려줍니다."""
    today = datetime.now(ZoneInfo("Asia/Seoul")).date().isoformat()
    agent = load_agent(today)
    return agent.invoke({"messages": messages})["messages"]


st.set_page_config(page_title="내 일정과 공부 도우미",  # 브라우저 탭에 보이는 제목
                   page_icon=":material/event:")      # 브라우저 탭에 보이는 아이콘
st.title("내 일정과 공부 도우미")  # 화면 맨 위 제목
st.caption("공휴일, 할 일, 공부할 영상을 물어보면 도구를 찾아 답합니다.")

if "messages" not in st.session_state:
    st.session_state.messages = []  # LangChain 전체 메시지 목록을 보관합니다

def render_messages(messages):
    """대화 답변, 도구 내역, 검색된 영상을 화면에 표시합니다."""
    import re

    for message in messages:
        kind = type(message).__name__
        if kind == "HumanMessage":
            with st.chat_message("user"):
                st.markdown(message.content)
        elif kind == "AIMessage" and not message.tool_calls and message.content:
            with st.chat_message("assistant"):
                st.markdown(message.content)
        elif kind == "AIMessage" and message.tool_calls:
            with st.expander("사용한 도구"):
                for call in message.tool_calls:
                    st.markdown(f"**{call['name']}** · 인자 `{call['args']}`")
        elif kind == "ToolMessage":
            with st.expander(f"도구 결과 · {message.name}"):
                st.text(message.content)
                if message.name == "search_youtube_videos":
                    for url in re.findall(r"URL: (https?://\S+)", message.content):
                        st.video(url)


render_messages(st.session_state.messages)

question = st.chat_input("예: 이번 달 공휴일에 볼 면접 준비 영상 하나 찾아 줘")  # 입력 칸에 흐리게 보이는 안내 글
if question:
    with st.spinner("답을 만들고 있습니다"):
        st.session_state.messages = make_reply(
            st.session_state.messages + [{"role": "user", "content": question}]
        )
    st.rerun()
