"""README의 네 유형으로 대표 요청을 Jev에 분류시킨다."""

import os
import sys
from pathlib import Path

from langchain_typesafe import Choice, TypeSafeClassifier

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "utils"))
from env_tools import load_env

load_env(Path(__file__).resolve().parent)
classifier = TypeSafeClassifier(
    model="jev", api_key=os.environ["TIMELY_API_KEY"], base_url="https://api.timelyrouter.ai"
)
choice = Choice(
    instructions="사용자의 요청을 네 유형 중 하나로 분류한다.",
    criteria={
        "일정·할 일": "할 일 등록·조회·수정·삭제, 공휴일·남은 날 조회, 전송 없는 할 일 추천",
        "디스코드": "채널 메시지 조회·요약이나 이미 정해진 내용의 전송",
        "추천·발송": "할 일을 추천하고 그 결과를 디스코드로 보내 달라는 요청",
        "일반 대화": "인사처럼 일정·할 일·디스코드 도구가 필요 없는 요청",
    },
)
for question in [
    "내일 'RAG 평가 노트 정리' 할 일 추가해 줘",
    "오늘 할 일 추천해서 알림 채널에 보내 줘",
    "공부 채널의 최근 메시지 10개를 세 줄로 요약해 줘",
    "안녕",
]:
    result = classifier.invoke({"state": question, "questions": {"유형": choice}}).choices["유형"]
    print(question)
    print(result.model_dump_json())
