"""Streamlit 면접 롤플레잉 화면."""

import logging
import os

import streamlit as st

from interview_graph import INTERVIEWERS, ROUNDS, config, create_session, list_sessions, load_env, open_sessions, run_turn

st.set_page_config(page_title="면접 롤플레잉", page_icon=":material/record_voice_over:")
st.title("면접 롤플레잉")
load_env()

missing = [name for name in ("UPSTAGE_API_KEY", "TIMELY_API_KEY") if not os.getenv(name)]
if missing:
    st.warning(f"저장소 맨 위 .env에 {', '.join(missing)}를 설정해 주세요.")
    st.stop()

with open_sessions() as (connection, graph):
    with st.sidebar:
        with st.form("new_interview", clear_on_submit=True):
            company = st.text_input("회사")
            role = st.text_input("직무")
            if st.form_submit_button("새 세션"):
                if company.strip() and role.strip():
                    st.session_state["active_thread"] = create_session(connection, graph, company, role)
                else:
                    st.warning("회사와 직무를 모두 입력해 주세요.")

        choices = {}
        for record in list_sessions(connection):
            thread = record["thread_id"]
            saved = graph.get_state(config(thread)).values
            interviewer = INTERVIEWERS.get(saved.get("interviewer"), "면접관 미선택")
            completed = len(saved.get("grades", []))
            choices[thread] = (f"{record['company']} · {record['role']} · {interviewer} "
                               f"· {completed}/{ROUNDS}라운드 완료 · {record['created_at']}")
        if choices:
            thread = st.selectbox("면접 세션", options=list(choices), format_func=choices.__getitem__,
                                  key="active_thread")
        else:
            thread = None

    if not thread:
        st.info("사이드바에 회사와 직무를 입력해 새 면접 세션을 열어 주세요.")
        st.stop()

    snapshot = graph.get_state(config(thread))
    state = snapshot.values
    scores = [item["score"] for item in state.get("grades", [])]
    interviewer = INTERVIEWERS.get(state.get("interviewer"), "면접관 미선택")
    st.caption(f"{state['company']} · {state['role']} · {interviewer}")
    if state.get("report"):
        progress = "면접 완료"
    elif state.get("round"):
        progress = f"{state['round']}/{ROUNDS}라운드 진행 중"
    else:
        progress = "면접 시작 전"
    st.write(f"**{progress}** · 완료 {len(scores)}/{ROUNDS} · 누적 {sum(scores)}점")
    if scores:
        st.caption("라운드 점수 · " + " · ".join(f"{index}R {score}/5" for index, score in enumerate(scores, 1)))

    for message in state.get("messages", []):
        with st.chat_message("user" if message.type == "human" else "assistant"):
            st.markdown(message.content)

    retry = bool(snapshot.next) and st.button("중단된 응답 다시 시도")
    text = st.chat_input("면접관 선택, 답변 또는 결과 요청", disabled=bool(snapshot.next))
    if retry or (text and text.strip()):
        try:
            with st.spinner("면접 응답을 처리하고 있습니다."):
                run_turn(connection, graph, thread, text)
        except Exception as error:
            logging.getLogger(__name__).warning("면접 턴 실패: %s", type(error).__name__)
            st.session_state["turn_failed"] = True
        st.rerun()
    if st.session_state.pop("turn_failed", False):
        st.error("응답을 처리하는 중 오류가 발생했습니다. 이전 응답이 중단됐다면 다시 시도해 주세요.")
