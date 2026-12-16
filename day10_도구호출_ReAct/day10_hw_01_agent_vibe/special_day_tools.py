"""한국천문연구원 특일 조회와 남은 날짜 계산 도구."""

from datetime import date
from pathlib import Path

import requests
from dotenv import dotenv_values
from langchain_core.tools import tool


API_URL = "https://apis.data.go.kr/B090041/openapi/service/SpcdeInfoService"
ENV_PATH = Path(__file__).resolve().parents[3] / ".env"


@tool
def search_special_days(year: int, month: int, day_type: str) -> str:
    """한국의 지정 연월 공휴일 또는 기념일을 조회한다.

    Args:
        year: 조회할 연도 (예: 2026)
        month: 조회할 월, 1부터 12까지
        day_type: 조회 종류. 공휴일은 'holiday', 기념일은 'anniversary'
    """
    if not 1 <= month <= 12:
        return "월은 1부터 12까지 입력해 주세요."
    operations = {"holiday": "getRestDeInfo", "anniversary": "getAnniversaryInfo"}
    if day_type not in operations:
        return "day_type은 'holiday' 또는 'anniversary'로 입력해 주세요."

    key = dotenv_values(ENV_PATH).get("DATA_GO_KR_KEY")
    if not key:
        return "DATA_GO_KR_KEY를 .env에서 찾을 수 없습니다."

    try:
        response = requests.get(
            f"{API_URL}/{operations[day_type]}",
            params={"solYear": str(year), "solMonth": f"{month:02d}", "ServiceKey": key},
            timeout=15,
        )
        response.raise_for_status()
        root = __import__("xml.etree.ElementTree", fromlist=["fromstring"]).fromstring(response.content)
        result_code = root.findtext("./header/resultCode")
        if result_code != "00":
            return f"특일 정보를 조회하지 못했습니다. 응답 코드: {result_code}"
        count = int(root.findtext("./body/totalCount", "0"))
        if count == 0:
            return f"{year}년 {month}월에는 조회된 {'공휴일' if day_type == 'holiday' else '기념일'}이 없습니다."
        items = root.findall("./body/items/item")
        return "\n".join(
            f"{item.findtext('locdate')} {item.findtext('dateName')} "
            f"(공휴일 여부: {item.findtext('isHoliday')})"
            for item in items
        )
    except (requests.RequestException, ValueError) as exc:
        return f"특일 정보를 조회하는 중 문제가 발생했습니다: {exc}"
    except Exception as exc:
        return f"특일 응답을 처리하지 못했습니다: {exc}"


@tool
def days_until(target_date: str) -> str:
    """오늘부터 지정한 날짜까지 남은 날짜 수를 계산한다. 날짜는 YYYY-MM-DD 형식이다.

    Args:
        target_date: 목표 날짜 (예: 2026-12-25)
    """
    try:
        target = date.fromisoformat(target_date)
    except ValueError:
        return "날짜를 YYYY-MM-DD 형식으로 입력해 주세요."
    remaining = (target - date.today()).days
    if remaining < 0:
        return f"{target_date}은(는) 지난 날짜입니다."
    return f"오늘부터 {target_date}까지 {remaining}일 남았습니다."


if __name__ == "__main__":
    for label, result in (
        ("공휴일이 있는 달", search_special_days.invoke({"year": 2026, "month": 12, "day_type": "holiday"})),
        ("공휴일이 없는 달", search_special_days.invoke({"year": 2026, "month": 4, "day_type": "holiday"})),
        ("13월", search_special_days.invoke({"year": 2026, "month": 13, "day_type": "holiday"})),
        ("지난 날짜", days_until.invoke({"target_date": "2020-01-01"})),
    ):
        print(f"[{label}]\n{result}\n")
