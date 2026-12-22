"""새싹봇 외부 서비스 구독 및 새 항목 조회."""
import re
import sqlite3
import json
import time
from contextlib import closing, nullcontext
from datetime import datetime
from email.utils import parsedate_to_datetime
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


def article_thumbnail(title, publisher, info=None):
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
        if info is not None:
            host = (urlsplit(publisher).hostname or "").removeprefix("www.")
            for a in page.select("a[href]"):
                href = a["href"]
                if not href.startswith(("https://","http://")) or not host:
                    continue
                domain = urlsplit(href).hostname or ""
                if domain != host and not domain.endswith("."+host):
                    continue
                candidate = normalize(a.get_text().replace("새 창 열림",""))
                if candidate == key or (len(candidate)>=24 and key.startswith(candidate)):
                    snippets = [b.get_text(" ",strip=True).replace("새 창 열림","")
                                for b in page.find_all("a",href=href) if b != a]
                    excerpt = max(snippets,key=len,default="")
                    if len(excerpt)>45:
                        info["excerpt"] = excerpt[:350]
                        break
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


def feed_card(kind, source, entry, info=None):
    item, title, url, *extra = entry
    if kind == "news":
        headline, sep, publisher = title.rpartition(" - ")
        title = headline if sep else title
        label = publisher if sep else source
        if len(extra)>1:
            thumb = "https://github.com/"+label.split("/")[0]+".png?size=96"
            info["excerpt"]=extra[1]
        else:
            thumb = article_thumbnail(title, extra[0] if extra else "", info)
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


def releases(now,allowed):
    """최근 7일간 공식 저장소에 올라온 안정 버전만 후보로 수집."""
    result=[]
    for repo in ("langchain-ai/langgraph","openai/openai-python","huggingface/transformers"):
        if not allowed():
            break
        try:
            r=requests.get(f"https://api.github.com/repos/{repo}/releases/latest",timeout=5)
            r.raise_for_status()
            data=r.json()
            stamp=datetime.fromisoformat(data["published_at"])
            if 0 <= (now-stamp).total_seconds() < 7*86400:
                url=data["html_url"]
                result.append((stamp,(url,f"{repo.split('/')[-1]} {data['tag_name']} 출시 - {repo}",url,
                                      "https://github.com", (data.get("body") or "")[:400])))
        except (requests.RequestException, ValueError, KeyError, TypeError):
            continue
    if allowed():
        try:
            r=requests.get("https://openai.com/news/rss.xml",timeout=6)
            r.raise_for_status()
            for item in ET.fromstring(r.content).findall("./channel/item")[:25]:
                if item.findtext("category") not in ("Release","Product"):
                    continue
                stamp=parsedate_to_datetime(item.findtext("pubDate"))
                url=item.findtext("link") or ""
                if url.startswith("https://openai.com/") and 0 <= (now-stamp).total_seconds() < 7*86400:
                    result.append((stamp,(url,item.findtext("title")+" - OpenAI",url,
                                          "https://openai.com",(item.findtext("description") or "")[:400])))
        except (requests.RequestException,ET.ParseError,TypeError,ValueError):
            pass
    return [entry for _,entry in sorted(result,reverse=True)]


def topic(title):
    for regex,tag,docs in (
        ("무료 강의|무료 교육|무료강좌|무료 강좌","무료 학습","https://www.kaggle.com/learn"),
        ("langgraph|랭그래프","에이전트","https://docs.langchain.com/oss/python/langgraph/overview"),
        ("openai|gpt|오픈ai","OpenAI","https://developers.openai.com/api/docs/"),
        ("transformers|허깅페이스","모델","https://huggingface.co/docs/transformers"),
        ("데이터|학습용","데이터","https://huggingface.co/docs/datasets"),
        ("보안|위험|안전","보안","https://genai.owasp.org/"),
        ("교육|교과|학교","교육","https://www.kaggle.com/learn"),
        ("코딩|개발|코드","개발","https://docs.github.com/"),
    ):
        if re.search(regex,title,re.I):
            return tag,docs
    return "AI 응용","https://huggingface.co/learn"


def decorate(cards):
    for card in cards:
        tag,docs=topic(card["title"]+" "+card.get("footer",{}).get("text","").split("  ·")[0])
        card["description"]=(card.get("description","")+f"\n`#{tag}`  ·  [관련 자료]({docs})").strip()
    return cards


def similar(key, titles):
    from difflib import SequenceMatcher
    return any(key==old or (min(len(key),len(old))>=12 and
               SequenceMatcher(None,key,old).ratio()>=0.78) for old in titles)


def news_cards(picks, allowed=lambda: True, db=None):
    from news_brief import enrich
    cards, rows = [], []
    for source, entry in picks:
        if not allowed():
            return []
        row = {"title":entry[1][:200],"excerpt":""}
        cards.extend(feed_card("news", source, entry, row)["embeds"])
        rows.append(row)
    if cards and allowed():
        with (nullcontext(db) if db is not None else closing(connect())) as cache, cache:
            cache.execute("CREATE TABLE IF NOT EXISTS briefs(url TEXT PRIMARY KEY, title TEXT, result TEXT, created REAL)")
            cache.execute("DELETE FROM briefs WHERE created<?", (time.time()-7*86400,))
            missing = []
            for idx,card in enumerate(cards):
                found = cache.execute("SELECT result FROM briefs WHERE url=? AND title=?",
                                      (card["url"],rows[idx]["title"])).fetchone()
                if found:
                    card.update(json.loads(found[0]))
                else:
                    missing.append(idx)
        if missing and allowed() and enrich([cards[i] for i in missing],[rows[i] for i in missing]):
            with (nullcontext(db) if db is not None else closing(connect())) as cache, cache:
                for idx in missing:
                    card = cards[idx]
                    value = {k:card[k] for k in ("description","footer")}
                    cache.execute("INSERT OR REPLACE INTO briefs VALUES (?,?,?,?)",
                                  (card["url"],rows[idx]["title"],json.dumps(value),time.time()))
    return decorate(cards)


def daily_news(db, post, now, allowed):
    day = now.date().isoformat()
    if not active(now) or (now.hour, now.minute) < (10, 30):
        return
    if db.execute("SELECT 1 FROM news_days WHERE day=?", (day,)).fetchone():
        return
    picks = []
    db.execute("CREATE TABLE IF NOT EXISTS topics(day TEXT, title TEXT, url TEXT)")
    previous=db.execute("SELECT title,url FROM topics WHERE day>=date(?,'-7 days')",(day,)).fetchall()
    titles, links = {r[0] for r in previous}, {r[1] for r in previous}
    for item in releases(now,allowed):
        if item[2] not in links and not db.execute("SELECT 1 FROM seen WHERE kind='news' AND item=?",(item[0],)).fetchone():
            picks.append(("공식 릴리스",item))
            links.add(item[2])
            break
    sources=[r[0] for r in db.execute("SELECT source FROM feeds WHERE kind='news'")]
    if "인공지능 AI" in sources:
        sources.insert(0,'AI ("무료 강의" OR "무료 교육") when:1d')
    for source in sources:
        if not allowed():
            return
        try:
            candidates = entries("news", source)
        except (requests.RequestException,ET.ParseError):
            continue
        for entry in candidates:
            item, title, url = entry[:3]
            key = re.sub(r"\W", "", title.rsplit(" - ", 1)[0]).lower()
            if not key or similar(key,titles) or url in links:
                continue
            if db.execute("SELECT 1 FROM seen WHERE kind='news' AND item=?", (item,)).fetchone():
                continue
            titles.add(key)
            links.add(url)
            picks.append((source, entry))
            if 'when:1d' in source or len(picks) == 3:
                break
        if len(picks) == 3:
            break
    if len(picks) != 3:
        return
    cards = news_cards(picks, allowed, db)
    if not allowed() or len(cards)!=3:
        return
    post({"content": f"### 📰 오늘의 AI 뉴스 3선  ·  {now:%m.%d}\n[더 읽기](<https://baeksang.dev/daily>)",
          "embeds": cards, "allowed_mentions": {"parse": []},
          "nonce": "news-" + day, "enforce_nonce": True})
    with db:
        db.execute("DELETE FROM topics WHERE day<date(?,'-7 days')",(day,))
        db.executemany("INSERT INTO topics VALUES (?,?,?)",[(day,re.sub(r"\W","",e[1].rsplit(" - ",1)[0]).lower(),e[2]) for _,e in picks])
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
