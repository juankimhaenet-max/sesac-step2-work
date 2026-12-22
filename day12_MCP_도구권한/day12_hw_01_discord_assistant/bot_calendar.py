"""한국 공휴일 월별 캐시. 조회 실패 시 최근 성공한 자료를 제한적으로 사용한다."""
from datetime import date
from pathlib import Path
from contextlib import closing
import sqlite3
import threading
import time

DB = Path(__file__).with_name("checkpoint.calendar.db")
_lock = threading.Lock()
_cache = {}


def fetch(year, month):
    from assistant_server import find_public_holidays
    result = find_public_holidays(year, month)
    if result == f"{year}년 {month}월에는 공휴일이 없습니다.":
        return set()
    dates = {date.fromisoformat(line.split()[0]) for line in result.splitlines()}
    if not dates or any((d.year, d.month) != (year, month) for d in dates):
        raise ValueError("공휴일 조회 결과 오류")
    return {d.isoformat() for d in dates}


def holidays(day):
    key = day.strftime("%Y-%m")
    with _lock:
        now = time.time()
        if key in _cache and now < _cache[key][0]:
            return _cache[key][1]
        with closing(sqlite3.connect(DB, timeout=10)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS months(month TEXT PRIMARY KEY,updated REAL,days TEXT)")
            row = db.execute("SELECT updated,days FROM months WHERE month=?", (key,)).fetchone()
            if row and now-row[0] < 86400:
                days = set(row[1].split())
                expiry = row[0]+86400
            else:
                try:
                    days = fetch(day.year, day.month)
                    db.execute("INSERT OR REPLACE INTO months VALUES (?,?,?)",(key,now," ".join(sorted(days))))
                    expiry = now+86400
                except Exception as error:
                    days = set(row[1].split()) if row and now-row[0]<7*86400 else None
                    expiry = now+300
                    print("Holiday retry:",type(error).__name__, "cached" if days is not None else "paused",flush=True)
            _cache[key] = expiry, days
            return days


def workday(day):
    if day.weekday() >= 5:
        return False
    days = holidays(day)
    return days is not None and day.isoformat() not in days
