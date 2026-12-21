"""모델 없이 stdio로 비서 MCP 도구를 직접 확인한다."""

import asyncio
import re
import sys
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from fastmcp import Client
from fastmcp.client.transports import StdioTransport

SERVER = Path(__file__).resolve().parents[1] / "assistant_server.py"
EXPECTED_HINTS = {
    "send_file": False,
    "search_videos": True,
    "add_todo": False,
    "list_todos": True,
    "update_todo": False,
    "delete_todo": False,
    "find_public_holidays": True,
    "days_until": True,
}


async def call(client, name, **arguments):
    result = await client.call_tool(name, arguments)
    value = result.content[0].text
    shown = ", ".join(f"{key}={value!r}" for key, value in arguments.items())
    print(f"{name}({shown}) -> {value}")
    return value


async def main():
    with TemporaryDirectory() as directory:
        test_db = Path(directory) / "todos.db"
        transport = StdioTransport(
            command=sys.executable,
            args=[str(SERVER)],
            env={"ASSISTANT_TODO_DB_PATH": str(test_db)},
        )
        async with Client(transport) as client:
            print("도구 목록")
            hints = {}
            for tool in await client.list_tools():
                hint = tool.annotations.read_only_hint if tool.annotations else None
                hints[tool.name] = hint
                print(f"- {tool.name} (읽기 전용 표시: {hint})")
            assert hints == EXPECTED_HINTS
            assert test_db.is_file()

            empty = "등록된 할 일이 없습니다."
            when = "2026-12-25"
            assert await call(client, "list_todos") == empty
            added = await call(client, "add_todo", date=when, task="RAG 평가 노트 정리")
            match = re.match(r"(\d+)번 할 일로 ", added)
            assert match, added
            todo_id = int(match[1])
            assert await call(client, "list_todos", date=when) == f"{todo_id}번 {when} RAG 평가 노트 정리"
            changed = await call(client, "update_todo", todo_id=todo_id, task="스터디 노트 정리")
            assert changed == f"{todo_id}번 할 일을 {when} '스터디 노트 정리'로 바꿨습니다."
            assert await call(client, "list_todos") == f"{todo_id}번 {when} 스터디 노트 정리"
            assert await call(client, "delete_todo", todo_id=todo_id) == f"{todo_id}번 할 일을 지웠습니다."
            assert await call(client, "list_todos") == empty

            holiday = await call(client, "find_public_holidays", year=2026, month=12)
            today = date.today().isoformat()
            remaining = await call(client, "days_until", target_date=today)
            assert remaining == f"오늘부터 {today}까지 0일 남았습니다."
            assert re.search(r"^2026-12-25 .+", holiday, re.MULTILINE), holiday
            print("1단계 테스트 통과")


if __name__ == "__main__":
    asyncio.run(main())
