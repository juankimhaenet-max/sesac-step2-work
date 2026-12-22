"""수퍼바이저와 대화하며 여행 일정을 작성하고 수정하는 Streamlit 화면.

이 폴더에서 실행합니다: uv run python -m streamlit run streamlit_app.py
"""

import os
import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import uuid4

import streamlit as st
from dotenv import dotenv_values
from langgraph.checkpoint.sqlite import SqliteSaver

from supervisor import run_supervisor

HERE = Path(__file__).resolve().parent  # 이 과제 폴더. 실행한 위치가 아니라 이 파일 위치를 기준으로 삼습니다


def load_env():
    """이 폴더에서 위로 올라가며 .env 와 pyproject.toml 이 함께 있는 저장소 맨 위 폴더를 찾아 그 .env 를 환경 변수로 둡니다. 없으면 가장 가까운 위쪽 .env 를 읽습니다."""
    folders = [HERE, *HERE.parents]  # 이 폴더부터 맨 위 폴더까지
    tops = [folder for folder in folders if (folder / ".env").is_file() and (folder / "pyproject.toml").is_file()]  # 저장소 맨 위
    nearest = [folder for folder in folders if (folder / ".env").is_file()]  # 맨 위를 못 찾으면 가장 가까운 위쪽 .env
    for folder in (tops or nearest)[:1]:  # 찾은 폴더 하나의 .env 만 읽습니다
        for key, value in dotenv_values(folder / ".env").items():  # 키 이름과 값(UPSTAGE_API_KEY 등)
            if value:  # 빈 값은 쓰지 않습니다
                os.environ[key] = value


load_env()

def make_reply(question):
    """현재 대화의 체크포인트로 수퍼바이저를 실행합니다."""
    # TODO 5단계: 아래 두 줄 대신 3단계 수퍼바이저를 thread_id 로 부르고, 스페셜리스트를 부른 순서도 함께 돌려줍니다
    with closing(sqlite3.connect(HERE / "checkpoint.db", check_same_thread=False)) as connection:
        return run_supervisor(
            question,
            config={"configurable": {"thread_id": st.session_state.thread_id}},
            checkpointer=SqliteSaver(connection),
            previous_itinerary=st.session_state.itinerary,
        )


def start_chat():
    st.session_state.thread_id = uuid4().hex
    st.session_state.messages = []
    st.session_state.itinerary = ""


def show_calls(calls):
    names = {"ask_weather": "날씨", "ask_budget": "환율과 예산",
             "ask_places": "여행지", "ask_itinerary": "일정표"}
    with st.expander("스페셜리스트 호출 내역"):
        st.write(" → ".join(names[call] for call in calls) or "호출 없음")


st.set_page_config(page_title="여행 계획 도우미",          # 브라우저 탭에 보이는 제목
                   page_icon=":material/travel_explore:")  # 브라우저 탭에 보이는 아이콘
st.title("여행 계획 도우미")  # 화면 맨 위 제목
# TODO 5단계: 수퍼바이저를 연결한 뒤 아래 안내 문구를 고칩니다
st.caption("날씨, 환율, 여행지 정보를 모아 일정을 만들고, 같은 대화에서 일정을 수정할 수 있습니다.")

if not os.getenv("UPSTAGE_API_KEY"):  # 값을 화면에 보이지 않고 있는지만 확인합니다
    st.warning("저장소 맨 위 .env 에 UPSTAGE_API_KEY 를 적고 앱을 다시 켭니다.")
    st.stop()

# TODO 5단계: 사이드바(st.sidebar)에 "새 대화" 버튼을 두고, 누르면 새 thread_id 로 시작합니다

if "thread_id" not in st.session_state:  # 처음 열 때만 빈 대화 기록을 만듭니다
    start_chat()
st.sidebar.button("새 대화", key="new_chat", on_click=start_chat)

with st.chat_message("assistant"):  # 말풍선을 쓰는 쪽. assistant 는 도우미, user 는 나입니다
    st.markdown("여행할 도시, 날짜, 예산을 말하면 일정을 짜 드립니다.")

for message in st.session_state.messages:  # 화면이 다시 그려질 때 지난 대화를 다시 보입니다
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message["role"] == "assistant":
            show_calls(message["calls"])

# TODO 5단계: 답 아래에 스페셜리스트를 부른 순서를 접어 두는 칸(st.expander)을 보입니다
question = st.chat_input("예: 이번 주 금요일부터 2박 3일 도쿄 여행 일정 짜 줘")  # 입력 칸에 흐리게 보이는 안내 글
if question:
    st.session_state.messages.append({"role": "user", "content": question})  # 내 말을 대화 기록에 더합니다
    with st.chat_message("user"):
        st.markdown(question)  # 내 말 말풍선
    with st.chat_message("assistant"):
        with st.spinner("답을 만들고 있습니다"):  # 답을 기다리는 동안 도는 표시
            reply = make_reply(question)
        calls = [call["tool"] for call in reply["calls"]]
        st.markdown(reply["answer"])  # 답 말풍선
        show_calls(calls)
    if reply["itinerary"]:
        st.session_state.itinerary = reply["itinerary"]
    st.session_state.messages.append(  # 답도 기록에 더해 다음 화면에 다시 보입니다
        {"role": "assistant", "content": reply["answer"], "calls": calls}
    )
