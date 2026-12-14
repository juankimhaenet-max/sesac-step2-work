import json
import os
from pathlib import Path

import requests
from dotenv import load_dotenv


def fetch_movies_2026():
    if not (Path(__file__).resolve().parent.parent / ".env").is_file():
        raise SystemExit("8일차 폴더에 .env 파일이 없습니다.")
    load_dotenv()
    token = os.getenv("TMDB_ACCESS_TOKEN")
    if not token:
        raise SystemExit("TMDB_ACCESS_TOKEN을 확인해 주세요.")

    movies = []
    seen_ids = set()
    page = 1
    while len(movies) < 30:
        response = requests.get(
            "https://api.themoviedb.org/3/discover/movie",
            headers={"Authorization": f"Bearer {token}"},
            params={
                "language": "ko-KR",
                "page": page,
                "release_date.gte": "2026-01-01",
                "release_date.lte": "2026-12-31",
            },
            timeout=20,
        )
        response.raise_for_status()
        data = response.json()
        for movie in data["results"]:
            if movie["release_date"].startswith("2026-") and movie["overview"].strip() and movie["id"] not in seen_ids:
                movies.append(movie)
                seen_ids.add(movie["id"])
        if page >= data["total_pages"]:
            break
        page += 1

    output_path = Path(__file__).resolve().parent / "outputs" / "movies_2026.json"
    output_path.write_text(json.dumps(movies, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"저장한 영화 수: {len(movies)}")
    if movies:
        first = movies[0]
        print(f"첫 영화: {first['title']} / {first['release_date']} / {first['overview']}")


if __name__ == "__main__":
    fetch_movies_2026()
