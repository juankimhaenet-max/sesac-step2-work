"""AI Innovator 전용 업무와 공개 저장소 알림. 개인 비서와 데이터 분리."""
import re
import sqlite3
import time
from datetime import date, datetime
from pathlib import Path

import requests
from bot_access import team_access
from bot_tasks import KST, active

WORK = "1584492129252544553"
LOG = "1584492137091702925"
DB = Path(__file__).with_name("checkpoint.team.db")


def connect():
    db = sqlite3.connect(DB, timeout=15)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS tasks(
        id INTEGER PRIMARY KEY, who TEXT, due TEXT, title TEXT, done TEXT);
    CREATE TABLE IF NOT EXISTS state(k TEXT PRIMARY KEY, v TEXT);
    CREATE TABLE IF NOT EXISTS seen(url TEXT PRIMARY KEY);
    """)
    return db


def get(db, key):
    row = db.execute("SELECT v FROM state WHERE k=?", (key,)).fetchone()
    return row[0] if row else ""


def put(db, key, value):
    db.execute("INSERT OR REPLACE INTO state VALUES (?,?)", (key, value))


def summary(db, today, evening=False):
    rows = db.execute("SELECT id,who,due,title,done FROM tasks WHERE done IS NULL OR done=? ORDER BY due,id",
                      (today,)).fetchall()
    lines = ["### " + ("🌙 마감 요약" if evening else "☀️ 팀 브리핑") + " · " + today]
    done = sum(bool(r[4]) for r in rows)
    lines.append(f"오늘 완료 {done}건 · 남은 업무 {len(rows)-done}건")
    for number, who, due, title, finished in rows:
        tag = "✅" if finished else "🔴 지연" if due < today else "🟡 오늘" if due == today else "⬜"
        lines.append(f"{tag} **{number}** · {who} · {due[5:]} · {title}")
    if not rows:
        lines.append("등록된 업무가 없어요. `!업무추가 담당자 YYYY-MM-DD 내용`으로 시작하세요.")
    return "\n".join(lines)


def github(repo):
    items = []
    for endpoint in ("commits", "pulls"):
        params = {"per_page": 30}
        if endpoint == "pulls":
            params.update(state="all", sort="created", direction="desc")
        res = requests.get(f"https://api.github.com/repos/{repo}/{endpoint}", params=params, timeout=10)
        res.raise_for_status()
        for x in res.json():
            label = ("PR #" + str(x["number"]) + " · " + x["title"] if endpoint == "pulls"
                     else "커밋 " + x["sha"][:7] + " · " + x["commit"]["message"].partition("\n")[0])
            items.append((x["html_url"], label[:140]))
    return items


def command(db, text, owner, today):
    cmd, _, arg = text.strip().partition(" ")
    if cmd == "!업무목록":
        return summary(db, today)
    if cmd == "!업무추가":
        try:
            who, due, title = arg.split(maxsplit=2)
            due = date.fromisoformat(due).isoformat()
            if len(who) > 40 or len(title) > 140:
                raise ValueError
        except ValueError:
            return "사용법 · !업무추가 담당자 YYYY-MM-DD 내용(140자 이내)"
        n = db.execute("INSERT INTO tasks(who,due,title) VALUES (?,?,?)", (who,due,title)).lastrowid
        return f"📋 {n}번 등록 · {who} · {due} · {title}"
    if cmd in ("!업무완료", "!업무재개"):
        if not re.fullmatch("[0-9]{1,10}", arg.strip()):
            return "업무 번호를 입력하세요."
        done = today if cmd == "!업무완료" else None
        changed = db.execute("UPDATE tasks SET done=? WHERE id=? AND (done IS NULL) != (? IS NULL)",
                             (done, arg.strip(), done)).rowcount
        return (f"{arg}번 " + ("완료 ✅" if done else "재개 ⬜")) if changed else "번호와 현재 상태를 확인해 주세요."
    if cmd == "!저장소":
        if not owner:
            return "저장소는 서버 소유자만 설정할 수 있어요."
        repo = arg.strip().removeprefix("https://github.com/").rstrip("/").removesuffix(".git")
        if not repo:
            return get(db,"repo") or "공개 저장소 미등록 · !저장소 소유자/저장소"
        if repo == "해제":
            put(db, "repo", "")
            return "저장소 알림을 중지했어요."
        if not re.fullmatch(r"[\w-]+/[\w.-]+", repo) or repo.split("/")[1] in (".",".."):
            return "사용법 · !저장소 소유자/저장소"
        try:
            items = github(repo)
        except requests.RequestException:
            return "공개 저장소를 조회하지 못했어요. 기존 설정은 유지합니다."
        db.executemany("INSERT OR IGNORE INTO seen VALUES (?)", [(url,) for url,_ in items])
        put(db,"repo",repo)
        return f"🛠️ {repo} 연결 완료 · 새 커밋과 PR부터 개발로그에 표시합니다."


def automate(db, now, post, allowed=active):
    if not active(now):
        return
    day = now.date().isoformat()
    evening = (now.hour, now.minute) >= (17,20)
    slot = "pm" if evening else "am"
    if get(db,slot) != day and allowed():
        post(WORK, summary(db,day,evening), slot+day, True)
        with db:
            put(db,slot,day)
    repo = get(db,"repo")
    if not repo or not allowed() or now.timestamp()-float(get(db,"checked") or 0)<180:
        return
    with db:
        put(db,"checked",str(now.timestamp()))
    for url,label in reversed(github(repo)):
        if not allowed():
            return
        if not db.execute("SELECT 1 FROM seen WHERE url=?", (url,)).fetchone():
            post(LOG, f"**{repo}** · {label}\n<{url}>", None, True)
            with db:
                db.execute("INSERT INTO seen VALUES (?)", (url,))


BOARD = "1584492679411142678"


def dashboard(db):
    today = datetime.now(KST).date().isoformat()
    total, done, people = db.execute(
        "SELECT COUNT(*),COUNT(done),COUNT(DISTINCT who) FROM tasks"
    ).fetchone()
    pct = round(done * 100 / total) if total else 0
    filled = round(done * 16 / total) if total else 0
    bar = "█" * filled + "░" * (16 - filled)
    progress = f"`{bar}`  **{pct}%**" if total else "첫 업무를 등록하면 여기에 진행률이 표시돼요."
    urgent = db.execute("SELECT COUNT(*) FROM tasks WHERE done IS NULL AND due<=?", (today,)).fetchone()[0]
    rows = db.execute("SELECT id,who,due,title FROM tasks WHERE done IS NULL ORDER BY due,id LIMIT 3")
    upcoming = "\n".join(f"`{'지연' if d < today else '오늘' if d == today else d[5:]}`  {who}  ·  {title[:48]}" for _,who,d,title in rows)
    fields = [{"name":label,"value":f"**{n}**","inline":True}
              for label,n in [("완료",done),("진행 중",total-done),("오늘까지 미완료",urgent)]]
    if upcoming:
        fields.append({"name":"다가오는 마감  /  기한순", "value":upcoming})
    return {"content":"","allowed_mentions":{"parse":[]},
            "components":[{"type":1,"components":[
                {"type":2,"style":1,"label":"업무 추가","custom_id":"team:add"},
                {"type":2,"style":3,"label":"완료","custom_id":"team:finish:0"},
                {"type":2,"style":2,"label":"전체 보기","custom_id":"team:all:0"},
                {"type":2,"style":2,"label":"내 업무","custom_id":"team:mine:0"}]},
                {"type":1,"components":[
                {"type":2,"style":2,"label":"수정","custom_id":"team:edit:0"},
                {"type":2,"style":2,"label":"재개","custom_id":"team:reopen:0"},
                {"type":2,"style":4,"label":"삭제","custom_id":"team:delete:0"}]}],
            "embeds":[{"title":"AI Innovator   /   전체 진행률", "description":progress,
                       "color":0x60E4BA if total and done == total else 0xAB93FC,
                       "fields":fields,"footer":{"text":"오늘 마감과 지연 업무부터 확인하세요"}}]}


def run(api,token,owner):
    db = connect()

    def post(channel,body,nonce,automatic):
        for offset in range(0,len(body),1850):
            payload = {"content":body[offset:offset+1850],"allowed_mentions":{"parse":[]}}
            if channel == WORK and offset == 0 and body.startswith("### "):
                title, _, details = body.partition("\n")
                payload.update(content="", embeds=[{"title":title[4:], "description":details, "color":0xAB93FC}])
            if nonce:
                payload.update(nonce=f"{nonce}-{offset//1850}",enforce_nonce=True)
            api("POST",f"/channels/{channel}/messages",token,json=payload,automatic=automatic)

    board_day = datetime.now(KST).date()
    refresh = False
    print("Team worker ready",flush=True)
    while True:
        try:
            messages = api("GET",f"/channels/{WORK}/messages",token,
                           params={"after":get(db,"cursor") or "0","limit":100})
            for m in sorted(messages,key=lambda x:int(x["id"])):
                reply = None
                with db:
                    if not m["author"].get("bot") and m.get("content","").startswith("!"):
                        uid = m["author"]["id"]
                        if team_access(api,token,uid,owner):
                            reply = command(db,m["content"],uid==owner,datetime.now(KST).date().isoformat())
                    put(db,"cursor",m["id"])
                if reply:
                    refresh = refresh or m["content"].startswith("!업무")
                    post(WORK,reply,m["id"],False)
            now = datetime.now(KST)
            if refresh or (board_day != now.date() and active(now)):
                api("PATCH",f"/channels/{WORK}/messages/{BOARD}",token,json=dashboard(db),automatic=not refresh)
                board_day = now.date()
                refresh = False
            automate(db,datetime.now(KST),post)
        except Exception as error:
            print("Team retry:",type(error).__name__,flush=True)
        time.sleep(5)
