import json
import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_upstage import UpstageEmbeddings


def search_movies(question, metadata_filter=None, k=3, store=None):
    if store is None:
        load_dotenv()
        if not os.getenv("UPSTAGE_API_KEY"):
            raise SystemExit("UPSTAGE_API_KEY가 설정되지 않았습니다.")
        store = Chroma(
            collection_name="movies_2026",
            embedding_function=UpstageEmbeddings(model="solar-embedding-2"),
            persist_directory=str(Path(__file__).resolve().parent / "chroma_db"),
        )
    matches = store.similarity_search_with_score(question, k=k, filter=metadata_filter)
    return [
        {
            "title": doc.metadata["title"],
            "page_content": doc.page_content,
            "release_date": doc.metadata["release_date"],
            "vote_average": doc.metadata["vote_average"],
            "similarity": round(1 - distance, 4),
            "metadata": doc.metadata,
        }
        for doc, distance in matches
    ]


def run_missions():
    question = "봄에 개봉한 평점 7점 이상 영화"
    missions = {
        "A": {"question": question, "filter": None},
        "B": {"question": question, "filter": {"vote_average": {"$gte": 7}}},
        "C_and": {"question": question, "filter": {"$and": [
            {"release_month": {"$in": [3, 4, 5]}},
            {"vote_average": {"$gte": 7}},
        ]}},
        "C_or": {"question": "판타지 또는 애니메이션 영화", "filter": {"$or": [
            {"genre_fantasy": {"$eq": True}},
            {"genre_animation": {"$eq": True}},
        ]}},
    }
    for mission in missions.values():
        mission["results"] = search_movies(mission["question"], mission["filter"])
    output = Path(__file__).resolve().parent / "outputs" / "search_missions.json"
    output.write_text(json.dumps(missions, ensure_ascii=False, indent=2), encoding="utf-8")
    for name, mission in missions.items():
        print(name, [(r["title"], r["release_date"], r["vote_average"], r["similarity"]) for r in mission["results"]])


if __name__ == "__main__":
    run_missions()
