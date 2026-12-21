"""Codex에서 실행할 Discord MCP 래퍼. 토큰은 자식 프로세스 환경에만 전달한다."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from dotenv import dotenv_values

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "utils"))
from env_tools import find_env


def main():
    env_path = find_env(HERE)
    values = dotenv_values(env_path) if env_path else {}
    token = values.get("DISCORD_TOKEN")
    if not token:
        print("DISCORD_TOKEN 설정이 필요합니다.", file=sys.stderr)
        return 1
    settings = json.loads((HERE / "mcp.json").read_text(encoding="utf-8"))["mcpServers"]["discord"]
    java = shutil.which(settings["command"])
    if not java:
        java_home = os.environ.get("JAVA_HOME")
        candidate = Path(java_home) / "bin/java.exe" if java_home else None
        java = str(candidate) if candidate and candidate.is_file() else None
    if not java:
        print("Java 실행 파일을 찾을 수 없습니다.", file=sys.stderr)
        return 1
    environment = os.environ.copy()
    environment["DISCORD_TOKEN"] = token
    return subprocess.run([java, *settings["args"]], cwd=HERE, env=environment).returncode


if __name__ == "__main__":
    raise SystemExit(main())
