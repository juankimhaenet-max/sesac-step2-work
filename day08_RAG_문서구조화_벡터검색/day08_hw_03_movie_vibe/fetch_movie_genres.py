import json
import os
from pathlib import Path

import requests
from dotenv import load_dotenv


def fetch_movie_genres():
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if not env_path.is_file():
        print("TMDB 키 있음: False")
        raise SystemExit("8일차 폴더에 .env 파일이 없습니다.")

    load_dotenv()
    token = os.getenv("TMDB_ACCESS_TOKEN")
    print(f"TMDB 키 있음: {bool(token)}")
    if not token:
        raise SystemExit("TMDB_ACCESS_TOKEN을 확인해 주세요.")

    response = requests.get(
        "https://api.themoviedb.org/3/genre/movie/list",
        headers={"Authorization": f"Bearer {token}"},
        params={"language": "ko-KR"},
        timeout=10,
    )
    print(f"응답 상태 코드: {response.status_code}")
    response.raise_for_status()

    genres = response.json()["genres"]
    output_path = Path(__file__).resolve().parent / "outputs" / "movie_genres_ko.json"
    output_path.write_text(
        json.dumps({"genres": genres}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print("한국어 장르 이름:", ", ".join(genre["name"] for genre in genres))


if __name__ == "__main__":
    fetch_movie_genres()
