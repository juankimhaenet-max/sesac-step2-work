"""할 일을 SQLite에 등록하고 조회하는 도구."""

import sqlite3
from datetime import date
from pathlib import Path

from langchain_core.tools import tool


DB_PATH = Path(__file__).resolve().parent / "todos.db"


def initialize_database() -> None:
    with sqlite3.connect(DB_PATH) as connection:
        connection.execute(
            """CREATE TABLE IF NOT EXISTS todos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task TEXT NOT NULL,
                due_date TEXT NOT NULL
            )"""
        )


def valid_date(value: str) -> bool:
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


@tool
def add_todo(task: str, due_date: str) -> str:
    """할 일을 YYYY-MM-DD 날짜와 함께 등록한다.

    Args:
        task: 등록할 할 일 내용
        due_date: 마감 날짜, YYYY-MM-DD 형식
    """
    if not task.strip():
        return "할 일 내용을 입력해 주세요."
    if not valid_date(due_date):
        return "날짜를 YYYY-MM-DD 형식의 유효한 날짜로 입력해 주세요."
    initialize_database()
    with sqlite3.connect(DB_PATH) as connection:
        connection.execute(
            "INSERT INTO todos (task, due_date) VALUES (?, ?)",
            (task.strip(), due_date),
        )
    return f"할 일을 등록했습니다: {due_date} {task.strip()}"


@tool
def list_todos(due_date: str = "") -> str:
    """등록된 할 일을 조회한다. 날짜를 주면 해당 날짜만, 생략하면 전체를 조회한다.

    Args:
        due_date: 선택 사항. 조회할 날짜, YYYY-MM-DD 형식. 비우면 전체 조회
    """
    if due_date and not valid_date(due_date):
        return "조회 날짜를 YYYY-MM-DD 형식의 유효한 날짜로 입력해 주세요."
    initialize_database()
    with sqlite3.connect(DB_PATH) as connection:
        if due_date:
            rows = connection.execute(
                "SELECT task, due_date FROM todos WHERE due_date = ? ORDER BY id",
                (due_date,),
            ).fetchall()
        else:
            rows = connection.execute(
                "SELECT task, due_date FROM todos ORDER BY due_date, id"
            ).fetchall()
    if not rows:
        return f"{due_date}에 등록된 할 일이 없습니다." if due_date else "등록된 할 일이 없습니다."
    return "\n".join(f"{row_date} {task}" for task, row_date in rows)


if __name__ == "__main__":
    print("[등록 1]", add_todo.invoke({"task": "면접 질문 정리", "due_date": "2026-12-20"}))
    print("[등록 2]", add_todo.invoke({"task": "파이썬 복습", "due_date": "2026-12-22"}))
    print("[잘못된 날짜 등록]", add_todo.invoke({"task": "날짜 오류 시험", "due_date": "2026-13-40"}))
    print("[전체 조회]\n" + list_todos.invoke({}))
    print("[할 일 없는 날 조회]\n" + list_todos.invoke({"due_date": "2026-12-31"}))
