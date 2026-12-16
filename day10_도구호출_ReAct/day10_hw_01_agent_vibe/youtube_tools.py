"""YouTube 영상 검색과 상세 정보 조회 도구."""

from pathlib import Path

import requests
from dotenv import dotenv_values
from langchain_core.tools import tool


API_URL = "https://www.googleapis.com/youtube/v3"
ENV_PATH = Path(__file__).resolve().parents[3] / ".env"


def get_api_key() -> str | None:
    return dotenv_values(ENV_PATH).get("YOUTUBE_API_KEY")


@tool
def search_youtube_videos(query: str, max_results: int = 5) -> str:
    """Search YouTube videos and return titles, channels, IDs, URLs, and publish times.

    Args:
        query: Search words or topic
        max_results: Number of results to return, from 1 to 10
    """
    if not query.strip():
        return "검색어를 입력해 주세요."
    if not 1 <= max_results <= 10:
        return "max_results는 1부터 10까지 입력해 주세요."
    key = get_api_key()
    if not key:
        return "YOUTUBE_API_KEY를 저장소 .env에서 찾을 수 없습니다."
    try:
        response = requests.get(
            f"{API_URL}/search",
            params={"part": "snippet", "q": query, "type": "video", "maxResults": max_results, "key": key},
            timeout=20,
        )
        response.raise_for_status()
        items = response.json().get("items", [])
        if not items:
            return "검색 결과가 없습니다."
        return "\n".join(
            f"제목: {item['snippet']['title']}\n채널: {item['snippet']['channelTitle']}\n"
            f"영상 ID: {item['id']['videoId']}\nURL: https://www.youtube.com/watch?v={item['id']['videoId']}\n"
            f"게시 시각: {item['snippet']['publishedAt']}"
            for item in items
        )
    except requests.HTTPError as exc:
        if exc.response is not None and exc.response.status_code == 403:
            return "YouTube API 할당량을 초과했거나 API 권한이 없습니다."
        return "YouTube 검색 API 요청에 실패했습니다."
    except requests.RequestException:
        return "YouTube 검색 API에 연결하지 못했습니다."
    except (KeyError, ValueError):
        return "YouTube 검색 응답을 읽지 못했습니다."


@tool
def get_youtube_video_details(video_id: str) -> str:
    """Look up a YouTube video's title, channel, view and like counts, and duration by video ID.

    Args:
        video_id: YouTube video ID from a search result
    """
    if not video_id.strip():
        return "영상 ID를 입력해 주세요."
    key = get_api_key()
    if not key:
        return "YOUTUBE_API_KEY를 저장소 .env에서 찾을 수 없습니다."
    try:
        response = requests.get(
            f"{API_URL}/videos",
            params={"part": "snippet,statistics,contentDetails", "id": video_id.strip(), "key": key},
            timeout=20,
        )
        response.raise_for_status()
        items = response.json().get("items", [])
        if not items:
            return f"영상 ID '{video_id}'에 해당하는 상세 정보가 없습니다."
        video = items[0]
        snippet, stats = video["snippet"], video.get("statistics", {})
        return (
            f"제목: {snippet['title']}\n채널: {snippet['channelTitle']}\n"
            f"조회수: {stats.get('viewCount', '정보 없음')}\n좋아요: {stats.get('likeCount', '정보 없음')}\n"
            f"길이: {video['contentDetails']['duration']}\n"
            f"URL: https://www.youtube.com/watch?v={video['id']}"
        )
    except requests.HTTPError as exc:
        if exc.response is not None and exc.response.status_code == 403:
            return "YouTube API 할당량을 초과했거나 API 권한이 없습니다."
        return "YouTube 상세 정보 API 요청에 실패했습니다."
    except requests.RequestException:
        return "YouTube 상세 정보 API에 연결하지 못했습니다."
    except (KeyError, ValueError):
        return "YouTube 상세 정보 응답을 읽지 못했습니다."


if __name__ == "__main__":
    search_result = search_youtube_videos.invoke({"query": "면접 준비", "max_results": 5})
    print("[검색 결과]\n" + search_result)
    first_video_id = next(
        (line.removeprefix("영상 ID: ") for line in search_result.splitlines() if line.startswith("영상 ID: ")),
        None,
    )
    if first_video_id:
        print("[첫 영상 상세 정보]\n" + get_youtube_video_details.invoke({"video_id": first_video_id}))
    print("[없는 영상 ID]\n" + get_youtube_video_details.invoke({"video_id": "invalid-video-id-000"}))
