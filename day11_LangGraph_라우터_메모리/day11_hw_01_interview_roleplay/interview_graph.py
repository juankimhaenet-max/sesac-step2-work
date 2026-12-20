"""면접 그래프와 세션 저장소."""

import json
import os
import sqlite3
from contextlib import closing, contextmanager
from functools import lru_cache
from pathlib import Path
from typing import Annotated, TypedDict
from uuid import uuid4

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage
from langchain_typesafe import Choice, TypeSafeClassifier
from langchain_upstage import ChatUpstage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field

HERE = Path(__file__).resolve().parent
DB = HERE / "checkpoint.db"
ROUNDS = 5
INTERVIEWERS = {"technical": "기술", "behavioral": "인성", "pressure": "압박"}
STYLES = {
    "technical": "직무 지식과 구현 선택의 근거를 기술적으로 확인한다.",
    "behavioral": "협업, 행동과 경험을 차분하게 확인한다.",
    "pressure": "모호한 주장과 근거를 단호하게 짚되 지원자를 존중한다.",
}
TOPICS = {
    "technical": (
        "직무의 핵심 기술을 사용한 기능 설계", "기존 시스템의 성능 문제 진단",
        "변경사항을 검증하는 테스트 설계", "릴리스 과정과 배포 실패 대응",
        "장기 유지보수를 위한 구조 개선",
    ),
    "behavioral": (
        "협업 중 의견 충돌", "실패 경험과 회고", "마감 전 우선순위 조정",
        "피드백을 받아 행동을 바꾼 경험", "새 기술이나 업무를 익힌 경험",
    ),
    "pressure": (
        "지원 동기를 뒷받침하는 구체적 근거", "시간이 부족할 때 범위를 줄이는 판단",
        "잘못된 결과를 발견했을 때의 책임과 대응", "동료의 반대 의견에 대한 대응",
        "입사 후 성과를 측정하는 기준",
    ),
}

INTENT = Choice(
    instructions="마지막 지원자 발화의 유형을 골라라. 잘 모르겠습니다는 답변이다.",
    criteria={
        "select": "기술, 인성, 압박 면접관을 선택하거나 바꾸려는 요청",
        "answer": "현재 질문에 대한 응답. 모르겠다거나 짧게 답하는 경우도 포함",
        "result": "지금까지의 점수나 결과 리포트를 보여 달라는 요청",
        "other": "인사, 날씨, 면접과 무관한 잡담 등",
    },
)
INTERVIEWER = Choice(
    instructions="지원자가 명시적으로 요청한 면접관 유형을 골라라.",
    criteria={**INTERVIEWERS, "none": "셋 중 어느 것도 명시하지 않음"},
)


class Grade(BaseModel):
    score: int = Field(ge=1, le=5)
    strength: str
    improvement: str


class Report(BaseModel):
    strengths: str
    weaknesses: str
    practice: str


class InterviewState(TypedDict, total=False):
    messages: Annotated[list, add_messages]
    company: str
    role: str
    interviewer: str
    intent: str
    round: int
    questions: list[str]
    grades: list[dict]
    report: dict


def load_env():
    for folder in HERE.parents:
        if (folder / "pyproject.toml").is_file() and (folder / ".env").is_file():
            load_dotenv(folder / ".env", override=True)
            break


@lru_cache(maxsize=1)
def jev():
    return TypeSafeClassifier(
        model="jev", api_key=os.environ["TIMELY_API_KEY"], base_url="https://api.timelyrouter.ai"
    )


@lru_cache(maxsize=1)
def solar():
    return ChatUpstage(model="solar-mini-4-5", base_url="https://api.upstage.ai/v1", timeout=30)


def choose(name, choice, text):
    return jev().invoke({"state": text, "questions": {name: choice}}).choices[name]


def say(text):
    return {"messages": [AIMessage(content=text)]}


def classify(state: InterviewState):
    text = state["messages"][-1].content
    if state.get("questions"):
        text = f"현재 면접 질문: {state['questions'][-1]}\n지원자의 마지막 발화: {text}"
    return {"intent": choose("intent", INTENT, text).choice}


def route(state: InterviewState):
    intent = state["intent"]
    if intent == "select" and not state.get("interviewer"):
        return "select_interviewer"
    if intent == "answer" and state.get("questions") and len(state.get("grades", [])) < ROUNDS:
        return "grade"
    if intent == "result":
        return "report"
    return "guide"


def select_interviewer(state: InterviewState):
    result = choose("interviewer", INTERVIEWER, state["messages"][-1].content)
    if result.choice not in INTERVIEWERS:
        return say("기술, 인성, 압박 중 원하는 면접관을 골라 주세요.")
    return {"interviewer": result.choice}


def ask_question(state: InterviewState):
    previous = state.get("questions", [])
    number = len(previous) + 1
    topics = TOPICS[state["interviewer"]]
    topic = topics[number - 1]
    prompt = (
        f"[역할] {INTERVIEWERS[state['interviewer']]} 면접관. {STYLES[state['interviewer']]}\n"
        f"[배경] 회사는 {state['company']}, 직무는 {state['role']}, {number}/{ROUNDS}라운드.\n"
        f"이미 다룬 주제: {', '.join(topics[:number - 1]) or '없음'}.\n"
        "[규칙] 회사와 직무를 고려하되 확인되지 않은 회사 내부 사정을 지어내지 않는다. "
        "사용자가 지정한 주제에 집중한다. 이미 다룬 주제의 상황과 과제는 다시 묻지 않는다. "
        "한 라운드에는 질문 하나만 한다.\n"
        "[출력 형식] 한국어 질문 한 문장. 회사·직무·라운드 번호를 소개하는 문구는 생략한다."
    )
    request = f"{topic}에 관한 새로운 면접 질문 한 문장을 작성해 주세요."
    question = solar().invoke([("system", prompt), ("human", request)]).content.strip()
    if not question or question in previous:
        request += " 구체적인 새 상황을 하나 설정해 이전과 다른 사례를 물어보세요."
        question = solar().invoke([("system", prompt), ("human", request)]).content.strip()
    if not question or question in previous:
        raise ValueError("Solar가 비어 있거나 이미 나온 질문을 반환했습니다.")
    return {
        "round": number,
        "questions": [*previous, question],
        **say(f"**{number}라운드 질문**\n\n{question}"),
    }


def grade(state: InterviewState):
    data = {
        "회사": state["company"], "직무": state["role"], "질문": state["questions"][-1],
        "답변": state["messages"][-1].content,
    }
    evaluation = solar().with_structured_output(Grade, method="json_mode").invoke([
        ("system", "면접 답변을 한국어로 평가한다. 질문 적합성, 구체적 근거, 전달력을 고려한다. "
         "1점은 무응답·모르겠다는 답, 2점은 근거가 거의 없는 답, 3점은 핵심을 일부 전달한 답, "
         "4점은 구체적이고 타당한 답, 5점은 근거와 판단 기준이 모두 명확한 답이다. "
         "장점과 개선점은 답변 내용을 근거로 하며 없는 근거를 꾸미지 않는다. "
         "JSON 객체로만 응답한다. 키는 score(정수), strength(문자열), improvement(문자열)이다."),
        ("human", json.dumps(data, ensure_ascii=False)),
    ])
    return {
        "grades": [*state.get("grades", []), {**data, **evaluation.model_dump()}],
        **say(f"**{state['round']}라운드 채점 · {evaluation.score}/5점**\n\n"
              f"- 잘한 점: {evaluation.strength}\n- 고칠 점: {evaluation.improvement}"),
    }


def after_grade(state: InterviewState):
    return "report" if len(state["grades"]) >= ROUNDS else "ask_question"


def make_report(state: InterviewState):
    grades = state.get("grades", [])
    total = sum(item["score"] for item in grades)
    if len(grades) < ROUNDS:
        score = f"{total}/{len(grades) * 5}점" if grades else "아직 없음"
        return say(f"{len(grades)}/{ROUNDS}라운드 완료 · 현재 점수: {score}. "
                   "결과 리포트는 5라운드를 마치면 볼 수 있습니다.")
    report = state.get("report")
    if report is None:
        summary = solar().with_structured_output(Report, method="json_mode").invoke([
            ("system", "5라운드의 실제 채점 기록을 근거로 한국어 면접 결과를 요약한다. "
             "다음 연습은 바로 수행할 수 있는 행동으로 쓴다. JSON 객체로만 응답한다. "
             "키는 strengths, weaknesses, practice이며 모두 문자열이다."),
            ("human", json.dumps(grades, ensure_ascii=False)),
        ])
        report = {"total": total, **summary.model_dump()}
    return {
        "report": report,
        **say(f"### 결과 리포트 · {report['total']}/25점\n\n"
              f"- **강점** {report['strengths']}\n- **약점** {report['weaknesses']}\n"
              f"- **다음 연습** {report['practice']}"),
    }


def guide(state: InterviewState):
    if state["intent"] == "select":
        return say("이 세션의 면접관은 고정되어 있습니다. 다른 면접관은 새 세션에서 선택해 주세요.")
    if not state.get("interviewer"):
        return say("면접을 시작하려면 기술, 인성, 압박 중 원하는 면접관을 선택해 주세요.")
    if len(state.get("grades", [])) == ROUNDS:
        return say("면접이 끝났습니다. 결과 리포트를 요청하거나 새 세션을 열어 주세요.")
    return say(f"진행 중인 {state['round']}라운드 질문에 답하거나 현재 점수를 물어보세요.")


def build_graph(checkpointer=None):
    builder = StateGraph(InterviewState)
    builder.add_node("classify", classify)
    builder.add_node("select_interviewer", select_interviewer)
    builder.add_node("ask_question", ask_question)
    builder.add_node("grade", grade)
    builder.add_node("report", make_report)
    builder.add_node("guide", guide)
    builder.add_edge(START, "classify")
    builder.add_conditional_edges("classify", route, {
        "select_interviewer": "select_interviewer", "grade": "grade",
        "report": "report", "guide": "guide",
    })
    builder.add_conditional_edges(
        "select_interviewer", lambda state: "selected" if state.get("interviewer") else "unspecified",
        {"selected": "ask_question", "unspecified": END},
    )
    builder.add_conditional_edges("grade", after_grade, {"ask_question": "ask_question", "report": "report"})
    for node in ("ask_question", "report", "guide"):
        builder.add_edge(node, END)
    return builder.compile(checkpointer=checkpointer)


def config(thread_id):
    return {"configurable": {"thread_id": thread_id}}


@contextmanager
def open_sessions(path=DB):
    with closing(sqlite3.connect(path, check_same_thread=False)) as connection:
        connection.row_factory = sqlite3.Row
        with connection:
            connection.execute("""CREATE TABLE IF NOT EXISTS interview_sessions (
                thread_id TEXT PRIMARY KEY, company TEXT NOT NULL, role TEXT NOT NULL,
                interviewer TEXT, created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            )""")
        yield connection, build_graph(SqliteSaver(connection))


def create_session(connection, graph, company, role):
    company, role = company.strip(), role.strip()
    if not company or not role:
        raise ValueError("회사와 직무를 모두 입력해 주세요.")
    thread_id = uuid4().hex
    graph.update_state(config(thread_id), {
        "company": company, "role": role, "round": 0, "questions": [], "grades": [],
        **say("기술, 인성, 압박 중 원하는 면접관을 골라 주세요."),
    }, as_node="guide")
    with connection:
        connection.execute(
            "INSERT INTO interview_sessions (thread_id, company, role) VALUES (?, ?, ?)",
            (thread_id, company, role),
        )
    return thread_id


def list_sessions(connection):
    return connection.execute("SELECT * FROM interview_sessions ORDER BY created_at DESC, rowid DESC").fetchall()


def run_turn(connection, graph, thread_id, text=None):
    settings = config(thread_id)
    snapshot = graph.get_state(settings)
    if snapshot.next:
        graph.invoke(None, settings)
    elif text and text.strip():
        graph.invoke({"messages": [HumanMessage(content=text.strip())]}, settings)
    state = graph.get_state(settings).values
    if state.get("interviewer"):
        with connection:
            connection.execute(
                "UPDATE interview_sessions SET interviewer = ? WHERE thread_id = ? AND interviewer IS NULL",
                (state["interviewer"], thread_id),
            )
    return state
