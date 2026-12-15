"""영화 JSONL을 영화 한 편당 하나의 검색 문서로 읽습니다."""

import json
from pathlib import Path

from langchain_core.documents import Document


MOVIES_PATH = Path(__file__).resolve().parent / "data" / "movies_2026.jsonl"
METADATA_FIELDS = (
    "id",
    "title",
    "release_date",
    "original_language",
    "runtime",
    "vote_average",
    "vote_count",
    "poster_path",
)


def format_names(names: list[str], original_names: list[str]) -> str:
    return ", ".join(
        name if name == original else f"{name} ({original})"
        for name, original in zip(names, original_names, strict=True)
    )


def load_movie_documents() -> list[Document]:
    """파일 순서대로 영화별 Document를 반환합니다."""
    documents = []
    with MOVIES_PATH.open(encoding="utf-8-sig") as movies_file:
        for line in movies_file:
            if not line.strip():
                continue

            movie = json.loads(line)
            title = movie["title"]
            original_title = movie["original_title"]
            if original_title != title:
                title = f"{title} ({original_title})"

            genres = ", ".join(movie["genres"])
            directors = format_names(movie["directors"], movie["directors_original"])
            cast = format_names(movie["cast"], movie["cast_original"])
            page_content = (
                f"제목: {title}\n"
                f"장르: {genres}\n"
                f"감독: {directors}\n"
                f"출연: {cast}\n"
                f"줄거리: {movie['overview']}"
            )
            metadata = {field: movie[field] for field in METADATA_FIELDS}
            documents.append(Document(page_content=page_content, metadata=metadata))

    return documents


if __name__ == "__main__":
    documents = load_movie_documents()
    print(f"Document 수: {len(documents)}")
    print(documents[0].page_content)
    print(documents[0].metadata)
