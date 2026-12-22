"""여행 요청을 필요한 스페셜리스트에게 맡기는 수퍼바이저."""

from datetime import datetime, timedelta, timezone

from langchain.agents import create_agent
from langchain.tools import tool
from langchain_upstage import ChatUpstage

from specialists import create_specialists


KST = timezone(timedelta(hours=9))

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


def run_supervisor(request, *, today=None):
    """요청 하나를 처리하고 실제로 전달한 입력과 받은 답변을 반환한다."""
    original_request = request
    today = today or datetime.now(KST).date()
    specialists = create_specialists()
    calls = []

    def ask(name, specialist, args, prompt):
        record = {"tool": name, "args": args, "input": prompt}
        calls.append(record)
        messages = specialists[specialist].invoke(
            {"messages": [{"role": "user", "content": prompt}]}
        )["messages"]
        record["answer"] = messages[-1].text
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
            "전체 여행 예산과 숙박비를 구분해 줘. 일정 요청에서 사용자가 숙박 배정액을 "
            "정하지 않았다면 환산한 전체 여행 예산의 절반을 임시 숙박 배정액으로 계산하고, "
            "이를 숙박 일수로 나눠 1박 한도를 알려 줘. 임시 배정임을 답변에 표시해 줘."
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
        answers = {call["tool"]: call["answer"] for call in calls if "answer" in call}
        sources = {
            "ask_weather": "날씨", "ask_budget": "환율과 예산", "ask_places": "여행지",
        }
        sections = [
            f"{label} 답변\n{answers.get(name, '확인 필요')}"
            for name, label in sources.items()
        ]
        prompt = "\n\n".join([f"원래 요청\n{request}", *sections])
        return ask("ask_itinerary", "itinerary", {}, prompt)

    model = ChatUpstage(
        model="solar-mini-4-5", base_url="https://api.upstage.ai/v1", temperature=0,
    )
    supervisor = create_agent(
        model, [ask_weather, ask_budget, ask_places, ask_itinerary],
        system_prompt=f"{SUPERVISOR_PROMPT}\n\n{date_reference(today)}",
        name="supervisor",
    )
    messages = supervisor.invoke(
        {"messages": [{"role": "user", "content": request}]}
    )["messages"]
    return {"request": request, "calls": calls, "answer": messages[-1].text}
