"""영화 문서를 Chroma에 적재하고 의미 검색을 실행합니다."""

import os
from functools import lru_cache
from pathlib import Path

from dotenv import dotenv_values
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_upstage import ChatUpstage, UpstageEmbeddings

from movie_documents import load_movie_documents


HERE = Path(__file__).resolve().parent


def get_upstage_api_key() -> str | None:
    api_key = os.environ.get("UPSTAGE_API_KEY")
    for folder in (HERE.parents[2], HERE.parents[1], HERE.parent, HERE):
        env_path = folder / ".env"
        if env_path.is_file():
            api_key = dotenv_values(env_path).get("UPSTAGE_API_KEY") or api_key

    return api_key


def open_movie_store(*, create: bool = False) -> Chroma:
    return Chroma(
        collection_name="movies_solar_embedding_2",
        embedding_function=UpstageEmbeddings(
            model="solar-embedding-2", api_key=get_upstage_api_key()
        ),
        persist_directory=str(HERE / "chroma_db"),
        collection_configuration={"hnsw": {"space": "cosine"}},
        create_collection_if_not_exists=create,
    )


@lru_cache(maxsize=1)
def load_movie_store() -> Chroma:
    return open_movie_store()


@lru_cache(maxsize=1)
def load_movie_chat_model() -> ChatUpstage:
    return ChatUpstage(
        model="solar-mini-4-5", api_key=get_upstage_api_key(), temperature=0
    )


def index_movies() -> int:
    """영화 ID로 문서를 적재하고 컬렉션에 저장된 영화 수를 반환합니다."""
    documents = load_movie_documents()
    store = open_movie_store(create=True)
    store.add_documents(documents, ids=[str(doc.metadata["id"]) for doc in documents])
    return len(store.get(include=[])["ids"])


def search_movies(
    question: str, k: int = 3, *, metadata_filter: dict | None = None
) -> list[tuple[Document, float]]:
    """질문과 가까운 영화와 코사인 유사도를 높은 순으로 반환합니다."""
    if k <= 0:
        raise ValueError("k는 1 이상이어야 합니다.")

    store = load_movie_store()
    results = store.similarity_search_with_score(question, k=k, filter=metadata_filter)
    return [(document, 1.0 - distance) for document, distance in results]


if __name__ == "__main__":
    print(f"저장된 영화 수: {index_movies()}")
