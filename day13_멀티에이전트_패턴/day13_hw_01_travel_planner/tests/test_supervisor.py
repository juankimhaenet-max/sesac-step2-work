"""README 대표 요청 세 개로 수퍼바이저의 실행 순서를 확인한다."""

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from supervisor import KST, run_supervisor


REQUESTS = (
    "이번 주 금요일부터 2박 3일 도쿄 여행을 가. 항공권 빼고 예산 80만 원이야. 비 오는 날은 실내 위주로 일정 짜 줘.",
    "다음 달 셋째 주말에 오사카 1박 2일, 항공권 빼고 예산 50만 원으로 일정 짜 줘.",
    "이번 주 토요일 도쿄 날씨만 알려 줘.",
)
FULL_ORDER = ["ask_weather", "ask_budget", "ask_places", "ask_itinerary"]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    today = datetime.now(KST).date()
    outputs = HERE / "outputs"
    outputs.mkdir(exist_ok=True)
    errors = []

    for number, request in enumerate(REQUESTS, start=1):
        print(f"=== 대표 요청 {number}\n{request}\n", flush=True)
        result = run_supervisor(request, today=today)
        calls = result["calls"]
        for index, call in enumerate(calls, start=1):
            print(f"[{index}] {call['tool']} {json.dumps(call['args'], ensure_ascii=False)}")
            print(f"맡긴 내용\n{call['input']}\n받은 답변\n{call['answer']}\n")
        print(f"최종 답변\n{result['answer']}\n", flush=True)

        expected = ["ask_weather"] if number == 3 else FULL_ORDER
        actual = [call["tool"] for call in calls]
        if actual != expected:
            errors.append(f"요청 {number} 호출 순서: 예상 {expected}, 실제 {actual}")
        elif number == 3:
            saturday = (today + timedelta(days=5 - today.weekday())).isoformat()
            args = calls[0]["args"]
            if (args["start_date"], args["end_date"]) != (saturday, saturday):
                errors.append(f"요청 3 날짜: 예상 {saturday}, 실제 {args}")
        else:
            itinerary = calls[-1]
            if any(call["answer"] not in itinerary["input"] for call in calls[:3]):
                errors.append(f"요청 {number} 일정표 입력에 스페셜리스트 답변이 누락됐습니다.")
            if number == 1:
                (outputs / "tokyo_itinerary.md").write_text(itinerary["answer"] + "\n", encoding="utf-8")
                print("저장: outputs/tokyo_itinerary.md\n", flush=True)

    if errors:
        raise AssertionError("\n".join(errors))


if __name__ == "__main__":
    main()
