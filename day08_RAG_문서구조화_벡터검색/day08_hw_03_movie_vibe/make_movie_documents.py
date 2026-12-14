import json
from pathlib import Path

from langchain_core.documents import Document


GENRE_FIELDS = {
    12: "adventure", 14: "fantasy", 16: "animation", 18: "drama",
    27: "horror", 28: "action", 35: "comedy", 36: "history",
    53: "thriller", 80: "crime", 99: "documentary", 878: "science_fiction",
    9648: "mystery", 10402: "music", 10749: "romance", 10751: "family",
    10752: "war", 10770: "tv_movie", 37: "western",
}


def make_movie_documents():
    folder = Path(__file__).resolve().parent / "outputs"
    movies = json.loads((folder / "movies_2026.json").read_text(encoding="utf-8"))
    genres = json.loads((folder / "movie_genres_ko.json").read_text(encoding="utf-8"))["genres"]
    genre_names = {genre["id"]: genre["name"] for genre in genres}
    documents = []
    for movie in movies:
        names = [genre_names[genre_id] for genre_id in movie["genre_ids"]]
        metadata = {
            "tmdb_id": movie["id"],
            "title": movie["title"],
            "release_date": movie["release_date"],
            "release_year": int(movie["release_date"][:4]),
            "release_month": int(movie["release_date"][5:7]),
            "vote_average": movie["vote_average"],
            "vote_count": movie["vote_count"],
        }
        metadata.update({f"genre_{field}": genre_id in movie["genre_ids"] for genre_id, field in GENRE_FIELDS.items()})
        documents.append(Document(
            page_content=f"제목: {movie['title']}\n장르: {', '.join(names)}\n줄거리: {movie['overview']}",
            metadata=metadata,
        ))
    (folder / "movie_documents.json").write_text(
        json.dumps([{"page_content": doc.page_content, "metadata": doc.metadata} for doc in documents], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return documents


if __name__ == "__main__":
    print(f"Document 수: {len(make_movie_documents())}")
