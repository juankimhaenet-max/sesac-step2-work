import json
import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_upstage import UpstageEmbeddings


def store_movie_vectors():
    load_dotenv()
    if not os.getenv("UPSTAGE_API_KEY"):
        raise SystemExit("UPSTAGE_API_KEY가 설정되지 않았습니다.")

    folder = Path(__file__).resolve().parent
    data = json.loads((folder / "outputs" / "movie_documents.json").read_text(encoding="utf-8"))
    documents = [Document(page_content=item["page_content"], metadata=item["metadata"]) for item in data]
    ids = [str(doc.metadata["tmdb_id"]) for doc in documents]
    store = Chroma(
        collection_name="movies_2026",
        embedding_function=UpstageEmbeddings(model="solar-embedding-2"),
        persist_directory=str(folder / "chroma_db"),
        collection_metadata={"hnsw:space": "cosine"},
    )
    store.add_documents(documents, ids=ids)
    print(f"Document 수: {len(documents)}")
    print(f"벡터 DB 영화 수: {store._collection.count()}")


if __name__ == "__main__":
    store_movie_vectors()
