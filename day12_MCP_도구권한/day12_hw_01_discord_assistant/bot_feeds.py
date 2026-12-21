"""새싹봇 외부 서비스 구독 및 새 항목 조회."""
import re
import sqlite3
from datetime import datetime
from bot_tasks import KST, active
from urllib.parse import urlsplit, quote
from bs4 import BeautifulSoup
import xml.etree.ElementTree as ET
from pathlib import Path

import requests

DB = Path(__file__).resolve().parent / "checkpoint.feeds.db"
NEWS_CHANNEL = "1584484238990774352"


def entries(kind, source, youtube_key=""):
    if kind == "github":
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", source):
            raise ValueError("GitHub 저장소는 소유자/저장소 형식으로 알려 주세요.")
        r = requests.get(f"https://api.github.com/repos/{source}/commits",
                         params={"per_page": 5}, timeout=15)
        r.raise_for_status()
        return [(x["sha"], x["commit"]["message"].splitlines()[0], x["html_url"]) for x in r.json()]
    if kind == "youtube":
        if not re.fullmatch(r"UC[A-Za-z0-9_-]{22}", source):
            raise ValueError("유튜브 채널 ID(UC로 시작)를 알려 주세요.")
        r = requests.get("https://www.youtube.com/feeds/videos.xml",
                         params={"channel_id": source}, timeout=15)
        r.raise_for_status()
        ns = {"a": "http://www.w3.org/2005/Atom"}
        root = ET.fromstring(r.content)
        return [(e.findtext("a:id", namespaces=ns), e.findtext("a:title", namespaces=ns),
                 e.find("a:link", ns).attrib["href"]) for e in root.findall("a:entry", ns)[:5]]
    if kind != "news":
        raise ValueError("news, github, youtube 중에서 구독 종류를 골라 주세요.")
    r = requests.get("https://news.google.com/rss/search",
                     params={"q": source, "hl": "ko", "gl": "KR", "ceid": "KR:ko"}, timeout=15)
    r.raise_for_status()
    root = ET.fromstring(r.content)
    return [(e.findtext("guid") or e.findtext("link"), e.findtext("title"), e.findtext("link"),
             e.find("source").get("url", "") if e.find("source") is not None else "")
            for e in root.findall("./channel/item")[:30]]


def article_thumbnail(title, publisher):
    # 검색 결과의 기사 제목을 대조해 다른 기사의 사진을 붙이지 않는다.
    def normalize(value):
        return re.sub(r"[^가-힣a-z0-9]", "", re.sub(r"<[^>]*>", "", value).lower())

    key = normalize(title)
    try:
        response = requests.get("https://search.naver.com/search.naver",
                                params={"where": "news", "query": title[:100]},
                                headers={"User-Agent": "Mozilla/5.0"}, timeout=4)
        response.raise_for_status()
        page = BeautifulSoup(response.content, "html.parser")
        for img in page.select("img[alt][src]"):
            candidate = normalize(img["alt"].removesuffix("의 이미지"))
            src = img["src"]
            if (src.startswith(("https://search.pstatic.net/", "https://imgnews.pstatic.net/"))
                    and len(key) >= 8 and (candidate == key
                        or (len(candidate) >= 24 and key.startswith(candidate)
                            and "..." in img["alt"]))):
                return src
    except requests.RequestException:
        pass
    domain = urlsplit(publisher).hostname or "news.google.com"
    return "https://www.google.com/s2/favicons?sz=128&domain=" + quote(domain)


def feed_card(kind, source, entry):
    item, title, url, *extra = entry
    if kind == "news":
        headline, sep, publisher = title.rpartition(" - ")
        title = headline if sep else title
        label = publisher if sep else source
        thumb = article_thumbnail(title, extra[0] if extra else "")
        color = 0x23976B
    elif kind == "youtube":
        label, color = "YouTube", 0xDC3636
        thumb = "https://i.ytimg.com/vi/" + item.split(":")[-1] + "/mqdefault.jpg"
    else:
        label, color = "GitHub · " + source, 0x5260A9
        thumb = "https://github.com/" + source.split("/")[0] + ".png?size=96"
    short = " ".join(title.split())
    card = {"title": short[:74] + ("…" if len(short) > 74 else ""),
            "url": url, "color": color, "footer": {"text": label[:52]},
            "thumbnail": {"url": thumb}}
    return {"embeds": [card], "allowed_mentions": {"parse": []}}


def connect():
    db = sqlite3.connect(DB, timeout=20)
    db.execute("CREATE TABLE IF NOT EXISTS feeds (kind TEXT, source TEXT, PRIMARY KEY(kind,source))")
    db.execute("CREATE TABLE IF NOT EXISTS seen (kind TEXT, source TEXT, item TEXT, PRIMARY KEY(kind,source,item))")
    db.execute("CREATE TABLE IF NOT EXISTS news_days (day TEXT PRIMARY KEY)")
    return db


def subscribe(kind, source):
    baseline = entries(kind, source)
    db = connect()
    try:
        with db:
            db.execute("INSERT OR IGNORE INTO feeds VALUES (?,?)", (kind, source))
            db.executemany("INSERT OR IGNORE INTO seen VALUES (?,?,?)",
                           [(kind, source, item[0]) for item in baseline])
    finally:
        db.close()
    return f"{kind}: {source} 구독을 등록했어요. 이후 새 항목은 📰뉴스 채널에 보냅니다."


def daily_news(db, post, now, allowed):
    day = now.date().isoformat()
    if not active(now) or (now.hour, now.minute) < (10, 30):
        return
    if db.execute("SELECT 1 FROM news_days WHERE day=?", (day,)).fetchone():
        return
    picks = []
    titles, links = set(), set()
    for (source,) in db.execute("SELECT source FROM feeds WHERE kind='news'"):
        if not allowed():
            return
        for entry in entries("news", source):
            item, title, url = entry[:3]
            key = re.sub(r"\W", "", title.rsplit(" - ", 1)[0]).lower()
            if not key or key in titles or url in links:
                continue
            if db.execute("SELECT 1 FROM seen WHERE kind='news' AND item=?", (item,)).fetchone():
                continue
            titles.add(key)
            links.add(url)
            picks.append((source, entry))
            if len(picks) == 3:
                break
        if len(picks) == 3:
            break
    if len(picks) != 3:
        return
    cards = []
    for source, entry in picks:
        if not allowed():
            return
        cards.extend(feed_card("news", source, entry)["embeds"])
    if not allowed():
        return
    post({"content": f"### 📰 오늘의 AI 뉴스 3선  ·  {now:%m.%d}\n[더 읽기](<https://baeksang.dev/daily>)",
          "embeds": cards, "allowed_mentions": {"parse": []},
          "nonce": "news-" + day, "enforce_nonce": True})
    with db:
        db.execute("INSERT INTO news_days VALUES (?)", (day,))
        db.executemany("INSERT OR IGNORE INTO seen VALUES ('news',?,?)",
                       [(source, entry[0]) for source, entry in picks])


def poll(post, allowed=active):
    db = connect()
    try:
        try:
            daily_news(db, post, datetime.now(KST), allowed)
        except (requests.RequestException, ET.ParseError) as error:
            print("News retry:", type(error).__name__, flush=True)
        for kind, source in db.execute("SELECT kind,source FROM feeds WHERE kind!='news'").fetchall():
            if not allowed():
                return
            try:
                for entry in reversed(entries(kind, source)):
                    item = entry[0]
                    if db.execute("SELECT 1 FROM seen WHERE kind=? AND source=? AND item=?",
                                  (kind, source, item)).fetchone():
                        continue
                    if not allowed():
                        return
                    payload = feed_card(kind, source, entry)
                    if not allowed():
                        return
                    post(payload)
                    with db:
                        db.execute("INSERT OR IGNORE INTO seen VALUES (?,?,?)", (kind, source, item))
            except (requests.RequestException, ET.ParseError) as error:
                print("Feed retry:", kind, type(error).__name__, flush=True)
    finally:
        db.close()
