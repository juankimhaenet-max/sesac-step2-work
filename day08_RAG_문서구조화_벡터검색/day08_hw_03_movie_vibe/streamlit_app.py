"""2026년 개봉 영화를 찾아 추천하는 Streamlit 대화 화면.

이 폴더에서 실행합니다: uv run python -m streamlit run streamlit_app.py
"""

import streamlit as st
from pathlib import Path
from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_upstage import ChatUpstage
from langchain_upstage import UpstageEmbeddings

from recommend_movies import recommend_movies

load_dotenv()  # 위쪽 폴더로 올라가며 8일차 폴더의 .env 를 찾아 키를 읽습니다

NOTICE = "This product uses the TMDB API but is not endorsed or certified by TMDB."
@st.cache_resource
def load_resources():
    model = ChatUpstage(model="solar-mini-4-5")
    store = Chroma(
        collection_name="movies_2026",
        embedding_function=UpstageEmbeddings(model="solar-embedding-2"),
        persist_directory=str(Path(__file__).resolve().parent / "chroma_db"),
    )
    return model, store


def make_reply(messages):
    model, store = load_resources()
    return recommend_movies(messages[-1]["content"], model=model, store=store)


def show_reply(result):
    st.markdown(result["reply"])
    conditions = result["conditions"]
    labels = []
    if conditions["genre"]:
        labels.append(f"장르: {conditions['genre']}")
    if conditions["release_months"]:
        labels.append("개봉 월: " + ", ".join(f"{month}월" for month in conditions["release_months"]))
    if conditions["min_rating"] is not None:
        labels.append(f"평점: {conditions['min_rating']} 이상")
    st.caption("뽑은 조건: " + (" · ".join(labels) if labels else "없음"))
    for movie in result["movies"]:
        lines = movie["page_content"].split("\n", 2)
        genres = lines[1].removeprefix("장르: ")
        overview = lines[2].removeprefix("줄거리: ")
        with st.container(border=True):
            st.markdown(f"**{movie['title']}**")
            st.caption(f"{movie['release_date']} · {genres} · 평점 {movie['vote_average']}")
            st.write(overview[:150] + ("…" if len(overview) > 150 else ""))


st.set_page_config(page_title="2026 영화 찾기",   # 브라우저 탭에 보이는 제목
                   page_icon=":material/movie:")  # 브라우저 탭에 보이는 아이콘
st.title("2026 개봉 영화 찾기")
st.caption("모은 2026년 개봉 영화에서 조건에 맞는 작품을 찾아 추천합니다.")

if "messages" not in st.session_state:
    st.session_state.messages = []  # 대화 기록. role 은 user 또는 assistant 입니다

with st.chat_message("assistant"):  # 말풍선을 쓰는 쪽. assistant 는 답, user 는 질문입니다
    st.markdown("보고 싶은 영화의 이야기와 조건을 입력합니다.")

for message in st.session_state.messages:  # 화면이 다시 그려질 때 지난 대화를 다시 보입니다
    with st.chat_message(message["role"]):
        if message["role"] == "assistant":
            show_reply(message["result"])
        else:
            st.markdown(message["content"])

question = st.chat_input("예: 봄에 개봉한 평점 7점 이상 영화 추천해 줘")
if question:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        with st.spinner("답을 만들고 있습니다"):
            result = make_reply(st.session_state.messages)
        show_reply(result)
    st.session_state.messages.append({"role": "assistant", "content": result["reply"], "result": result})

st.divider()
st.caption(f"데이터 출처: TMDB. {NOTICE}")
