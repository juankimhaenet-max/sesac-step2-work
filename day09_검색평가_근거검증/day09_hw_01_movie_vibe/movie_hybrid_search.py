"""Chroma 의미 검색과 Kiwi BM25 순위를 합칩니다."""

from dataclasses import dataclass
from functools import lru_cache

from kiwipiepy import Kiwi
from langchain_classic.retrievers import EnsembleRetriever
from langchain_community.retrievers import BM25Retriever
from langchain_core.documents import Document
from langchain_core.runnables import RunnableLambda

from movie_documents import load_movie_documents
from movie_filters import MovieFilter
from movie_search import search_movies


@dataclass
class MovieRankings:
    semantic: list[Document]
    keyword: list[Document]
    hybrid: list[Document]
    filter_applied: bool


@lru_cache(maxsize=1)
def keyword_retriever() -> BM25Retriever:
    kiwi = Kiwi()

    def tokenize(text: str) -> list[str]:
        return [
            token.form.lower()
            for token in kiwi.tokenize(text)
            if token.tag in {"NNG", "NNP", "NNB", "SL"}
        ]

    return BM25Retriever.from_documents(
        load_movie_documents(), preprocess_func=tokenize
    )


def keyword_search(
    question: str, allowed_ids: set[int] | None, k: int
) -> list[Document]:
    retriever = keyword_retriever()
    scores = retriever.vectorizer.get_scores(retriever.preprocess_func(question))
    candidates = [
        (doc, score)
        for doc, score in zip(retriever.docs, scores, strict=True)
        if score > 0 and (allowed_ids is None or doc.metadata["id"] in allowed_ids)
    ]
    candidates.sort(key=lambda hit: hit[1], reverse=True)
    return [doc for doc, _ in candidates[:k]]


def retrieve_movie_rankings(
    question: str, movie_filter: MovieFilter | None = None, k: int = 3
) -> MovieRankings:
    """두 후보 순위와 융합 순위를 반환해 검색 결과를 비교할 수 있게 합니다."""
    if k <= 0:
        raise ValueError("k는 1 이상이어야 합니다.")

    candidate_k = max(k, 10)
    metadata_filter = movie_filter.chroma_filter if movie_filter else None
    allowed_ids = set(movie_filter.matched_ids) if metadata_filter and movie_filter else None

    def semantic_search(query: str) -> list[Document]:
        return [
            doc for doc, _ in search_movies(query, k=candidate_k, metadata_filter=metadata_filter)
        ]

    def bm25_search(query: str) -> list[Document]:
        return keyword_search(query, allowed_ids, candidate_k)

    ensemble = EnsembleRetriever(
        retrievers=[RunnableLambda(semantic_search), RunnableLambda(bm25_search)],
        weights=[0.5, 0.5],
        id_key="id",
    )
    semantic = ensemble.retrievers[0].invoke(question)
    if metadata_filter and not semantic:
        metadata_filter = None
        allowed_ids = None
        semantic = ensemble.retrievers[0].invoke(question)
    keyword = ensemble.retrievers[1].invoke(question)
    hybrid = ensemble.weighted_reciprocal_rank([semantic, keyword])
    return MovieRankings(semantic, keyword, hybrid, metadata_filter is not None)


def search_movies_hybrid(
    question: str, movie_filter: MovieFilter | None = None, k: int = 3
) -> list[Document]:
    """같은 영화는 한 번만 포함해 융합 순위 상위 k편을 반환합니다."""
    return retrieve_movie_rankings(question, movie_filter, k).hybrid[:k]
