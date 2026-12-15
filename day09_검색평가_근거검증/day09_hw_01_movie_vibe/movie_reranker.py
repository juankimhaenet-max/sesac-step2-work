"""영화 후보를 한국어 CrossEncoder로 다시 정렬합니다."""

from threading import Lock

from langchain_core.documents import Document
from sentence_transformers import CrossEncoder
from torch.nn import Identity


MODEL_NAME = "dragonkue/bge-reranker-v2-m3-ko"
_model: CrossEncoder | None = None
_model_lock = Lock()


def get_reranker() -> CrossEncoder:
    """현재 프로세스에서 모델을 한 번만 로드합니다."""
    global _model
    with _model_lock:
        if _model is None:
            _model = CrossEncoder(
                MODEL_NAME,
                device="cpu",
                max_length=512,
                activation_fn=Identity(),
                model_kwargs={"use_safetensors": True},
            )
        return _model


def rerank_movies(
    question: str, candidates: list[Document], k: int = 3
) -> list[tuple[Document, float]]:
    """질문과 영화 본문의 원점수를 계산해 높은 순으로 최대 k편을 반환합니다."""
    if k <= 0:
        raise ValueError("k는 1 이상이어야 합니다.")
    if not candidates:
        return []

    pairs = [(question, document.page_content) for document in candidates]
    scores = get_reranker().predict(pairs, batch_size=5, show_progress_bar=False)
    ranked = [
        (document, float(score))
        for document, score in zip(candidates, scores, strict=True)
    ]
    return sorted(ranked, key=lambda item: item[1], reverse=True)[:k]
