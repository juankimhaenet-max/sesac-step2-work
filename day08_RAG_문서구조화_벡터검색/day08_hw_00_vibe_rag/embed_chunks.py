from dotenv import load_dotenv
from langchain_upstage import UpstageEmbeddings


def make_embeddings():
    load_dotenv()
    return UpstageEmbeddings(model="solar-embedding-2")


if __name__ == "__main__":
    embeddings = make_embeddings()
    print(f"임베딩 모델: {embeddings.model}")
