"""제공된 네 도구를 직접 사용하는 여행 계획 에이전트."""

from datetime import datetime

from langchain.agents import create_agent

from specialists import ITINERARY_RULES, LODGING_RULE, create_solar_model, tool_evidence
from supervisor import KST, date_reference
from travel_tools import ALL_TOOLS


def run_single_agent(request, *, today=None, config=None):
    today = today or datetime.now(KST).date()
    prompt = (
        "너는 여행 계획 도우미다. get_forecast로 날씨를 조회하고, convert_currency로 예산을 환산한다. "
        "금액 계산은 calculate로 하고, travel_guide에서 필요한 볼거리·할 거리·숙소 정보를 조회한다. "
        "요청의 항공권 제외 조건을 지킨다. 2박 3일이면 시작일에 2일을 더한 날짜가 종료일이다.\n"
        f"{LODGING_RULE}\n{ITINERARY_RULES}\n\n{date_reference(today)}"
    )
    agent = create_agent(create_solar_model(), ALL_TOOLS, system_prompt=prompt, name="single_agent")
    settings = config or {}
    messages = agent.invoke(
        {"messages": [{"role": "user", "content": request}]},
        config={**settings, "metadata": {**settings.get("metadata", {}), "comparison_role": "single_agent"}},
    )["messages"]
    return {"answer": messages[-1].text, "tools": tool_evidence(messages)}
