"""Discord 자연어 요청의 할 일·알림 저장과 실행."""
import json
import re
from bot_calendar import holidays, workday
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
from contextlib import contextmanager

HERE = Path(__file__).resolve().parent
KST = ZoneInfo("Asia/Seoul")


def active(now=None):
    local = (now or datetime.now(KST)).astimezone(KST)
    return (9, 15) <= (local.hour, local.minute) < (17, 30) and workday(local.date())


REPEATS = {"once": "한 번", "daily": "평일", "weekdays": "평일", "weekly": "매주"}


def next_due(due, repeat, now):
    if repeat == "once":
        return None
    due = due.astimezone(KST)
    if repeat not in REPEATS:
        raise ValueError("지원하지 않는 반복 주기입니다.")
    step = timedelta(days=7 if repeat == "weekly" else 1)
    while due <= now:
        due += step
    for _ in range(31):
        if holidays(due.date()) is None:
            raise ValueError("공휴일을 확인할 수 없어요. 잠시 후 다시 시도해 주세요.")
        if workday(due.date()):
            return due
        due += step
    raise ValueError("다음 운영일을 찾을 수 없어요.")


@contextmanager
def open_db():
    db = sqlite3.connect(HERE / "todos.db", timeout=20)
    db.execute("CREATE TABLE IF NOT EXISTS todos (id INTEGER PRIMARY KEY, date TEXT, task TEXT)")
    db.execute("CREATE TABLE IF NOT EXISTS completed_todos (todo_id INTEGER PRIMARY KEY)")
    db.execute("""CREATE TABLE IF NOT EXISTS reminders (
        id INTEGER PRIMARY KEY, due TEXT NOT NULL, task TEXT NOT NULL,
        channel_id TEXT NOT NULL, source_id TEXT UNIQUE NOT NULL, sent INTEGER DEFAULT 0)""")
    if "repeat_kind" not in {r[1] for r in db.execute("PRAGMA table_info(reminders)")}:
        db.execute("ALTER TABLE reminders ADD COLUMN repeat_kind TEXT NOT NULL DEFAULT 'once'")
    db.execute("CREATE TABLE IF NOT EXISTS automation (name TEXT PRIMARY KEY, value TEXT)")
    try:
        with db:
            yield db
    finally:
        db.close()


def execute(action, channel_id, source_id):
    """검증된 구조의 명령을 실행하고 사용자에게 보여 줄 결과를 돌려준다."""
    kind = action.get("action")
    with open_db() as db:
        if kind == "list":
            rows = db.execute("""SELECT t.id,t.date,t.task,c.todo_id FROM todos t
                LEFT JOIN completed_todos c ON t.id=c.todo_id ORDER BY t.date,t.id""").fetchall()
            return "\n".join(f"{i}번 {'✅' if done else '⬜'} {day} {task}"
                             for i, day, task, done in rows) or "등록된 할 일이 없습니다."
        if kind == "add":
            day = datetime.strptime(action["date"], "%Y-%m-%d").date().isoformat()
            task = action["task"].strip()
            if not task:
                raise ValueError("할 일 내용을 알려 주세요.")
            cursor = db.execute("INSERT INTO todos(date,task) VALUES (?,?)", (day, task))
            return f"{cursor.lastrowid}번 할 일로 {day} '{task}'를 등록했어요."
        if kind in ("complete", "delete"):
            number = action.get("todo_id")
            if not isinstance(number, int) or not db.execute("SELECT 1 FROM todos WHERE id=?", (number,)).fetchone():
                raise ValueError("목록에서 할 일 번호를 확인해 주세요.")
            if kind == "complete":
                db.execute("INSERT OR IGNORE INTO completed_todos VALUES (?)", (number,))
                return f"{number}번 할 일을 완료 처리했어요."
            db.execute("DELETE FROM todos WHERE id=?", (number,))
            db.execute("DELETE FROM completed_todos WHERE todo_id=?", (number,))
            return f"{number}번 할 일을 삭제했어요."
        if kind == "schedule":
            rows = db.execute("SELECT id,due,task,repeat_kind FROM reminders WHERE sent=0 ORDER BY julianday(due)")
            return "\n".join(f"{i}번 {datetime.fromisoformat(due).astimezone(KST):%Y-%m-%d %H:%M:%S} [{REPEATS[repeat]}] {task}"
                             for i, due, task, repeat in rows) or "예정된 일정이 없어요."
        if kind == "cancel":
            number = action.get("reminder_id")
            if type(number) is not int or not db.execute(
                "UPDATE reminders SET sent=-1 WHERE id=? AND sent=0", (number,)
            ).rowcount:
                raise ValueError("예정된 일정 번호를 확인해 주세요.")
            return f"{number}번 일정을 취소했어요."
        if kind == "remind":
            due = datetime.fromisoformat(action["due"])
            if due.tzinfo is None:
                due = due.replace(tzinfo=KST)
            if due <= datetime.now(KST):
                raise ValueError("앞으로의 알림 시간을 알려 주세요.")
            task = action["task"].strip()
            if not task:
                raise ValueError("알림 내용을 알려 주세요.")
            repeat = action.get("repeat", "once")
            if repeat not in REPEATS:
                raise ValueError("매일, 평일, 매주 중 반복 주기를 선택해 주세요.")
            if repeat != "once":
                due = next_due(due, repeat, datetime.now(KST))
            if not active(due):
                raise ValueError("자동 알림은 공휴일을 제외한 평일 09:15~17:30 직전(한국 시간)에만 가능해요. 시간을 다시 지정해 주세요.")
            db.execute("INSERT OR IGNORE INTO reminders(due,task,channel_id,source_id,repeat_kind) VALUES (?,?,?,?,?)",
                       (due.isoformat(), task, channel_id, source_id, repeat))
            return f"[{REPEATS[repeat]}] {due.astimezone(KST):%Y-%m-%d %H:%M:%S} (한국 시간) · {task}"
    raise ValueError("요청을 이해하지 못했어요. 날짜·내용 또는 할 일 번호를 알려 주세요.")



def quick_action(text):
    """표현이 명확한 단일 요청만 로컬에서 처리한다."""
    raw = text.strip().rstrip("?.!").strip()
    compact = re.sub(r"\s+", "", raw)
    if re.fullmatch(r"(할일|할일목록|할일리스트)(보여줘|알려줘|조회|확인)?", compact):
        return {"action":"list"}
    if re.fullmatch(r"(예약된|예정된|예약)?(일정|알림목록|일정목록)(보여줘|알려줘|조회|확인)?", compact):
        return {"action":"schedule"}
    if re.fullmatch(r"(현재)?서버(정보|현황)(보여줘|알려줘|조회)?", compact):
        return {"action":"server_info"}
    if re.fullmatch(r"(최신|오늘)?(AI)?뉴스(보여줘|알려줘|조회|보내줘)?", compact,re.I):
        return {"action":"news"}
    hit = re.fullmatch(r"(\d+)번할일(완료|삭제)(처리)?(해줘)?",compact)
    if hit:
        return {"action":"complete" if hit[2]=="완료" else "delete","todo_id":int(hit[1])}
    hit = re.fullmatch(r"(\d+)번(일정|알림)취소(해줘)?",compact)
    if hit:
        return {"action":"cancel","reminder_id":int(hit[1])}
    hit = re.fullmatch(r"(오늘|내일)\s*할\s*일에\s+(.+?)\s+추가해\s*줘",raw)
    if hit and not re.search(r"알려|예약|추가하고|공지|보내",hit[2]):
        day = datetime.now(KST).date()+timedelta(days=int(hit[1]=="내일"))
        return {"action":"add","date":day.isoformat(),"task":hit[2]}
    hit = re.fullmatch(r"(\d{1,4})\s*(분|시간)\s*(?:뒤|후)에?\s+(.+?)\s*알려\s*줘",raw)
    if hit and not re.search(r"공지|매일|매주|평일|채널",hit[3]):
        due = datetime.now(KST)+timedelta(minutes=int(hit[1])*(60 if hit[2]=="시간" else 1))
        return {"action":"remind","due":due.isoformat(),"task":hit[3]}
    return None

def interpret(text, history, ask):
    local = quick_action(text)
    if local:
        return local
    prompt = (
        f"현재 한국 시간은 {datetime.now(KST).isoformat()}이다. 아래 사용자 요청을 분류해 JSON 객체 하나만 출력하라. "
        '가능한 형식: {"action":"chat","reply":"사용자에게 바로 전달할 완성된 한국어 답변"}, {"action":"list"}, '
        '{"action":"add","date":"YYYY-MM-DD","task":"내용"}, '
        '{"action":"complete","todo_id":1}, {"action":"delete","todo_id":1}, '
        '{"action":"remind","due":"ISO8601+09:00","task":"알림 내용"}. '
        '반복을 명시한 경우에만 remind에 repeat를 추가한다. 매일 daily, 평일 weekdays, 매주 weekly. '
        '첫 due는 다음 실제 발생 시각이다. 다른 반복 주기나 시각이 모호하면 clarify. '
        '그림을 직접 그려 달라는 요청은 {"action":"image"}로 분류한다. '
        "할 일 삭제와 완료는 실제 번호를 아는 경우만 선택하고 모호하면 "
        '{"action":"clarify","reply":"확인 질문"}을 출력한다. '
        '외부 업데이트 구독은 {"action":"subscribe","kind":"news|github|youtube","source":"뉴스검색어 또는 owner/repo 또는 UC채널ID"}, '
        '최신 AI 뉴스 요청은 {"action":"news"}, 서버 현황은 {"action":"server_info"}, '
        '공지 요청은 {"action":"announce","task":"내용"}, '
        '일정 등록은 remind, 예정된 일정 목록은 {"action":"schedule"}, '
        '일정 취소는 명확한 일정 번호가 있을 때만 {"action":"cancel","reminder_id":1}, 아니면 clarify. '
        '예약 공지는 remind에 "announce":true를 추가한다. 명시적으로 공개 공지를 요청한 경우에만 사용한다. '
        "일정 시간에 알림을 요청하는 것도 remind다. 할 일 목록 요청은 list, 시간 뒤 알려달라는 요청은 remind다. 일반 대화는 chat이다.\n"
        "사용자 요청: " + text
    )
    raw = ask(prompt, history).strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1].rsplit("```", 1)[0]
    return json.loads(raw)

def dispatch(now, private_channel, post):
    if not active(now):
        return
    with open_db() as db:
        rows = db.execute("SELECT id,due,task,channel_id,repeat_kind FROM reminders WHERE sent=0").fetchall()
        for number, stamp, task, channel, repeat in rows:
            due = datetime.fromisoformat(stamp)
            if due > now:
                continue
            if due.date() < now.date() and not workday(due.date()):
                if holidays(due.date()) is None:
                    continue
                following = next_due(due, repeat, now.replace(hour=0,minute=0,second=0,microsecond=0))
                db.execute("UPDATE reminders SET sent=?,due=? WHERE id=?",
                           (-2 if following is None else 0, following.isoformat() if following else stamp, number))
                continue
            try:
                following = next_due(due, repeat, now)
            except ValueError:
                # 다음 달 달력 장애가 오늘 발송을 막지 않도록 다음 후보만 저장한다.
                following = due + timedelta(days=7 if repeat=="weekly" else 1)
                while following <= now:
                    following += timedelta(days=7 if repeat=="weekly" else 1)
            try:
                post(channel, f"⏰ 알림: {task}", f"r{number}-{int(due.timestamp())}")
            except Exception as error:
                print("Reminder retry:", number, type(error).__name__, flush=True)
                continue
            db.execute("UPDATE reminders SET sent=?,due=? WHERE id=? AND sent=0",
                       (int(following is None), following.isoformat() if following else stamp, number))
            db.commit()
        if (now.hour, now.minute) < (17, 20):
            return
        today = now.date().isoformat()
        settings = dict(db.execute("SELECT name,value FROM automation"))
        if settings.get("digest") == "off" or settings.get("last_digest") == today:
            return
        pending = db.execute("""SELECT id,date,task FROM todos
            WHERE date<=? AND id NOT IN (SELECT todo_id FROM completed_todos)
            ORDER BY date,id""", (today,)).fetchall()
        if pending:
            lines = [f"{i}번 · {day} · {task}" for i, day, task in pending]
            post(private_channel, (f"🌙 오늘까지 미완료 {len(lines)}건\n" + "\n".join(lines))[:1900], "digest-"+today)
        db.execute("INSERT OR REPLACE INTO automation VALUES ('last_digest',?)", (today,))
