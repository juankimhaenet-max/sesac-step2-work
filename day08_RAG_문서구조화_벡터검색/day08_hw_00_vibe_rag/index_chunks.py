import hashlib
import json
from pathlib import Path

from langchain_chroma import Chroma
from langchain_core.documents import Document

from embed_chunks import make_embeddings


BASE = Path(__file__).resolve().parent
COLLECTION = "youth_welfare_hw00"


def open_store():
    return Chroma(
        collection_name=COLLECTION,
        embedding_function=make_embeddings(),
        persist_directory=str(BASE / "chroma_db"),
        collection_metadata={"hnsw:space": "cosine"},
    )


def index_chunks():
    data = json.loads((BASE / "outputs" / "chunks.json").read_text(encoding="utf-8"))
    documents = []
    ids = []
    for chunk in data:
        metadata = dict(chunk["metadata"])
        metadata["categories"] = ",".join(metadata["categories"])
        documents.append(Document(page_content=chunk["page_content"], metadata=metadata))
        ids.append(hashlib.sha256(f"{metadata['page']}:{chunk['page_content']}".encode()).hexdigest())
    store = open_store()
    store.add_documents(documents, ids=ids)
    print(f"벡터 DB 청크 수: {store._collection.count()}")


if __name__ == "__main__":
    index_chunks()
