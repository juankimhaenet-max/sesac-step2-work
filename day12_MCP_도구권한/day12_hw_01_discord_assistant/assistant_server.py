"""할 일과 공휴일을 다루는 비서 MCP 서버."""

import calendar
import os
import re
import sqlite3
import sys
from datetime import date
from pathlib import Path

import requests
from dotenv import dotenv_values
from fastmcp import FastMCP

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "utils"))
from env_tools import find_env

mcp = FastMCP("Study Assistant")
TODO_DB = Path(os.environ.get("ASSISTANT_TODO_DB_PATH") or Path(__file__).with_name("todos.db")).resolve()
API_URL = "https://apis.data.go.kr/B090041/openapi/service/SpcdeInfoService/getRestDeInfo"


def _connect():
    """서버 시작 시 준비한 할 일 DB에 연결한다."""
    return sqlite3.connect(TODO_DB)



@mcp.tool(annotations={"readOnlyHint": False})
def add_todo(date: str, task: str) -> str:
    """date(YYYY-MM-DD) 날짜에 할 일 task 를 등록하고 번호를 알려 줍니다. 할 일을 등록하거나 저장해 달라고 할 때 씁니다."""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):  # YYYY-MM-DD 꼴이 아니면 저장하지 않고 안내 문장
        return "날짜 형식이 올바르지 않습니다. YYYY-MM-DD 형식이 필요합니다."
    conn = _connect()
    cursor = conn.execute("INSERT INTO todos (date, task) VALUES (?, ?)", (date, task))
    conn.commit()
    conn.close()
    return f"{cursor.lastrowid}번 할 일로 {date}에 '{task}'를 등록했습니다."


@mcp.tool(annotations={"readOnlyHint": True})
def list_todos(date: str = "") -> str:
    """등록한 할 일을 번호와 함께 날짜순으로 돌려줍니다. date(YYYY-MM-DD)를 주면 그날 할 일만, 비워 두면 전체를 돌려줍니다. 할 일 목록을 물을 때 씁니다."""
    conn = _connect()
    if date:  # 날짜를 주면 그날 할 일만
        rows = conn.execute("SELECT id, date, task FROM todos WHERE date = ? ORDER BY id", (date,)).fetchall()
    else:  # 날짜가 없으면 전체를 날짜순으로
        rows = conn.execute("SELECT id, date, task FROM todos ORDER BY date, id").fetchall()
    conn.close()
    if not rows:
        return "등록된 할 일이 없습니다."
    return "\n".join(f"{todo_id}번 {row_date} {task}" for todo_id, row_date, task in rows)


@mcp.tool(annotations={"readOnlyHint": False})
def update_todo(todo_id: int, date: str = "", task: str = "") -> str:
    """번호(todo_id)로 할 일을 찾아 날짜(YYYY-MM-DD)나 내용(task)을 바꿉니다. 비워 둔 것은 그대로 둡니다. 할 일을 고치거나 바꿔 달라고 할 때 씁니다."""
    if date and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        return "날짜 형식이 올바르지 않습니다. YYYY-MM-DD 형식이 필요합니다."
    conn = _connect()
    row = conn.execute("SELECT date, task FROM todos WHERE id = ?", (todo_id,)).fetchone()
    if row is None:  # 없는 번호는 예외 대신 안내 문장
        conn.close()
        return f"{todo_id}번 할 일이 없습니다. list_todos 로 번호 확인이 필요합니다."
    new_date, new_task = date or row[0], task or row[1]
    conn.execute("UPDATE todos SET date = ?, task = ? WHERE id = ?", (new_date, new_task, todo_id))
    conn.commit()
    conn.close()
    return f"{todo_id}번 할 일을 {new_date} '{new_task}'로 바꿨습니다."


@mcp.tool(annotations={"readOnlyHint": False})
def delete_todo(todo_id: int) -> str:
    """번호(todo_id)로 할 일을 지웁니다. 할 일을 지우거나 취소해 달라고 할 때 씁니다."""
    conn = _connect()
    deleted = conn.execute("DELETE FROM todos WHERE id = ?", (todo_id,)).rowcount
    conn.commit()
    conn.close()
    if not deleted:
        return f"{todo_id}번 할 일이 없습니다. list_todos 로 번호 확인이 필요합니다."
    return f"{todo_id}번 할 일을 지웠습니다."


@mcp.tool(annotations={"readOnlyHint": True})
def days_until(target_date: str) -> str:
    """오늘부터 target_date(YYYY-MM-DD)까지 남은 날수를 셉니다. 어느 날까지 며칠 남았는지 물을 때 씁니다."""
    text = str(target_date).strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return "날짜 형식이 올바르지 않습니다. YYYY-MM-DD 형식이 필요합니다."
    year, month, day = (int(part) for part in text.split("-"))
    if not 1 <= month <= 12 or not 1 <= day <= calendar.monthrange(year, month)[1]:
        return f"{text}은 존재하지 않는 날짜입니다. 날짜 확인이 필요합니다."
    left = (date(year, month, day) - date.today()).days  # 그날에서 기준 날짜를 뺀 날수입니다
    if left < 0:
        return f"{text}은 이미 지난 날짜입니다."
    return f"오늘부터 {text}까지 {left}일 남았습니다."



@mcp.tool(annotations={"readOnlyHint": True})
def find_public_holidays(year: int, month: int) -> str:
    """연도와 월에 해당하는 공휴일을 YYYY-MM-DD 이름으로 한 줄씩 돌려준다."""
    if not 1 <= month <= 12:
        return "월은 1 이상 12 이하 정수입니다."

    key = os.environ.get("DATA_GO_KR_KEY")
    if not key:
        env_path = find_env(Path(__file__).resolve().parent)
        key = dotenv_values(env_path).get("DATA_GO_KR_KEY") if env_path else None
    if not key:
        return "DATA_GO_KR_KEY가 설정되지 않았습니다."

    try:
        response = requests.get(
            API_URL,
            params={
                "solYear": year,
                "solMonth": f"{month:02d}",
                "ServiceKey": key,
                "_type": "json",
                "numOfRows": 50,
            },
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()["response"]
        if payload["header"]["resultCode"] != "00":
            return "특일 정보 API에서 오류 응답을 받았습니다. 인증키와 활용 신청 상태를 확인해 주세요."
        items = payload["body"]["items"] or {}
        found = items.get("item", [])
        if isinstance(found, dict):
            found = [found]
        lines = []
        for item in found:
            if item["isHoliday"] == "Y":
                day = str(item["locdate"])
                lines.append(f"{day[:4]}-{day[4:6]}-{day[6:8]} {item['dateName']}")
    except (requests.RequestException, ValueError, TypeError, KeyError):
        return "특일 정보를 받지 못했습니다. DATA_GO_KR_KEY와 API 응답 상태를 확인해 주세요."

    return "\n".join(lines) or f"{year}년 {month}월에는 공휴일이 없습니다."


@mcp.tool(annotations={"readOnlyHint": True})
def search_videos(query: str, count: int = 3) -> str:
    """검색어로 유튜브 영상을 찾아 영상 id, 제목, 채널, 올린 날을 돌려줍니다. 주제에 맞는 영상을 찾을 때 씁니다."""
    search_params = {"part": "snippet", "q": query, "type": "video", "maxResults": count, "regionCode": "KR", "relevanceLanguage": "ko", "key": os.getenv("YOUTUBE_API_KEY", "")}
    response = requests.get("https://www.googleapis.com/youtube/v3/search", params=search_params, timeout=10)
    if response.status_code != 200:  # 키 문제나 할당량이면 예외 대신 안내 문장
        return f"유튜브 검색에 실패했습니다(상태 코드 {response.status_code}). .env 의 YOUTUBE_API_KEY 와 하루 할당량 확인이 필요합니다."
    items = response.json()["items"]  # 찾은 영상 목록
    if not items:  # 찾은 영상이 없으면 안내 문장
        return f"'{query}' 로 찾은 영상이 없습니다. 더 짧은 검색어로 다시 찾아 봅니다."
    lines = []
    for item in items:
        snippet = item["snippet"]  # 제목, 채널, 올린 날이 든 부분
        lines.append(f"{item['id']['videoId']} | {snippet['title']} | {snippet['channelTitle']} | {snippet['publishedAt'][:10]}")  # 올린 날은 앞 10자(YYYY-MM-DD)
    return "\n".join(lines)

@mcp.tool(annotations={"readOnlyHint": False, "destructiveHint": False})
def send_file(channelId: str, file_path: str, message: str = "") -> str:
    """과제 outputs 안의 PNG/JPEG/WebP/GIF 이미지(최대 10 MiB)를 Discord에 첨부한다."""
    import json
    import mimetypes
    outputs = Path(__file__).resolve().parent / "outputs"
    path = Path(file_path)
    path = (path if path.is_absolute() else outputs / path).resolve()
    if not path.is_relative_to(outputs.resolve()) or path.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
        raise ValueError("outputs 안의 이미지 파일만 첨부할 수 있습니다.")
    if not path.is_file() or not 0 < path.stat().st_size <= 10 * 1024 * 1024:
        raise ValueError("존재하는 10 MiB 이하 이미지가 필요합니다.")
    if not channelId.isdigit() or len(message) > 2000:
        raise ValueError("채널 ID 또는 메시지 길이를 확인해 주세요.")
    token = os.environ.get("DISCORD_TOKEN")
    if not token:
        raise ValueError("DISCORD_TOKEN이 설정되지 않았습니다.")
    with path.open("rb") as image:
        response = requests.post(
            f"https://discord.com/api/v10/channels/{channelId}/messages",
            headers={"Authorization": f"Bot {token}"},
            data={"payload_json": json.dumps({"content": message, "allowed_mentions": {"parse": []}})},
            files={"files[0]": (path.name, image, mimetypes.guess_type(path.name)[0])},
            timeout=60,
        )
    if response.status_code not in (200, 201):
        raise ValueError(f"이미지 첨부 실패: HTTP {response.status_code}. 첨부 권한과 파일 크기를 확인해 주세요.")
    sent = response.json()
    return json.dumps({"message_id": sent["id"], "channel_id": channelId,
                       "attachments": sent["attachments"]}, ensure_ascii=False)


if __name__ == "__main__":
    conn = _connect()
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS todos (id INTEGER PRIMARY KEY, date TEXT, task TEXT)")
        conn.commit()
    finally:
        conn.close()
    mcp.run(transport="stdio", show_banner=False)
