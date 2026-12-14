import json
import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain_upstage import ChatUpstage
from pydantic import BaseModel, Field

from make_movie_documents import GENRE_FIELDS
from search_movies import search_movies


class MovieConditions(BaseModel):
    search_query: str = Field(description="분위기나 줄거리로 검색할 말. 없으면 영화")
    genre: str | None = Field(description="질문에 명시된 한국어 장르 이름. 없으면 null")
    release_months: list[int] = Field(description="개봉 월. 봄은 3,4,5월이고 가을은 9,10,11월. 조건이 없으면 빈 목록")
    min_rating: float | None = Field(description="최소 평점. 조건이 없으면 null")


def recommend_movies(question, model=None, store=None):
    load_dotenv()
    if not os.getenv("UPSTAGE_API_KEY"):
        raise SystemExit("UPSTAGE_API_KEY가 설정되지 않았습니다.")
    if model is None:
        model = ChatUpstage(model="solar-mini-4-5")
    extract_prompt = ChatPromptTemplate.from_messages([
        ("system", "영화 추천 질문에서 검색어와 명시된 조건만 추출하세요. 추측해서 조건을 추가하지 마세요. 계절은 개봉 월로 바꾸세요."),
        ("human", "{question}"),
    ])
    conditions = (extract_prompt | model.with_structured_output(MovieConditions)).invoke({"question": question})
    search_query = conditions.search_query or "영화"

    folder = Path(__file__).resolve().parent
    genres = json.loads((folder / "outputs" / "movie_genres_ko.json").read_text(encoding="utf-8"))["genres"]
    genre_fields = {item["name"]: f"genre_{GENRE_FIELDS[item['id']]}" for item in genres if item["id"] in GENRE_FIELDS}
    parts = []
    if conditions.genre:
        field = genre_fields.get(conditions.genre)
        if field is None:
            return {"search_query": search_query, "conditions": conditions.model_dump(), "filter": None, "movies": [], "reply": "추천 영화\n조건에 맞는 영화를 찾지 못했습니다."}
        parts.append({field: {"$eq": True}})
    if conditions.release_months:
        parts.append({"release_month": {"$in": conditions.release_months}})
    if conditions.min_rating is not None:
        parts.append({"vote_average": {"$gte": conditions.min_rating}})
    metadata_filter = {"$and": parts} if len(parts) > 1 else (parts[0] if parts else None)

    movies = search_movies(search_query, metadata_filter, store=store)
    if not movies:
        reply = "추천 영화\n조건에 맞는 영화를 찾지 못했습니다."
    else:
        context = "\n\n".join(
            f"{movie['page_content']}\n개봉일: {movie['release_date']}\n평점: {movie['vote_average']}"
            for movie in movies
        )
        answer_prompt = ChatPromptTemplate.from_messages([
            ("system", "제공된 영화만 추천하세요. 영화 제목과 추천 이유를 한국어로 간단히 쓰세요. 제공되지 않은 영화나 사실은 쓰지 마세요."),
            ("human", "질문: {question}\n\n찾은 영화:\n{context}"),
        ])
        answer = (answer_prompt | model).invoke({"question": question, "context": context})
        reply = "추천 영화\n" + str(answer.content)
    return {
        "search_query": search_query,
        "conditions": conditions.model_dump(),
        "filter": metadata_filter,
        "movies": movies,
        "reply": reply,
    }


if __name__ == "__main__":
    result = recommend_movies("봄에 개봉한 평점 7점 이상 영화를 추천해 줘.")
    print(json.dumps(result, ensure_ascii=False, indent=2))
