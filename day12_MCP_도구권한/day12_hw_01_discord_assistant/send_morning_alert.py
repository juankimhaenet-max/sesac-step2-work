"""모델 없이 오늘 할 일과 이번 달 공휴일을 알림 채널로 보낸다."""

import asyncio
import json
import shutil
import sys
from datetime import datetime
from bot_tasks import KST, active
from pathlib import Path

from dotenv import dotenv_values
from fastmcp import Client
from fastmcp.client.group import ClientGroup
from fastmcp.client.transports import StdioTransport

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "utils"))
from env_tools import find_env


def result_text(result):
    value = result.content[0].text
    return json.loads(value) if value.startswith('"') else value


async def main():
    if not active():
        print("자동화 휴식 시간")
        return
    values = dotenv_values(find_env(HERE))
    channel_id = (values.get("DISCORD_ALERT_CHANNEL_ID") or "").strip()
    token = values.get("DISCORD_TOKEN")
    if not channel_id or not token:
        raise RuntimeError("DISCORD_TOKEN과 DISCORD_ALERT_CHANNEL_ID를 설정해 주세요.")
    settings = json.loads((HERE / "mcp.json").read_text(encoding="utf-8"))["mcpServers"]
    java = shutil.which("java")
    if not java:
        raise RuntimeError("Java 실행 파일을 찾지 못했습니다.")
    group = ClientGroup({
        "assistant": Client(StdioTransport(
            command=sys.executable, args=[str(HERE / "assistant_server.py")], cwd=str(HERE),
            env={"DATA_GO_KR_KEY": values.get("DATA_GO_KR_KEY") or ""},
        )),
        "discord": Client(StdioTransport(
            command=java, args=settings["discord"]["args"], cwd=str(HERE),
            env={"DISCORD_TOKEN": token},
        ), timeout=90),
    })
    async with group:
        today = datetime.now(KST).date()
        todos = result_text(await group.call_tool("assistant_list_todos", {"date": today.isoformat()}))
        holidays = result_text(await group.call_tool(
            "assistant_find_public_holidays", {"year": today.year, "month": today.month}
        ))
        message = f"{today.isoformat()} 아침 안내\n\n오늘 할 일\n{todos}\n\n이번 달 공휴일\n{holidays}"
        if not active():
            return
        previous = result_text(await group.call_tool(
            "discord_read_messages", {"channelId": channel_id, "count": "30"}
        ))
        if f"{today.isoformat()} 아침 안내" in previous or not active():
            return
        sent = result_text(await group.call_tool(
            "discord_send_message", {"channelId": channel_id, "message": message}
        ))
        recent = result_text(await group.call_tool(
            "discord_read_messages", {"channelId": channel_id, "count": "10"}
        ))
        if message not in recent:
            raise RuntimeError("전송한 안내문을 알림 채널에서 확인하지 못했습니다.")
        print(message)
        print("\n전송 결과:", sent)
        print("알림 채널 게시 확인 완료")


if __name__ == "__main__":
    asyncio.run(main())
