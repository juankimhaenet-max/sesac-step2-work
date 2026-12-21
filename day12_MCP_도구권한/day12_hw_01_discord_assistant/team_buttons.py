"""Discord Gateway를 통해 팀 보드 버튼과 개인별 선택창을 처리한다."""
import asyncio
from contextlib import closing
from datetime import datetime, date
from pathlib import Path
import sys
import time

import bot_team as team

sys.path.insert(0, str(Path(__file__).with_name(".bot-libs")))
import discord

SIZE = 8


def page_data(mode, page):
    with closing(team.connect()) as db:
        where = " WHERE done IS NULL" if mode == "finish" else ""
        count = db.execute("SELECT COUNT(*) FROM tasks" + where).fetchone()[0]
        pages = max(1, (count + SIZE - 1) // SIZE)
        page = max(0, min(page, pages - 1))
        rows = db.execute("SELECT id,who,due,title,done FROM tasks" + where +
                          " ORDER BY done IS NOT NULL,due,id LIMIT ? OFFSET ?",
                          (SIZE, page * SIZE)).fetchall()
    return rows, page, pages, count


def task_page(mode, page):
    rows, page, pages, count = page_data(mode, page)
    finish = mode == "finish"
    if not rows:
        return dict(content="완료할 업무가 없어요." if finish else "등록된 업무가 없어요. 업무 추가를 눌러 주세요.",
                    view=None, embed=None)
    card = discord.Embed(title="완료할 업무 선택" if finish else "전체 업무", color=0xAB93FC)
    for number, who, due, title, done in rows:
        state = f"✅ 완료 {done}" if done else f"🟣 마감 {due}"
        card.add_field(name=f"#{number}  ·  {discord.utils.escape_markdown(title)[:190]}",
                       value=f"{who}  ·  {state}", inline=False)
    card.set_footer(text=f"총 {count}건   /   {page+1} of {pages}")
    view = discord.ui.View(timeout=180)
    if finish:
        view.add_item(discord.ui.Select(custom_id="team:done", placeholder="완료한 업무를 선택하세요",
                      options=[discord.SelectOption(label=f"#{n} {title}"[:95], value=str(n),
                               description=f"{who} · {due}") for n,who,due,title,_ in rows]))
    if pages > 1:
        for label, target in (("이전",page-1),("다음",page+1)):
            view.add_item(discord.ui.Button(label=label, custom_id=f"team:{mode}:{target}",
                          disabled=not 0 <= target < pages, row=1))
    return dict(embed=card,view=view if view.children else None)


def save(text):
    with closing(team.connect()) as db, db:
        return team.command(db, text, False, datetime.now(team.KST).date().isoformat())


def serve(api, token):
    client = discord.Client(intents=discord.Intents.none(), allowed_mentions=discord.AllowedMentions.none())
    lock = asyncio.Lock()

    def patch():
        with closing(team.connect()) as db:
            payload = team.dashboard(db)
        api("PATCH", f"/channels/{team.WORK}/messages/{team.BOARD}", token, json=payload)

    async def refresh():
        async with lock:
            await asyncio.to_thread(patch)

    async def update(i, command, editing=False):
        await i.response.defer(ephemeral=True, thinking=not editing)
        result = await asyncio.to_thread(save, command)
        await i.edit_original_response(content=result, embed=None, view=None)
        await refresh()

    class AddTask(discord.ui.Modal, title="새 업무 추가"):
        task = discord.ui.TextInput(label="업무 내용", placeholder="예시 · 발표 자료 초안", max_length=140)
        who = discord.ui.TextInput(label="담당자", placeholder="이름 또는 닉네임", max_length=40)
        due = discord.ui.TextInput(label="마감일 · YYYY-MM-DD", min_length=10, max_length=10)

        def __init__(self, user):
            super().__init__(timeout=600)
            self.who.default = "".join(user.display_name.split())[:40]
            self.due.default = datetime.now(team.KST).date().isoformat()

        async def on_submit(self, i):
            if str(i.channel_id) != team.WORK:
                return
            who, title, due = self.who.value.strip(), self.task.value.strip(), self.due.value.strip()
            try:
                if not title or len(who.split()) != 1 or date.fromisoformat(due).isoformat() != due:
                    raise ValueError
            except ValueError:
                await i.response.send_message("업무명, 공백 없는 담당자, 마감일(YYYY-MM-DD)을 확인해 주세요.", ephemeral=True)
                return
            await update(i, f"!업무추가 {who} {due} {title}")

    @client.event
    async def on_ready():
        await refresh()
        print("Task buttons ready", flush=True)

    @client.event
    async def on_interaction(i):
        if i.type != discord.InteractionType.component or str(i.channel_id) != team.WORK:
            return
        key = i.data.get("custom_id","")
        if not key.startswith("team:") or i.message.author.id != client.user.id:
            return
        try:
            if key == "team:add" and str(i.message.id) == team.BOARD:
                await i.response.send_modal(AddTask(i.user))
            elif key == "team:done":
                await update(i, "!업무완료 " + i.data["values"][0], editing=True)
            else:
                _, mode, page = key.split(":")
                if mode not in ("all","finish"):
                    return
                payload = task_page(mode, int(page))
                if str(i.message.id) == team.BOARD:
                    await i.response.send_message(ephemeral=True, **payload)
                else:
                    await i.response.edit_message(**payload)
        except Exception as error:
            print("Task interaction:", type(error).__name__,flush=True)
            if not i.response.is_done():
                await i.response.send_message("처리하지 못했어요. 전체 보기에서 상태를 확인하세요.",ephemeral=True)

    client.run(token, log_handler=None)


def run(api,token):
    while True:
        try:
            serve(api,token)
        except Exception as error:
            print("Button connection:",type(error).__name__,flush=True)
        time.sleep(30)
