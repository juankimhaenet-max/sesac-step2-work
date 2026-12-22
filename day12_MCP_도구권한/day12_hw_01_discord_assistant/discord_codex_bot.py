"""비공개 Discord 채널에서 Codex 대화와 이미지 생성을 실행한다."""

import json
import os
import re
import socket
import sqlite3
import subprocess
import sys
import time
import uuid
import threading
import bot_team
from pathlib import Path

import requests
from dotenv import dotenv_values

from image_server import CODEX_MODEL, codex_launcher, generate_image, read_events, stop_codex
from bot_tasks import active, dispatch, execute, interpret, open_db, KST
from datetime import datetime
from bot_feeds import NEWS_CHANNEL, entries, subscribe, poll, news_cards

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "utils"))
from env_tools import find_env

CHANNEL_ID = "1584475971673784350"
GUILD_ID = "1584442902413709365"
API = "https://discord.com/api/v10"


def api(method, route, token, *, automatic=False, **kwargs):
    timeout = kwargs.pop("timeout",30)
    for attempt in range(5):
        if automatic and not active():
            raise RuntimeError("자동화 휴식 시간")
        response = requests.request(method, API + route,
                                    headers={"Authorization": f"Bot {token}"},
                                    timeout=timeout, **kwargs)
        if response.status_code != 429:
            response.raise_for_status()
            return response.json() if response.content else None
        time.sleep(float(response.json().get("retry_after", 2)))
    raise RuntimeError("Discord 요청 제한")


def send(token, text):
    for offset in range(0, len(text), 1900):
        api("POST", f"/channels/{CHANNEL_ID}/messages", token,
            json={"content": text[offset:offset + 1900], "allowed_mentions": {"parse": []}})


def ask_codex(text, history):
    codex = codex_launcher()
    if not codex:
        raise RuntimeError("Codex CLI를 찾지 못했습니다.")
    prompt = (
        "Discord의 프로젝트 도우미다. 한국어로 답한다. 프로젝트 파일은 읽기 전용으로 확인한다. "
        "비밀번호, 토큰, .env 내용은 읽거나 공개하지 않는다. "
        "이미지 생성 요청은 !이미지 설명 명령을 안내한다.\n"
        + json.dumps([{**m, "content": m["content"][:1200]} for m in history[-12:]], ensure_ascii=False)
        + "\n사용자: " + text
    )
    process = subprocess.Popen(
        [codex, "exec", "--ignore-user-config", "--skip-git-repo-check",
         "-m", CODEX_MODEL, "-c", 'model_reasoning_effort="low"', "-s", "read-only", "-C", str(HERE), "--json", "-"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, encoding="utf-8", errors="replace", start_new_session=os.name != "nt",
    )
    try:
        stdout, _ = process.communicate(prompt, timeout=180)
    except subprocess.TimeoutExpired:
        stop_codex(process)
        raise RuntimeError("Codex 응답 시간이 초과됐습니다.") from None
    _, answer = read_events(stdout)
    if process.returncode or not answer:
        raise RuntimeError("Codex 실행에 실패했습니다. CLI 로그인 상태를 확인해 주세요.")
    return answer


def handle(token, text, history, source_id="manual"):
    if text.strip() in ("!새대화", "/새대화"):
        send(token, "새 대화를 시작합니다.")
        return []
    if text.strip() in ("!도움말", "/도움말"):
        send(token, "!자동화 → 일정·요약 설정 확인 / 매주 월요일 10시에 회의 알려 줘\n오늘 할 일 추가해 줘 / 할 일 보여 줘 / 2번 완료해 줘\n내일 오전 10시에 회의 알려 줘 / 일정 보여 줘 / 1번 일정 취소해 줘 / 서버 정보 보여 줘 / 공지 보내 줘\nAI 뉴스 보여 줘 / GitHub 소유자/저장소 구독해 줘 / 유튜브 채널 ID 구독해 줘\n일반 메시지 → Codex 대화\n!이미지 그림 설명 → 이미지 생성 및 첨부\n!새대화 → 대화 기록 초기화")
        return history
    if text.strip() in ("!자동화", "!저녁요약 켜기", "!저녁요약 끄기"):
        with open_db() as db:
            if text.startswith("!저녁요약"):
                db.execute("INSERT OR REPLACE INTO automation VALUES ('digest',?)",
                           ("on" if text.endswith("켜기") else "off",))
            enabled = dict(db.execute("SELECT name,value FROM automation")).get("digest", "on")
        send(token, f"공휴일 제외 평일 09:15~17:30 직전(KST) · 오전 10시 아침 안내 · 오후 5시 20분 미완료 개인 요약 {enabled} · AI 뉴스 10:30 3건 · 일정 5초 간격\n"
                    "매일(주말 제외) / 평일 / 매주 반복 알림 가능 · !저녁요약 끄기 / !저녁요약 켜기")
        return history
    explicit_image = text.startswith(("!이미지 ", "/이미지 "))
    action = {"action": "image"} if explicit_image else interpret(text, history, ask_codex)
    if action.get("action") == "image":
        description = text.split(" ", 1)[1].strip() if explicit_image else text
        send(token, "이미지를 만들고 있습니다. 최대 3분 정도 걸릴 수 있어요.")
        result = generate_image(description, "discord-" + uuid.uuid4().hex[:12])
        match = re.search(r"이미지를 저장했습니다: (.+\.png) \(", result)
        if not match:
            send(token, "이미지 생성에 실패했습니다. Codex 로그인 또는 실행 상태를 확인해 주세요.")
            return history
        path = Path(match[1]).resolve()
        if not path.is_relative_to((HERE / "outputs").resolve()):
            raise RuntimeError("이미지 저장 경로 오류")
        with path.open("rb") as image:
            api("POST", f"/channels/{CHANNEL_ID}/messages", token,
                data={"payload_json": json.dumps({"content": "요청한 이미지입니다.",
                                                  "allowed_mentions": {"parse": []}})},
                files={"files[0]": (path.name, image, "image/png")})
        return history
    if action.get("action") == "clarify":
        answer = action["reply"]
    elif action.get("action") == "subscribe":
        try:
            answer = subscribe(action["kind"], action["source"])
        except (ValueError, requests.RequestException):
            answer = "구독 대상을 확인해 주세요. GitHub는 소유자/저장소, 유튜브는 UC로 시작하는 채널 ID가 필요해요."
    elif action.get("action") == "news":
        headlines = entries("news", "인공지능 AI")
        cards = news_cards([("인공지능 AI", e) for e in headlines[:3]])
        if cards:
            api("POST", f"/channels/{CHANNEL_ID}/messages", token,
                json={"embeds":cards, "allowed_mentions":{"parse":[]}})
        answer = f"최신 AI 뉴스 {len(cards)}개를 여기에서만 보여 드려요." if cards else "새 기사를 찾지 못했어요."
    elif action.get("action") == "server_info":
        guild = api("GET", f"/guilds/{GUILD_ID}", token)
        channels = api("GET", f"/guilds/{GUILD_ID}/channels", token)
        answer = f"서버: {guild['name']}\n채널 {len(channels)}개\n소유자만 새싹봇 관리 기능을 사용할 수 있어요."
    elif action.get("action") == "announce" and "공지" not in text:
        answer = "공개하려면 ‘알림 채널에 공지해 줘’라고 요청해 주세요."
    elif action.get("action") == "announce":
        api("POST", "/channels/1584442979014287390/messages", token,
            json={"content": "📢 " + action["task"], "allowed_mentions": {"parse": []}})
        answer = "🔔알림 채널에 공지를 보냈어요."
    elif action.get("action") != "chat":
        try:
            public = action.get("action") == "remind" and action.get("announce") is True and "공지" in text
            answer = execute(action, "1584442979014287390" if public else CHANNEL_ID, source_id)
            if public:
                answer = "🔔알림 채널 공개 예약 · " + answer
        except (ValueError, KeyError) as error:
            answer = str(error)
    else:
        answer = action.get("reply") or ask_codex(text, history)
    send(token, answer)
    return [*history, {"role": "user", "content": text},
            {"role": "assistant", "content": answer}][-12:]


def main():
    if sys.stdout is None:
        sys.stdout = (HERE / "outputs/bridge.log").open("a", encoding="utf-8", buffering=1)
    if sys.stderr is None:
        sys.stderr = (HERE / "outputs/bridge-error.log").open("a", encoding="utf-8", buffering=1)
    lock = socket.socket()
    lock.bind(("127.0.0.1", 18513))
    print("Codex available:", bool(codex_launcher()), flush=True)
    values = dotenv_values(find_env(HERE))
    token = values["DISCORD_TOKEN"]
    owner = api("GET", f"/guilds/{GUILD_ID}", token)["owner_id"]
    import team_buttons
    threading.Thread(target=team_buttons.run, args=(api, token, owner), daemon=True).start()
    threading.Thread(target=bot_team.run, args=(api, token, owner), daemon=True).start()
    def dispatch_reminders():
        while True:
            try:
                if not active():
                    time.sleep(5)
                    continue
                dispatch(datetime.now(KST), CHANNEL_ID, lambda channel, body, nonce:
                         api("POST", f"/channels/{channel}/messages", token, automatic=True,
                             json={"content": body, "nonce": nonce, "enforce_nonce": True,
                                   "allowed_mentions": {"parse": []}}))
            except Exception as error:
                print("Reminder retry:", type(error).__name__, flush=True)
            time.sleep(5)
    threading.Thread(target=dispatch_reminders, daemon=True).start()
    def dispatch_feeds():
        while True:
            try:
                if not active():
                    time.sleep(5)
                    continue
                poll(lambda payload: api("POST", f"/channels/{NEWS_CHANNEL}/messages", token, automatic=True,
                                     json=payload), allowed=active)
            except Exception as error:
                print("Feeds retry:", type(error).__name__, flush=True)
            time.sleep(300 - time.time() % 300)
    threading.Thread(target=dispatch_feeds, daemon=True).start()
    with sqlite3.connect(HERE / "checkpoint.bridge.db") as db:
        db.execute("CREATE TABLE IF NOT EXISTS state (id INTEGER PRIMARY KEY, cursor TEXT, history TEXT)")
        row = db.execute("SELECT cursor, history FROM state WHERE id=1").fetchone()
        recent = api("GET", f"/channels/{CHANNEL_ID}/messages", token, params={"limit": 1})
        cursor = row[0] if row else (recent[0]["id"] if recent else "0")
        history = json.loads(row[1]) if row else []
        print("Discord Codex bridge ready", flush=True)
        while True:
            try:
                messages = api("GET", f"/channels/{CHANNEL_ID}/messages", token,
                               params={"limit": 100, "after": cursor})
                for message in sorted(messages, key=lambda item: int(item["id"])):
                    cursor = message["id"]
                    # 실행 전에 수신 처리를 저장해 재시작 시 이미지 생성 중복을 막는다.
                    db.execute("INSERT OR REPLACE INTO state VALUES (1, ?, ?)",
                               (cursor, json.dumps(history, ensure_ascii=False)))
                    db.commit()
                    if message["author"].get("bot") or message["author"]["id"] != owner:
                        continue
                    text = message.get("content", "").strip()
                    if not text:
                        continue
                    try:
                        history = handle(token, text, history, message["id"])
                    except Exception as error:
                        print("Request failed:", type(error).__name__, flush=True)
                        import traceback
                        traceback.print_exc()
                        send(token, "요청 처리에 실패했습니다. 잠시 뒤 다시 요청해 주세요.")
                    db.execute("UPDATE state SET history=? WHERE id=1",
                               (json.dumps(history, ensure_ascii=False),))
                    db.commit()
                time.sleep(4)
            except requests.RequestException as error:
                print("Connection retry:", type(error).__name__, flush=True)
                time.sleep(10)


if __name__ == "__main__":
    main()
