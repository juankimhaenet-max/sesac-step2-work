"""검색 설정을 적용하고 최종 근거 답변을 만듭니다."""

from langchain_core.documents import Document

from movie_filters import MovieFilter, build_movie_filter, search_movies_with_filter
from movie_hybrid_search import MovieRankings, retrieve_movie_rankings
from movie_rag import answer_with_evidence
from movie_reranker import rerank_movies


SETTINGS = ("기법 없음", "하이브리드만", "리랭킹만", "둘 다")
SELECTED_SETTING = "하이브리드만"
TOP_K = 3
CANDIDATE_K = 10


def select_documents(
    question: str, setting: str, rankings: MovieRankings
) -> list[Document]:
    if setting == "기법 없음":
        return rankings.semantic[:TOP_K]
    if setting == "하이브리드만":
        return rankings.hybrid[:TOP_K]
    candidates = rankings.semantic if setting == "리랭킹만" else rankings.hybrid
    return [
        document
        for document, _ in rerank_movies(question, candidates[:CANDIDATE_K], k=TOP_K)
    ]


def search_for_setting(
    question: str, setting: str, movie_filter: MovieFilter | None = None
) -> list[Document]:
    """6단계 필터를 적용하고 지정된 검색 설정으로 최대 세 편을 반환합니다."""
    if setting not in SETTINGS:
        raise ValueError(f"알 수 없는 검색 설정: {setting}")
    if setting in ("기법 없음", "리랭킹만"):
        k = TOP_K if setting == "기법 없음" else CANDIDATE_K
        _, hits = search_movies_with_filter(question, k=k, movie_filter=movie_filter)
        documents = [document for document, _ in hits]
        if setting == "기법 없음":
            return documents
        return [document for document, _ in rerank_movies(question, documents, k=TOP_K)]
    if movie_filter is None:
        movie_filter = build_movie_filter(question)
    rankings = retrieve_movie_rankings(question, movie_filter, k=CANDIDATE_K)
    return select_documents(question, setting, rankings)


def answer_with_selected_setting(question: str) -> tuple[str, list[tuple[int, Document]]]:
    """선택한 검색 설정으로 답하고, 검색 문서를 근거 번호 순서로 반환합니다."""
    documents = search_for_setting(question, SELECTED_SETTING)
    answer = answer_with_evidence(question, documents)
    return answer, list(enumerate(documents, start=1))
