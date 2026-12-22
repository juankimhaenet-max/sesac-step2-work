"""개인·팀 운영 DB와 Discord를 건드리지 않는 단기 프로젝트 회귀 검사."""
import sys
import tempfile
import unittest
from contextlib import closing
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bot_calendar as cal
import bot_feeds as feeds
import bot_tasks as tasks
import bot_team as team
import team_buttons as ui
import news_brief


def at(day, hour, minute=0):
    return datetime(2026,12,day,hour,minute,tzinfo=tasks.KST)


class ShortProject(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for module in (cal,team,feeds):
            target = patch.object(module,"DB",Path(tmp.name)/(module.__name__+".db"))
            target.start()
            self.addCleanup(target.stop)
        for target in (patch.object(cal,"_cache",{}),patch.object(cal,"fetch",return_value={"2026-12-25"})):
            target.start()
            self.addCleanup(target.stop)

    def test_permissions(self):
        import bot_access as a
        self.assertTrue(a.allowed("도움말",a.WORK,False))
        self.assertFalse(a.allowed("업무추가",a.WORK,False))
        self.assertTrue(a.allowed("업무추가",a.WORK,False,[a.TEAM_ROLE]))
        self.assertFalse(a.allowed("업무목록",a.NEWS,False,[a.TEAM_ROLE]))
        self.assertFalse(a.allowed("할일",a.PRIVATE,False,[a.TEAM_ROLE]))
        self.assertFalse(a.allowed("할일",a.WORK,True))
        self.assertTrue(a.allowed("할일",a.PRIVATE,True))
        self.assertFalse(a.allowed("unknown",a.WORK,True))

    def test_local_requests(self):
        for text, expected in [("할 일 목록 보여 줘","list"),("일정 보여 줘","schedule"),
                               ("오늘 할 일에 개발 추가해 줘","add"),("1번 일정 취소해 줘","cancel"),
                               ("최신 AI 뉴스 보여줘","news"),("20분 뒤에 발표 준비 알려 줘","remind")]:
            self.assertEqual(tasks.interpret(text,[],lambda *_:self.fail(text))["action"],expected)
        self.assertIsNone(tasks.quick_action("할 일 목록을 분석해 줘"))

    def test_tasks(self):
        ui.save("!업무추가 민지 2026-12-22 테스트")
        who = SimpleNamespace(name="user",display_name="민지",id=1,global_name=None)
        row = ui.page_data("mine",0,who)[0][0]
        key = "1:"+ui.version(row)
        ui.change("edit",key,("준호","2026-12-23","발표"))
        self.assertIn("변경",ui.change("delete",key))
        self.assertFalse(ui.page_data("mine",0,who)[0])
        for mode in ("finish","reopen","delete"):
            row = ui.page_data(mode,0)[0][0]
            ui.change(mode,"1:"+ui.version(row))
        self.assertEqual(ui.page_data("all",0)[3],0)

    def test_calendar(self):
        self.assertFalse(tasks.active(at(24,9,14)))
        self.assertTrue(tasks.active(at(24,9,15)))
        self.assertFalse(tasks.active(at(24,17,30)))
        self.assertFalse(tasks.active(at(25,10)))
        self.assertFalse(tasks.active(at(26,10)))
        self.assertEqual(tasks.next_due(at(24,10),"daily",at(24,10)),at(28,10))
        with closing(team.connect()) as db:
            sent=[]
            team.automate(db,at(25,10),lambda *args:sent.append(args),lambda:True)
            self.assertFalse(sent)

    def test_calendar_outage(self):
        with patch.object(cal,"fetch",side_effect=TimeoutError):
            self.assertFalse(tasks.active(at(22,10)))
        cal._cache.clear()
        self.assertTrue(tasks.active(at(22,10)))
        cal._cache.clear()
        with patch.object(cal,"fetch",side_effect=TimeoutError):
            self.assertTrue(tasks.active(at(22,10)))

    def test_news(self):
        data=[(str(i),f"기사{i} - 언론사",f"https://example.org/{i}","") for i in range(6)]
        result=[dict(summary="요약",why="의미",idea="실험",priority="중") for _ in range(3)]
        out=[]
        with patch.object(feeds,"releases",return_value=[]), patch.object(feeds,"entries",return_value=data), patch.object(feeds,"article_thumbnail",return_value="https://example.org/a.png"), patch.object(news_brief,"generate",return_value=result):
            with closing(feeds.connect()) as db, db:
                db.execute("INSERT INTO feeds VALUES ('news','AI')")
                for d,h,m in [(22,10,29),(22,10,30),(22,12,0),(25,11,0)]:
                    feeds.daily_news(db,out.append,at(d,h,m),lambda:True)
            self.assertEqual(len(out),1)
            self.assertEqual(len(out[0]["embeds"]),3)
            self.assertIn("실험",out[0]["embeds"][0]["description"])
            with patch.object(news_brief,"generate",side_effect=TimeoutError):
                cached=feeds.news_cards([("AI",e) for e in data[:3]])
                self.assertIn("description",cached[0])
                cards=feeds.news_cards([("AI",e) for e in data[3:]])
                self.assertEqual(len(cards),3)
                self.assertNotIn("**핵심**",cards[0]["description"])


if __name__ == "__main__":
    unittest.main()
