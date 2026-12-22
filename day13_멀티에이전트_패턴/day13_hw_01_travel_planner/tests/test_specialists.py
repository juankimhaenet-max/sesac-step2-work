"""Solar로 스페셜리스트를 한 명씩 실행하고 도구 호출과 답변을 확인한다."""

import json
import sys
from datetime import date, timedelta
from pathlib import Path

from langchain.messages import AIMessage, ToolMessage

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from specialists import create_specialists


def run_specialist(name, agent, prompt, expected_tools):
    print(f"=== {name}\n입력\n{prompt}", flush=True)
    messages = agent.invoke({"messages": [{"role": "user", "content": prompt}]})["messages"]
    results = {message.tool_call_id: message for message in messages if isinstance(message, ToolMessage)}
    calls = [
        {"name": call["name"], "args": call["args"], "result": results[call["id"]].text}
        for message in messages if isinstance(message, AIMessage)
        for call in message.tool_calls
    ]
    for call in calls:
        print(f"도구 {call['name']}({json.dumps(call['args'], ensure_ascii=False)})")
        print(f"도구 결과\n{call['result']}")
    if not calls:
        print("도구 호출 없음")
    answer = messages[-1].text
    print(f"최종 답변\n{answer}\n", flush=True)
    actual_tools = {call["name"] for call in calls}
    if actual_tools != expected_tools:
        raise AssertionError(f"{name} 도구 호출: 예상 {sorted(expected_tools)}, 실제 {sorted(actual_tools)}")
    if any(result.status == "error" for result in results.values()):
        raise AssertionError(f"{name} 도구 호출에서 오류가 발생했습니다.")
    if not answer.strip():
        raise AssertionError(f"{name} 최종 답변이 비었습니다.")
    return {"specialist": name, "input": prompt, "tool_calls": calls, "answer": answer}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    agents = create_specialists()
    today = date.today()
    friday = today + timedelta(days=(4 - today.weekday()) % 7)
    trip = f"도쿄(Tokyo) 2박 3일, {friday}~{friday + timedelta(days=2)}, 1인, 전체 예산 80만 원"

    weather = run_specialist("날씨", agents["weather"], trip, {"get_forecast"})
    budget = run_specialist(
        "환율과 예산", agents["budget"],
        f"{trip}\n80만 원을 엔으로 환산해 줘. 숙박비로 환산액의 절반을 배정하고 2박 기준 1박 한도를 계산해 줘.",
        {"convert_currency", "calculate"},
    )
    places = run_specialist(
        "여행지", agents["places"],
        f"{trip}\n볼거리(See)와 숙소(Sleep) 후보를 찾아 줘.\n\n"
        f"날씨 답변\n{weather['answer']}\n\n환율과 예산 답변\n{budget['answer']}",
        {"travel_guide"},
    )
    sources = (weather, budget, places)
    itinerary_input = trip + "\n\n" + "\n\n".join(
        f"{record['specialist']} 답변\n{record['answer']}" for record in sources
    )
    itinerary = run_specialist("일정표", agents["itinerary"], itinerary_input, set())

    output = HERE / "outputs" / "specialists.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(
        json.dumps([*sources, itinerary], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print("저장: outputs/specialists.json")


if __name__ == "__main__":
    main()
