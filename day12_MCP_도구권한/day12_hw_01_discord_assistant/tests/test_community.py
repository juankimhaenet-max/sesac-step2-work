"""공용 학습 기능과 비공개 채널 경계 회귀 검사. Discord 전송 없음."""
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch, AsyncMock, Mock
from datetime import datetime
from contextlib import closing

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import team_buttons
import bot_community as h
import bot_feeds as f
import bot_team


class CommunityTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for module in (h,f):
            p=patch.object(module,"DB",Path(tmp.name)/(module.__name__+".db"))
            p.start()
            self.addCleanup(p.stop)
        self.send=AsyncMock(return_value=NS(id=22))
        self.client=NS(user=NS(id=123),get_partial_messageable=lambda _:NS(send=self.send),is_ready=lambda:True)
        self.hub=h.Community(self.client)
        self.msg=NS(channel=NS(id=h.STUDY),guild=NS(id=int(h.GUILD)),author=NS(bot=False,id=1),
                    id=10,content="Python 강의 https://youtube.com/",embeds=[],jump_url="https://discord.com/channels/1/2/3")

    async def test_library(self):
        await self.hub.save(self.msg,1)
        self.assertIn("이미",await self.hub.save(self.msg,2))
        self.send.assert_awaited_once()
        self.assertIn("강의",h.library("Python")["embed"].description)
        self.assertIn("아직",h.library("Backend")["embed"].description)

    async def test_boundaries(self):
        for cid in (bot_team.WORK,"1584475971673784350"):
            self.msg.channel.id=int(cid)
            await self.hub.save(self.msg,1)
            i=NS(data={"name":"코드 설명"},channel_id=int(cid),response=NS(send_message=AsyncMock()))
            await self.hub.interaction(i)
            i.response.send_message.assert_awaited_once()
        self.send.assert_not_called()
        self.assertFalse(h.safe("API_KEY=should_not_send"))

    async def test_mention(self):
        from contextlib import nullcontext
        self.msg.channel.typing=lambda:nullcontext()
        self.msg.reply=AsyncMock()
        await self.hub.message(self.msg)
        self.msg.reply.assert_not_called()
        self.msg.content="<@123> RAG가 뭐야?"
        with patch.object(h,"answer") as ai:
            await self.hub.message(self.msg)
            ai.assert_not_called()
            self.assertIn("검색",self.msg.reply.await_args.kwargs["embed"].description)
        with patch.object(h,"answer",return_value="예시") as ai:
            await self.hub.tutor(3,"질문 1","학습 질문")
            await self.hub.tutor(3,"질문 2","학습 질문")
            ai.assert_called_once()

    def test_release_budget(self):
        now=datetime(2026,12,22,11,tzinfo=f.KST)
        release=("r","LangGraph 업데이트 - langchain-ai/langgraph","https://github.com/x/y","https://github.com","release")
        items=[(str(i),t+" - 출처","https://example.com/"+str(i),"") for i,t in enumerate(
            ["인공지능 모델 학습 데이터 전면 공개","인공지능 모델 학습 데이터 전면 공개!","코딩 교육","기타"])]
        out=[]
        with closing(f.connect()) as db,db,patch.object(f,"active",return_value=True),patch.object(f,"releases",return_value=[release]),patch.object(f,"entries",return_value=items),patch.object(f,"article_thumbnail",return_value="https://example.com/img"),patch("news_brief.enrich",return_value=False):
            db.execute("INSERT INTO feeds VALUES ('news','AI')")
            f.daily_news(db,out.append,now,lambda:True)
            f.daily_news(db,out.append,now,lambda:True)
        self.assertEqual(len(out),1)
        cards=out[0]["embeds"]
        self.assertEqual(len(cards),3)
        self.assertIn("#에이전트",cards[0]["description"])
        self.assertEqual(cards[2]["title"],"코딩 교육")


if __name__=="__main__":
    unittest.main()
