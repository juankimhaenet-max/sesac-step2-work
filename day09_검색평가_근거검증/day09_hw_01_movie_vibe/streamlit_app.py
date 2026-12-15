"""9단계 영화 검색과 근거 답변을 연결한 Streamlit 대화 화면입니다.

이 폴더에서 실행합니다: uv run python -m streamlit run streamlit_app.py
"""

import re

import streamlit as st

from movie_rag import NO_EVIDENCE
from movie_search_settings import answer_with_selected_setting

NOTICE = "This product uses the TMDB API but is not endorsed or certified by TMDB."  # TMDB 이용약관이 요구하는 출처 고지


def make_reply(messages):
    """마지막 질문으로 답변과 인용한 영화 카드를 만듭니다."""
    answer, sources = answer_with_selected_setting(messages[-1]["content"])
    cited = set(re.findall(r"\[([1-9][0-9]*)\]", answer)) if answer != NO_EVIDENCE else set()
    evidence = [
        {
            "number": number,
            "title": document.metadata["title"],
            "release_date": document.metadata["release_date"],
            "runtime": document.metadata["runtime"],
            "content": document.page_content,
        }
        for number, document in sources
        if str(number) in cited
    ]
    return {"role": "assistant", "content": answer, "evidence": evidence}


def render_message(message):
    st.markdown(message["content"])
    for movie in message.get("evidence", []):
        with st.container(border=True):
            st.markdown(f"**[{movie['number']}] {movie['title']}**")
            st.caption(f"{movie['release_date']} 개봉 · {movie['runtime']}분")
            with st.expander("근거 내용 보기"):
                st.text(movie["content"])


st.set_page_config(page_title="2026 영화 안내",    # 브라우저 탭에 보이는 제목
                   page_icon=":material/chat:")  # 브라우저 탭에 보이는 아이콘
st.title("2026 개봉 영화 안내")  # 화면 맨 위 제목

if "messages" not in st.session_state:  # 처음 열 때만 빈 대화 기록을 만듭니다
    st.session_state.messages = []  # 대화 기록. role 은 user 또는 assistant 입니다

with st.chat_message("assistant"):  # 말풍선을 쓰는 쪽. assistant 는 답, user 는 질문입니다
    st.markdown("2026년 개봉 영화에 관해 궁금한 것을 입력합니다.")

for message in st.session_state.messages:  # 화면이 다시 그려질 때 지난 대화를 다시 보입니다
    with st.chat_message(message["role"]):
        render_message(message)

question = st.chat_input("예: 크리스토퍼 놀란이 감독한 영화는 어떤 이야기야?")  # 입력 칸에 흐리게 보이는 안내 글
if question:
    st.session_state.messages.append({"role": "user", "content": question})  # 질문을 대화 기록에 더합니다
    with st.chat_message("user"):
        st.markdown(question)  # 질문 말풍선
    with st.chat_message("assistant"):
        with st.spinner("답을 만들고 있습니다"):  # 답을 기다리는 동안 도는 표시
            reply = make_reply(st.session_state.messages)
        render_message(reply)
    st.session_state.messages.append(reply)

st.caption(NOTICE)  # 화면 아래 TMDB 고지(지우지 않음)
