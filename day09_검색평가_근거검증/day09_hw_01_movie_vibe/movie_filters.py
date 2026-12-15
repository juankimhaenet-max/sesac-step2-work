"""질문의 조건을 원본 영화 데이터와 대조해 의미 검색 범위를 좁힙니다."""

import json
from dataclasses import dataclass
from datetime import date
from typing import Literal

from langchain_core.documents import Document
from langchain_core.exceptions import OutputParserException
from pydantic import BaseModel, Field, field_validator

from movie_documents import MOVIES_PATH
from movie_search import load_movie_chat_model, search_movies


class RatingCondition(BaseModel):
    operator: Literal["eq", "gt", "gte", "lt", "lte"]
    value: float = Field(ge=0, le=10)


class MovieConditions(BaseModel):
    directors: list[str] = Field(default_factory=list)
    cast: list[str] = Field(default_factory=list)
    genres: list[str] = Field(default_factory=list)
    original_language: str | None = None
    released_from: date | None = None
    released_through: date | None = None
    ratings: list[RatingCondition] = Field(default_factory=list)


class ConditionEvidence(BaseModel):
    directors: str = ""
    cast: str = ""
    genres: str = ""
    original_language: str = ""
    release_period: str = ""
    ratings: str = ""


class ProposedConditions(MovieConditions):
    evidence: ConditionEvidence = Field(default_factory=ConditionEvidence)

    @field_validator("released_from", "released_through", mode="before")
    @classmethod
    def empty_date_as_none(cls, value):
        return None if value == "" else value


class ExtractedFilters(BaseModel):
    alternatives: list[ProposedConditions] = Field(default_factory=list)


@dataclass
class MovieFilter:
    conditions: list[MovieConditions]
    matched_ids: list[int]
    fallback_reason: str | None = None

    @property
    def chroma_filter(self) -> dict | None:
        return {"id": {"$in": self.matched_ids}} if self.matched_ids else None


FILTER_PROMPT = """영화 검색 질문에서 후보 영화를 제한하는 명시적인 조건을 JSON으로 추출하세요.
검색 대상 배우나 감독은 역할별 원본 이름 목록에서 고르세요. 한글 발음으로 물으면
같은 사람임이 명확한 경우에만 목록의 정확한 표기(영문 또는 원어)를 사용하세요.
이름을 확정할 수 없거나 사용자가 '감독은 누구야?'처럼 이름을 답으로 요청하면 그 필드는 비우세요.
장르와 원어는 제공된 값 중에서만 고르세요. '한국 영화'는 이 데이터에서 원어 코드 ko입니다.
데이터는 2026년 영화만 있으므로 연도가 없는 계절이나 월은 2026년 기준의 포함 날짜 범위로 변환하세요.
봄은 3~5월, 여름은 6~8월, 가을은 9~11월입니다. 겨울은 1~2월 또는 12월입니다.
개봉 시기의 시작일과 종료일은 ISO 날짜로 쓰고, 평점의 이상/이하와 초과/미만을 구분하세요.
alternatives의 각 항목 내 조건은 모두 만족해야 합니다. 명시적인 또는 조건은 별도 항목으로 나누세요.
조건이 없는 질문은 alternatives를 빈 배열로 두세요. 문서 내용이나 분위기만으로 조건을 추측하지 마세요."""
FILTER_PROMPT += """
evidence의 각 필드에는 해당 조건을 표현한 사용자 질문의 구절을 단 한 글자도 바꾸지 않고 복사하세요.
예를 들어 '한국 영화'는 original_language의 근거이고, '여름에 개봉한'은 release_period의 근거입니다.
줄거리에서 배우, 감독이나 장르를 추론하지 마세요. 그 필드가 질문에 언급되지 않았으면 근거와 조건을 모두 비우세요."""


def read_movies() -> list[dict]:
    with MOVIES_PATH.open(encoding="utf-8-sig") as movie_file:
        return [json.loads(line) for line in movie_file if line.strip()]


def role_names(movie: dict, role: str) -> set[str]:
    return set(movie[role]) | set(movie[f"{role}_original"])


def extract_conditions(question: str, catalog: dict) -> list[ProposedConditions]:
    model = load_movie_chat_model().with_structured_output(ExtractedFilters, method="json_mode")
    schema = json.dumps(ExtractedFilters.model_json_schema(), ensure_ascii=False)
    result = model.invoke(
        [
            ("system", f"{FILTER_PROMPT}\nJSON 스키마: {schema}"),
            ("human", json.dumps({"question": question, "catalog": catalog}, ensure_ascii=False)),
        ]
    )
    return result.alternatives


def matches_conditions(movie: dict, conditions: MovieConditions) -> bool:
    if not set(conditions.directors) <= role_names(movie, "directors"):
        return False
    if not set(conditions.cast) <= role_names(movie, "cast"):
        return False
    if not set(conditions.genres) <= set(movie["genres"]):
        return False
    if conditions.original_language and movie["original_language"] != conditions.original_language:
        return False

    release = date.fromisoformat(movie["release_date"])
    if conditions.released_from and release < conditions.released_from:
        return False
    if conditions.released_through and release > conditions.released_through:
        return False
    score = movie["vote_average"]
    for rating in conditions.ratings:
        comparisons = {
            "eq": score == rating.value,
            "gt": score > rating.value,
            "gte": score >= rating.value,
            "lt": score < rating.value,
            "lte": score <= rating.value,
        }
        if not comparisons[rating.operator]:
            return False
    return True


def build_movie_filter(question: str) -> MovieFilter:
    movies = read_movies()
    catalog = {
        "directors": sorted({name for movie in movies for name in role_names(movie, "directors")}),
        "cast": sorted({name for movie in movies for name in role_names(movie, "cast")}),
        "genres": sorted({genre for movie in movies for genre in movie["genres"]}),
        "original_language": sorted({movie["original_language"] for movie in movies}),
    }
    allowed_values = {field: set(values) for field, values in catalog.items()}
    try:
        extracted = extract_conditions(question, catalog)
    except OutputParserException:
        return MovieFilter([], [], "조건 형식을 확인할 수 없음")
    conditions = []
    for proposal in extracted:
        evidence = proposal.evidence.model_dump()
        explicit_fields = {
            field for field, phrase in evidence.items() if phrase.strip() and phrase in question
        }
        values = {
            field: [value for value in getattr(proposal, field) if value in allowed_values[field]]
            for field in ("directors", "cast", "genres")
            if field in explicit_fields
        }
        language = proposal.original_language
        group = MovieConditions(
            **values,
            original_language=language if (
                "original_language" in explicit_fields and language in allowed_values["original_language"]
            ) else None,
            released_from=proposal.released_from if "release_period" in explicit_fields else None,
            released_through=proposal.released_through if "release_period" in explicit_fields else None,
            ratings=proposal.ratings if "ratings" in explicit_fields else [],
        )
        if group == MovieConditions():
            return MovieFilter([], [], "적용할 조건 없음")
        conditions.append(group)
    if not conditions:
        return MovieFilter([], [], "적용할 조건 없음")
    ids = [
        movie["id"]
        for movie in movies
        if any(matches_conditions(movie, group) for group in conditions)
    ]
    return MovieFilter(conditions, ids, None if ids else "조건에 맞는 영화 없음")


def search_movies_with_filter(
    question: str, k: int = 3, *, movie_filter: MovieFilter | None = None
) -> tuple[MovieFilter, list[tuple[Document, float]]]:
    """적용 조건과 영화별 코사인 유사도를 반환합니다."""
    if k <= 0:
        raise ValueError("k는 1 이상이어야 합니다.")
    plan = movie_filter if movie_filter is not None else build_movie_filter(question)
    results = search_movies(question, k=k, metadata_filter=plan.chroma_filter)
    if plan.chroma_filter and not results:
        plan = MovieFilter(plan.conditions, [], "Chroma에 일치하는 영화 없음")
        results = search_movies(question, k=k)
    return plan, results
