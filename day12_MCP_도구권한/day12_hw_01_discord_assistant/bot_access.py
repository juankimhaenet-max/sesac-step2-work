"""서버 전용 권한 정책과 슬래시 명령 정의."""
GUILD = "1584442902413709365"
TEAM_ROLE = "1584756863730450572"
WORK = "1584492129252544553"
PRIVATE = "1584475971673784350"
NEWS = "1584484238990774352"
GUIDE = "1584487531087396895"
PUBLIC = {"도움말":"사용 가능한 새싹봇 기능 확인", "뉴스":"최신 뉴스 게시물로 이동", "시간표":"자동화 운영 시간 확인"}
TEAM = {"업무추가":"팀 업무 등록 창 열기", "업무목록":"완료 포함 전체 업무", "내업무":"나에게 배정된 업무", "업무완료":"완료할 업무 선택"}
PERSONAL = {"할일":"개인 할 일 목록", "할일추가":"개인 할 일 등록", "일정":"예약된 개인 알림 조회",
            "알림예약":"한국 시간으로 개인 알림 예약", "자동화":"자동화 운영 상태 조회"}


def allowed(name, channel, is_owner, roles=()):
    if name in PUBLIC:
        return True
    if name in TEAM:
        return str(channel) == WORK and (is_owner or TEAM_ROLE in roles)
    return name in PERSONAL and is_owner and str(channel) == PRIVATE


def team_access(api, token, user_id, owner):
    if str(user_id) == owner:
        return True
    member = api("GET", f"/guilds/{GUILD}/members/{user_id}", token, timeout=2)
    return allowed("업무목록", WORK, False, member.get("roles", []))


def definitions():
    for name, desc in {**PUBLIC, **TEAM, **PERSONAL}.items():
        data = {"name":name,"description":desc,"type":1,"options":[]}
        if name in PERSONAL:
            data["default_member_permissions"]="0"
        if name in ("할일추가","알림예약"):
            data["options"].append({"name":"내용","description":"알림 또는 할 일 내용","type":3,
                                    "required":True,"min_length":1,"max_length":140})
            if name=="알림예약":
                data["options"].append({"name":"시각","description":"한국 시간 YYYY-MM-DD HH:MM","type":3,"required":True})
            else:
                data["options"].append({"name":"날짜","description":"YYYY-MM-DD, 생략하면 오늘","type":3})
        yield data


def register(api,token):
    app = api("GET","/users/@me",token)["id"]
    path = f"/applications/{app}/guilds/{GUILD}/commands"
    current = {c["name"]:c for c in api("GET",path,token) if c["type"]==1}
    for definition in definitions():
        old = current.get(definition["name"])
        if old and all(old.get(k,[]) == v for k,v in definition.items()):
            continue
        api("POST",path,token,json=definition)
