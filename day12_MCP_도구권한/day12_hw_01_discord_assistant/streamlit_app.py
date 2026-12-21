"""Streamlit 대화 화면 기본 예시: Solar 가 미니 비서로 대화합니다. 5단계에서 답을 만드는 자리에 4단계 그래프를 연결하고, 승인과 거절 버튼을 둡니다.

이 폴더에서 실행합니다: uv run python -m streamlit run streamlit_app.py
"""

import os
from pathlib import Path

import streamlit as st
from dotenv import dotenv_values
from langchain_upstage import ChatUpstage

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

SYSTEM_PROMPT = "너는 스터디 디스코드 서버와 내 할 일을 돕는 미니 비서다. 한국어 두세 문장으로 답한다."


@st.cache_resource  # 앱이 켜져 있는 동안 한 번만 실행해 모델을 다시 만들지 않습니다
def load_llm():
    """대화에 쓸 Solar 모델을 만듭니다."""
    return ChatUpstage(model="solar-mini-4-5",                # 답을 만들 채팅 모델 이름
                       base_url="https://api.upstage.ai/v1")  # 수업에서 쓰는 주소


def run_graph(payload, thread_id):
    """화면 요청마다 비동기 연결을 열고 체크포인터의 대화를 이어갑니다."""
    import asyncio
    from assistant_graph import connect

    async def invoke():
        async with connect() as (graph, _):
            return await graph.ainvoke(
                payload,
                {"configurable": {"thread_id": thread_id}, "recursion_limit": 35},
            )

    return asyncio.run(invoke())


def show_result(result):
    """승인 대기와 최종 답변을 화면 상태에 반영합니다."""
    interrupts = result.get("__interrupt__", [])
    st.session_state.pending = [
        action
        for item in interrupts
        for action in item.value["action_requests"]
    ]
    st.session_state.decisions = {}
    if not interrupts:
        reply = str(result["messages"][-1].content)
        st.session_state.messages.append({"role": "assistant", "content": reply})

st.set_page_config(page_title="디스코드 미니 비서",          # 브라우저 탭에 보이는 제목
                   page_icon=":material/forum:")          # 브라우저 탭에 보이는 아이콘
st.title("디스코드 미니 비서")  # 화면 맨 위 제목
st.caption("할 일과 디스코드를 관리합니다. 승인이 필요한 작업은 실행 전에 확인합니다.")

if not os.getenv("UPSTAGE_API_KEY"):  # 값을 화면에 보이지 않고 있는지만 확인합니다
    st.warning("저장소 맨 위 .env 에 UPSTAGE_API_KEY 를 적고 앱을 다시 켭니다.")
    st.stop()
later = [name for name in ("TIMELY_API_KEY", "DATA_GO_KR_KEY", "YOUTUBE_API_KEY", "DISCORD_TOKEN", "DISCORD_ALERT_CHANNEL_ID") if not os.getenv(name)]  # 그래프와 MCP 서버를 연결하면 쓰는 키
if later:
    st.info(f"저장소 맨 위 .env 에 아직 {', '.join(later)} 가 없습니다. 준비 절과 2단계를 마치면 적습니다.")

import uuid
from langgraph.types import Command

if "thread_id" not in st.session_state:
    st.session_state.thread_id = uuid.uuid4().hex
    st.session_state.messages = []
    st.session_state.pending = []
    st.session_state.decisions = {}

with st.sidebar:
    if st.button("새 대화"):
        st.session_state.thread_id = uuid.uuid4().hex
        st.session_state.messages = []
        st.session_state.pending = []
        st.session_state.decisions = {}
        st.rerun()
    st.caption(f"대화 ID {st.session_state.thread_id}")

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if st.session_state.pending:
    st.subheader("실행 승인")
    for index, action in enumerate(st.session_state.pending):
        st.write(action["name"])
        st.json(action["args"])
        approved, rejected = st.columns(2)
        if approved.button("승인", key=f"approve-{index}"):
            st.session_state.decisions[index] = {"type": "approve"}
        if rejected.button("거절", key=f"reject-{index}"):
            st.session_state.decisions[index] = {"type": "reject"}
        if index in st.session_state.decisions:
            st.caption("승인 선택" if st.session_state.decisions[index]["type"] == "approve" else "거절 선택")
    if len(st.session_state.decisions) == len(st.session_state.pending):
        try:
            with st.spinner("결정을 반영하고 있습니다"):
                result = run_graph(
                    Command(resume={"decisions": [
                        st.session_state.decisions[i] for i in range(len(st.session_state.pending))
                    ]}),
                    st.session_state.thread_id,
                )
            show_result(result)
            st.rerun()
        except Exception:
            st.error("작업을 이어가지 못했습니다. 연결 상태를 확인해 주세요.")
            st.session_state.decisions = {}

question = st.chat_input("예: 오늘 할 일 추천해 줘", disabled=bool(st.session_state.pending))
if question:
    st.session_state.messages.append({"role": "user", "content": question})
    try:
        with st.spinner("답을 만들고 있습니다"):
            result = run_graph({"messages": [("user", question)]}, st.session_state.thread_id)
        show_result(result)
        st.rerun()
    except Exception:
        st.error("요청을 처리하지 못했습니다. 연결 상태를 확인해 주세요.")