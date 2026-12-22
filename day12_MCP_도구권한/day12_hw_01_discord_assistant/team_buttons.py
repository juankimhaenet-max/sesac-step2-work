"""Discord Gateway를 통해 팀 보드 버튼과 개인별 선택창을 처리한다."""
import asyncio
import hashlib
from contextlib import closing
from datetime import datetime, date
from pathlib import Path
import sys
import time

import bot_team as team
import bot_access as access

sys.path.insert(0, str(Path(__file__).with_name(".bot-libs")))
import discord
import bot_community

SIZE = 8


LABELS = {"finish":"완료", "reopen":"재개", "edit":"수정", "delete":"삭제",
          "all":"전체 업무", "mine":"내 업무"}


def version(row):
    return hashlib.sha256(repr(tuple(row)).encode()).hexdigest()[:16]


def page_data(mode, page, user=None):
    where = {"finish":" WHERE done IS NULL", "reopen":" WHERE done IS NOT NULL"}.get(mode, "")
    args = ()
    if mode == "mine":
        where = " WHERE who IN (?,?,?,?,?)"
        args = ("".join(user.display_name.split()), user.name, f"<@{user.id}>",
                f"<@!{user.id}>", "".join((user.global_name or user.name).split()))
    with closing(team.connect()) as db:
        count = db.execute("SELECT COUNT(*) FROM tasks" + where,args).fetchone()[0]
        pages = max(1, (count + SIZE - 1) // SIZE)
        page = max(0, min(page, pages - 1))
        rows = db.execute("SELECT id,who,due,title,done FROM tasks" + where +
                          " ORDER BY done IS NOT NULL,due,id LIMIT ? OFFSET ?",
                          (*args,SIZE, page * SIZE)).fetchall()
    return rows, page, pages, count


def task_page(mode, page, user=None):
    rows, page, pages, count = page_data(mode, page, user)
    pick = mode not in ("mine","all")
    if not rows:
        return dict(content=f"{LABELS[mode]} 대상이 없어요.",view=None,embed=None)
    card = discord.Embed(title=LABELS[mode]+("할 업무 선택" if pick else ""), color=0xAB93FC)
    today = datetime.now(team.KST).date().isoformat()
    for number, who, due, title, done in rows:
        state = f"✅ 완료 {done}" if done else ("🔴 지연 " if due < today else "🟡 오늘 " if due == today else "마감 ") + due
        card.add_field(name=f"#{number}  ·  {discord.utils.escape_markdown(title)[:190]}",
                       value=f"{who}  ·  {state}", inline=False)
    card.set_footer(text=f"총 {count}건   /   {page+1} of {pages}")
    view = discord.ui.View(timeout=180)
    if pick:
        view.add_item(discord.ui.Select(custom_id=f"team:pick:{mode}", placeholder=LABELS[mode]+"할 업무를 선택하세요",
                      options=[discord.SelectOption(label=f"#{r[0]} {r[3]}"[:95], value=f"{r[0]}:{version(r)}",
                               description=f"{r[1]} · {r[2]}") for r in rows]))
    if pages > 1:
        for label, target in (("이전",page-1),("다음",page+1)):
            view.add_item(discord.ui.Button(label=label, custom_id=f"team:{mode}:{target}",
                          disabled=not 0 <= target < pages, row=1))
    return dict(embed=card,view=view if view.children else None)


def change(mode, key, values=None):
    number, stamp = key.split(":")
    with closing(team.connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT id,who,due,title,done FROM tasks WHERE id=?", (number,)).fetchone()
        if not row or version(row) != stamp:
            return "업무가 변경됐어요. 목록을 다시 열어 주세요."
        if mode == "read":
            return row
        if mode == "delete":
            db.execute("DELETE FROM tasks WHERE id=?", (number,))
        elif mode == "edit":
            db.execute("UPDATE tasks SET who=?,due=?,title=? WHERE id=?", (*values,number))
        else:
            action = {"finish":"완료", "reopen":"재개"}[mode]
            return team.command(db, f"!업무{action} {number}",False,datetime.now(team.KST).date().isoformat())
        return f"{number}번 업무를 {LABELS[mode]}했어요."


def save(text):
    with closing(team.connect()) as db, db:
        return team.command(db, text, False, datetime.now(team.KST).date().isoformat())


def serve(api, token, owner):
    intents = discord.Intents.none()
    intents.guilds = intents.guild_messages = intents.guild_reactions = intents.message_content = True
    client = discord.Client(intents=intents, allowed_mentions=discord.AllowedMentions.none())
    hub = bot_community.Community(client)
    client.on_message = hub.message
    client.on_raw_reaction_add = hub.reaction
    lock = asyncio.Lock()

    def patch():
        with closing(team.connect()) as db:
            payload = team.dashboard(db)
        api("PATCH", f"/channels/{team.WORK}/messages/{team.BOARD}", token, json=payload)

    async def refresh():
        async with lock:
            await asyncio.to_thread(patch)

    async def update(i, function, *args, editing=False):
        await i.response.defer(ephemeral=True, thinking=not editing)
        result = await asyncio.to_thread(function, *args)
        await i.edit_original_response(content=result, embed=None, view=None)
        await refresh()

    class AddTask(discord.ui.Modal, title="새 업무 추가"):
        task = discord.ui.TextInput(label="업무 내용", placeholder="예시 · 발표 자료 초안", max_length=140)
        who = discord.ui.TextInput(label="담당자", placeholder="이름 또는 닉네임", max_length=40)
        due = discord.ui.TextInput(label="마감일 · YYYY-MM-DD", min_length=10, max_length=10)

        def __init__(self, user, key=None, row=None):
            super().__init__(timeout=600)
            self.key = key
            if row:
                self.title = "업무 수정"
                self.who.default, self.due.default, self.task.default = row[1:4]
                return
            self.who.default = "".join(user.display_name.split())[:40]
            self.due.default = datetime.now(team.KST).date().isoformat()

        async def on_submit(self, i):
            if str(i.guild_id)!=access.GUILD or str(i.channel_id)!=team.WORK or not await member(i):
                await i.response.send_message("현재 팀 권한을 확인해 주세요.",ephemeral=True)
                return
            who, title, due = self.who.value.strip(), self.task.value.strip(), self.due.value.strip()
            try:
                if not title or len(who.split()) != 1 or date.fromisoformat(due).isoformat() != due:
                    raise ValueError
            except ValueError:
                await i.response.send_message("업무명, 공백 없는 담당자, 마감일(YYYY-MM-DD)을 확인해 주세요.", ephemeral=True)
                return
            if self.key:
                await update(i, change, "edit", self.key, (who,due,title))
                return
            await update(i, save, f"!업무추가 {who} {due} {title}")

    async def member(i):
        try:
            return await asyncio.to_thread(access.team_access,api,token,i.user.id,owner)
        except Exception:
            return False

    async def slash(i):
        name = i.data["name"]
        own = str(i.user.id)==owner
        if name in access.TEAM:
            if str(i.channel_id)!=team.WORK or not await member(i):
                await i.response.send_message("팀원 전용입니다. 📋tasks에서 사용하세요.",ephemeral=True)
                return
            if name=="업무추가":
                await i.response.send_modal(AddTask(i.user))
                return
            mode={"업무목록":"all","내업무":"mine","업무완료":"finish"}[name]
            payload = task_page(mode,0,i.user)
            await i.response.send_message(ephemeral=True,**{k:v for k,v in payload.items() if v is not None})
            return
        if not access.allowed(name,i.channel_id,own):
            await i.response.send_message("서버 소유자만 비공개 ✺codex에서 사용할 수 있어요.",ephemeral=True)
            return
        if name == "도움말":
            text = (f"**새싹봇**　·　<#{access.GUIDE}>\n"
                    "공용　`/자료실` · `/상태` · `/자주묻는질문`\n일반　`/도움말`　`/뉴스`　`/시간표`\n"
                    "팀원 · tasks　`/업무추가`　`/내업무`　`/업무목록`　`/업무완료`")
            if own:
                text += "\n소유자 · ✺codex　" + "　".join(f"`/{k}`" for k in access.PERSONAL)
        elif name == "시간표":
            text = "공휴일 제외 평일 09:15–17:30 KST · 10:00 아침 안내 · 10:30 AI 뉴스 · 17:20 마감 요약"
        elif name == "뉴스":
            text = f"평일 10:30 AI 뉴스 3선 → <#{access.NEWS}>"
        else:
            await i.response.defer(ephemeral=True, thinking=True)
            options = {o["name"]:o["value"] for o in i.data.get("options",[])}
            try:
                text = await asyncio.to_thread(personal, name, options, str(i.id))
            except (KeyError, ValueError) as e:
                text = str(e) if "시간" in str(e) or "주세요" in str(e) else "날짜와 시각을 확인하세요. 예시 2027-01-04 10:30"
            await i.edit_original_response(content=text[:1900])
            return
        await i.response.send_message(text,ephemeral=True)

    def personal(name, options, source):
        from bot_tasks import execute, open_db
        if name=="자동화":
            with open_db() as db:
                digest = dict(db.execute("SELECT name,value FROM automation")).get("digest","on")
            return f"평일 09:15–17:30 · 공휴일 제외 · 저녁 요약 {digest} · 뉴스 10:30"
        if name=="할일추가":
            action = dict(action="add",task=options["내용"],
                          date=options.get("날짜",datetime.now(team.KST).date().isoformat()))
        elif name=="알림예약":
            due = datetime.strptime(options["시각"],"%Y-%m-%d %H:%M").replace(tzinfo=team.KST)
            action = dict(action="remind",task=options["내용"],due=due.isoformat())
        else:
            action = dict(action={"할일":"list","일정":"schedule"}[name])
        return execute(action,access.PRIVATE,source)

    @client.event
    async def on_ready():
        await refresh()
        print("Task buttons ready", flush=True)

    @client.event
    async def on_interaction(i):
        if str(i.guild_id)!=access.GUILD:
            return
        if await hub.interaction(i):
            return
        if i.type == discord.InteractionType.application_command:
            try:
                await slash(i)
            except Exception as error:
                print("Slash error:",type(error).__name__,flush=True)
                if not i.response.is_done():
                    await i.response.send_message("명령을 처리하지 못했어요.",ephemeral=True)
                elif i.response.type == discord.InteractionResponseType.deferred_channel_message:
                    await i.edit_original_response(content="명령을 처리하지 못했어요.")
            return
        if i.type != discord.InteractionType.component or str(i.channel_id) != team.WORK:
            return
        key = i.data.get("custom_id","")
        if not key.startswith("team:") or i.message.author.id != client.user.id:
            return
        try:
            if not await member(i):
                await i.response.send_message("AI Innovator 팀원만 사용할 수 있어요.",ephemeral=True)
                return
            if key == "team:add" and str(i.message.id) == team.BOARD:
                await i.response.send_modal(AddTask(i.user))
            elif key.startswith("team:pick:"):
                mode = key.split(":")[2]
                value = i.data["values"][0]
                if mode in ("finish","reopen"):
                    await update(i,change,mode,value,editing=True)
                    return
                row = change("read",value)
                if isinstance(row,str):
                    await i.response.send_message(row,ephemeral=True)
                elif mode == "edit":
                    await i.response.send_modal(AddTask(i.user,value,row))
                elif mode == "delete" and str(i.user.id) == owner:
                    view = discord.ui.View(timeout=90)
                    view.add_item(discord.ui.Button(label="삭제 확정",style=discord.ButtonStyle.danger,
                                                    custom_id="team:confirm:"+value))
                    view.add_item(discord.ui.Button(label="취소",custom_id="team:cancel"))
                    await i.response.edit_message(content=f"#{row[0]} {row[3]} 업무를 삭제할까요?",embed=None,view=view)
            elif key == "team:cancel":
                await i.response.edit_message(content="삭제를 취소했어요.",view=None)
            elif key.startswith("team:confirm:") and str(i.user.id)==owner:
                await update(i,change,"delete",key.split(":",2)[2],editing=True)
            else:
                _, mode, page = key.split(":")
                if mode not in LABELS:
                    return
                if mode == "delete" and str(i.user.id)!=owner:
                    await i.response.send_message("삭제는 서버 소유자만 가능해요.",ephemeral=True)
                    return
                payload = task_page(mode, int(page), i.user)
                if str(i.message.id) == team.BOARD:
                    await i.response.send_message(ephemeral=True, **{k:v for k,v in payload.items() if v is not None})
                else:
                    await i.response.edit_message(**payload)
        except Exception as error:
            print("Task interaction:", type(error).__name__,flush=True)
            if not i.response.is_done():
                await i.response.send_message("처리하지 못했어요. 전체 보기에서 상태를 확인하세요.",ephemeral=True)

    client.run(token, log_handler=None)


def run(api,token,owner):
    while True:
        try:
            serve(api,token,owner)
        except Exception as error:
            print("Button connection:",type(error).__name__,flush=True)
        time.sleep(30)
