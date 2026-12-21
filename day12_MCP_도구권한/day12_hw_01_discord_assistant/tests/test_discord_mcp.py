"""모델 없이 비서와 디스코드 MCP를 연결해 연습 서버를 읽는다."""

import asyncio
import json
import re
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import requests
from dotenv import dotenv_values
from fastmcp import Client
from fastmcp.client.group import ClientGroup
from fastmcp.client.transports import StdioTransport

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE.parent / "utils"))
from env_tools import find_env

GUILD_NAME = "SESAC_AI agent"


def discord_text(result):
    """Spring MCP가 JSON 문자열로 감싼 도구 결과를 일반 텍스트로 읽는다."""
    value = result.content[0].text
    return json.loads(value) if value.startswith('"') else value


def find_guild_id(token):
    """봇이 참가한 서버 가운데 과제 연습 서버의 ID를 찾는다."""
    try:
        response = requests.get(
            "https://discord.com/api/v10/users/@me/guilds",
            headers={"Authorization": f"Bot {token}"},
            params={"limit": 200},
            timeout=10,
        )
        response.raise_for_status()
    except requests.RequestException:
        raise RuntimeError("Discord 서버 목록을 조회하지 못했습니다. 봇 토큰을 확인해 주세요.") from None
    matches = [guild["id"] for guild in response.json() if guild["id"] == "1584442902413709365"]
    if len(matches) != 1:
        raise RuntimeError(f"봇이 참가한 서버에서 '{GUILD_NAME}'을 하나로 확인할 수 없습니다.")
    return matches[0]


async def main():
    servers = json.loads((HERE / "mcp.json").read_text(encoding="utf-8"))["mcpServers"]
    jar = HERE / servers["discord"]["args"][1]
    if not jar.is_file():
        raise RuntimeError(f"Discord MCP v1.0.0 릴리스 JAR가 필요합니다: {jar}")

    env_path = find_env(HERE)
    token = dotenv_values(env_path).get("DISCORD_TOKEN") if env_path else None
    if not token:
        raise RuntimeError("저장소 맨 위 .env에 DISCORD_TOKEN을 설정해 주세요.")
    guild_id = await asyncio.to_thread(find_guild_id, token)

    with TemporaryDirectory() as directory:
        group = ClientGroup({
            "assistant": Client(StdioTransport(
                **servers["assistant"],
                cwd=str(HERE),
                env={"ASSISTANT_TODO_DB_PATH": str(Path(directory) / "todos.db")},
            )),
            "discord": Client(StdioTransport(
                **servers["discord"],
                cwd=str(HERE),
                env={"DISCORD_TOKEN": token},
            ), timeout=45),
        })
        async with group:
            tools = await group.list_tools()
            print(f"묶은 도구 {len(tools)}개")
            print("| 도구 이름 | 읽기 전용 표시 | 파괴 표시 |")
            print("|---|---|---|")
            for tool in tools:
                annotations = tool.annotations
                read_only = annotations.read_only_hint if annotations else None
                destructive = annotations.destructive_hint if annotations else None
                print(f"| {tool.name} | {read_only} | {destructive} |")
            names = {tool.name for tool in tools}
            assert {"assistant_list_todos", "discord_list_channels", "discord_read_messages"} <= names

            result = await group.call_tool("discord_list_channels", {"guildId": guild_id})
            channel_list = discord_text(result)
            channels = re.findall(r"^- TEXT channel: (.+) \(ID: (\d+)\)\s*$", channel_list, re.MULTILINE)
            print(f"\n[{GUILD_NAME} 텍스트 채널]")
            for name, channel_id in channels:
                print(f"- #{name}: {channel_id}")

            study_ids = [channel_id for name, channel_id in channels if re.sub(r"^[^\w]+", "", name) in ("study", "공부")]
            if len(study_ids) != 1:
                raise RuntimeError(f"연습 서버에서 #study 채널을 하나로 확인할 수 없습니다.\n{channel_list}")
            result = await group.call_tool("discord_read_messages", {"channelId": study_ids[0], "count": "10"})
            messages = discord_text(result)
            print("\n[#study 최근 메시지]")
            print(messages)
            if not re.search(r"```[^\s`]", messages):
                raise RuntimeError("#study의 메시지 본문을 읽지 못했습니다. Message Content Intent를 확인해 주세요.")


if __name__ == "__main__":
    asyncio.run(main())
