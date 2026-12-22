"""여행 요청을 필요한 스페셜리스트에게 맡기는 수퍼바이저."""

import re
from datetime import datetime, timedelta, timezone

from langchain.agents import create_agent
from langchain.tools import tool

from specialists import LODGING_RULE, create_solar_model, create_specialists, tool_evidence


KST = timezone(timedelta(hours=9))
DAY_NAMES = {"첫째": 1, "둘째": 2, "셋째": 3, "넷째": 4, "다섯째": 5}
TIME_EDIT = re.compile(r"(첫째|둘째|셋째|넷째|다섯째|\d+일차)\s*(?:날\s*)?(오전|오후|저녁)")
UI_ITINERARY_FORMAT = (
    "각 날짜의 제목은 '### 1일차 (날짜)'처럼 쓰고 날짜별 일정은 표 대신 "
    "'- **오전:** 내용', '- **오후:** 내용', '- **저녁:** 내용' 형식으로 각각 정확히 한 줄에 적는다."
)

SUPERVISOR_PROMPT = """너는 여행 계획 수퍼바이저다. 필요한 스페셜리스트 도구만 한 번에 하나씩 호출한다.
날씨만 물으면 ask_weather만 호출하고 받은 날씨를 그대로 답한다. 환율이나 여행지만 물으면 해당 도구만 호출한다.
날짜는 한국 시간 기준 참조 날짜를 사용하고 2박 3일이면 시작일에 2일을 더한 날짜가 종료일이다.
예산이 포함된 전체 일정은 ask_weather → ask_budget → ask_places → ask_itinerary 순으로 호출한다.
ask_budget에는 여행 전체 예산, 숙박 일수와 항공권 제외 등 사용자가 정한 조건을 전달한다.
ask_places에는 날씨 답변의 비·눈 날짜와 예산 답변의 1박 한도를 통화와 함께 전달한다.
예보를 얻지 못하면 '예보 없음', 숙박 한도를 받지 못하면 '미정'을 전달한다.
ask_itinerary는 단독 호출한다. 이 도구는 앞의 세 답변 원문을 받아 최종 일정표를 작성한다.
도구 결과에 없는 날씨, 가격, 장소는 만들지 않는다."""


def date_reference(today):
    monday = today - timedelta(days=today.weekday())
    next_month = (today.replace(day=28) + timedelta(days=4)).replace(day=1)
    third_saturday = next_month + timedelta(days=(5 - next_month.weekday()) % 7 + 14)
    weekday = "월화수목금토일"[today.weekday()]
    return (
        f"한국 시간 기준 오늘은 {today}({weekday})입니다.\n"
        f"이번 주 금요일 {monday + timedelta(days=4)}, "
        f"이번 주 토요일 {monday + timedelta(days=5)}, "
        f"다음 달 셋째 주말 {third_saturday}~{third_saturday + timedelta(days=1)}"
    )


def itinerary_slot(itinerary, day, period):
    """일정표에서 지정한 날짜와 시간대의 본문 범위를 찾는다."""
    heading = re.search(rf"^### {day}일차\b[^\n]*\n", itinerary, flags=re.MULTILINE)
    if heading is None:
        return None
    start = heading.end()
    rest = itinerary[start:]
    next_heading = re.search(r"^#{1,3} ", rest, flags=re.MULTILINE)
    if next_heading:
        rest = rest[:next_heading.start()]
    slot = re.search(rf"^- \*\*{period}:\*\* (.+)$", rest, flags=re.MULTILINE)
    return (start + slot.start(1), start + slot.end(1)) if slot else None


def run_supervisor(request, *, today=None, config=None, checkpointer=None, previous_itinerary=""):
    """요청 하나를 처리하고 실제로 전달한 입력과 받은 답변을 반환한다."""
    original_request = request
    today = today or datetime.now(KST).date()
    edit = (
        TIME_EDIT.search(request)
        if checkpointer is not None and re.search(r"바꿔|바꾸|변경|수정|고쳐|교체|조정", request)
        else None
    )
    edit_slot = None
    if edit:
        if not previous_itinerary:
            return {"request": request, "calls": [], "tools": [], "itinerary": None,
                    "answer": "먼저 도시, 여행 날짜, 예산을 알려 주시면 수정할 일정표를 만들 수 있어요."}
        day_name, period = edit.groups()
        day = DAY_NAMES[day_name] if day_name in DAY_NAMES else int(day_name.removesuffix("일차"))
        edit_slot = itinerary_slot(previous_itinerary, day, period)
        if edit_slot is None:
            return {"request": request, "calls": [], "tools": [], "itinerary": None,
                    "answer": f"기존 일정에서 {day}일차 {period}을 찾지 못했어요. 수정할 날짜와 시간대를 확인해 주세요."}
    specialists = create_specialists()
    calls = []
    itinerary = None

    def agent_config(role):
        settings = config or {}
        return {**settings, "metadata": {**settings.get("metadata", {}), "comparison_role": role}}

    def ask(name, specialist, args, prompt):
        record = {"tool": name, "args": args, "input": prompt}
        calls.append(record)
        messages = specialists[specialist].invoke(
            {"messages": [{"role": "user", "content": prompt}]},
            config=agent_config(specialist),
        )["messages"]
        record["answer"] = messages[-1].text
        record["tools"] = tool_evidence(messages)
        return record["answer"]

    @tool
    def ask_weather(city: str, start_date: str, end_date: str) -> str:
        """영어 도시 이름과 YYYY-MM-DD 시작일·종료일로 날씨를 확인한다."""
        args = {"city": city, "start_date": start_date, "end_date": end_date}
        return ask(
            "ask_weather", "weather", args,
            f"{city}의 {start_date}~{end_date} 예보와 비·눈 예상 날짜를 알려 줘.",
        )

    @tool
    def ask_budget(request: str) -> str:
        """금액·통화·숙박 일수와 지출 조건을 받아 환산 금액과 예산을 계산한다."""
        prompt = (
            f"원래 사용자 요청: {original_request}\n맡긴 일: {request}\n"
            f"전체 여행 예산과 숙박비를 구분한다. {LODGING_RULE}"
        )
        return ask("ask_budget", "budget", {"request": request}, prompt)

    @tool
    def ask_places(city: str, wet_dates: str, lodging_budget: str, request: str) -> str:
        """도시, 비·눈 날짜 또는 예보 상태, 1박 예산과 통화로 여행지 후보를 찾는다."""
        args = {
            "city": city, "wet_dates": wet_dates,
            "lodging_budget": lodging_budget, "request": request,
        }
        return ask(
            "ask_places", "places", args,
            f"도시: {city}\n비·눈 예상일 또는 예보 상태: {wet_dates}\n"
            f"1박 숙박 예산: {lodging_budget}\n요청: {request}",
        )

    @tool(return_direct=True)
    def ask_itinerary() -> str:
        """날씨·예산·여행지 답변을 모두 받은 뒤 그 원문으로 최종 일정표를 쓴다."""
        nonlocal itinerary
        answers = {call["tool"]: call["answer"] for call in calls if "answer" in call}
        if edit_slot is not None:
            start, end = edit_slot
            place_answer = answers.get("ask_places", "")
            prompt = (
                f"요청: {request}\n수정할 항목: {day}일차 {period}\n"
                f"기존 일정표:\n{previous_itinerary}\n\n추가 여행지 근거:\n{place_answer}\n"
                "해당 시간대에 들어갈 본문 한 줄만 답한다. 시간대 제목, 목록 기호, 설명은 붙이지 않는다. "
                "사용자가 요구한 활동을 해당 시간대의 주 일정으로 삼는다. "
                "기존 일정이나 추가 근거에 있는 장소를 활용하고 새로운 가격은 만들지 않는다."
            )
            replacement = ask("ask_itinerary", "itinerary", {}, prompt).strip()
            replacement = re.sub(rf"^(?:[-*]\s+)?\*{{0,2}}{period}\s*:\*{{0,2}}\s*", "", replacement)
            if not replacement or "\n" in replacement:
                return "해당 시간대만 수정할 수 있는 문장을 받지 못했어요. 기존 일정은 유지했어요."
            itinerary = previous_itinerary[:start] + replacement + previous_itinerary[end:]
            return itinerary
        sources = {
            "ask_weather": "날씨", "ask_budget": "환율과 예산", "ask_places": "여행지",
        }
        sections = [
            f"{label} 답변\n{answers.get(name, '확인 필요')}"
            for name, label in sources.items()
        ]
        prompt = "\n\n".join([f"원래 요청\n{request}", *sections])
        if checkpointer is not None:
            prompt += f"\n\n{UI_ITINERARY_FORMAT}"
        itinerary = ask("ask_itinerary", "itinerary", {}, prompt)
        return itinerary

    prompt = f"{SUPERVISOR_PROMPT}\n\n{date_reference(today)}"
    if edit_slot is not None:
        prompt += (
            "\n이번 요청은 기존 일정의 한 시간대만 고치는 요청이다. 이전 날씨와 예산을 유지한다. "
            "기존 일정의 장소로 수정할 수 있으면 ask_itinerary만 호출한다. "
            "새 후보가 꼭 필요하면 ask_places를 먼저 호출하고 ask_itinerary로 마무리한다."
        )
    supervisor = create_agent(
        create_solar_model(), [ask_weather, ask_budget, ask_places, ask_itinerary],
        system_prompt=prompt, name="supervisor", checkpointer=checkpointer,
    )
    messages = supervisor.invoke(
        {"messages": [{"role": "user", "content": request}]},
        config=agent_config("supervisor"),
    )["messages"]
    return {
        "request": request, "calls": calls, "answer": messages[-1].text,
        "tools": [tool for call in calls for tool in call.get("tools", [])],
        "itinerary": itinerary,
    }
