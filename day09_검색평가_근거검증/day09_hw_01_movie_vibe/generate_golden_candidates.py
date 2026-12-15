"""영화 문서에서 한국어 골든셋 검수 후보를 생성합니다."""

import json
from collections import Counter
from itertools import combinations
from pathlib import Path

from deepeval.models import DeepEvalBaseLLM
from deepeval.synthesizer import Synthesizer
from deepeval.synthesizer.config import EvolutionConfig, StylingConfig
from langchain_core.exceptions import OutputParserException
from langchain_upstage import ChatUpstage
from pydantic import ValidationError

from movie_documents import load_movie_documents
from movie_search import get_upstage_api_key


OUTPUT_PATH = Path(__file__).resolve().parent / "outputs" / "golden_candidates.json"
TARGET_COUNT = 8
MOVIE_TITLES = (
    "어벤져스: 둠스데이",
    "슈퍼걸",
    "스트리트 파이터",
    "배드 데이",
    "가방을 든 남자",
    "씬",
    "고스트 솔저",
    "스타의 보디가드",
)
QUESTION_TYPES = {
    "기본 정보": "제목을 밝히고 상영 시간, 개봉일, 원어, 장르 중 하나를 묻는다.",
    "줄거리로 제목 찾기": "제목을 노출하지 않고 줄거리의 구체적인 단서로 영화 제목을 묻는다.",
    "장르·분위기 추천": "제목을 노출하지 않고 장르·분위기와 구체적인 설정을 들어 영화 한 편을 추천받는다.",
    "감독": "감독 이름을 질문에 넣고 해당 감독이 만든 영화 제목을 묻는다. 이름은 문서 표기를 사용한다.",
    "출연": "영화 제목과 배우 이름을 함께 써서 해당 배우의 출연 여부를 묻는다. 이름은 문서 표기를 사용한다.",
    "두 영화 비교": "두 영화 제목을 모두 밝히고 장르, 상영 시간, 개봉일 중 같은 항목을 비교한다.",
}


class SolarSynthesizerModel(DeepEvalBaseLLM):
    def __init__(self):
        api_key = get_upstage_api_key()
        self.primary = ChatUpstage(model="solar-pro-4", api_key=api_key, temperature=0)
        self.fallback = ChatUpstage(
            model="solar-mini-4-5", api_key=api_key, temperature=0
        )

    def load_model(self):
        return self.primary

    def get_model_name(self):
        return "solar-pro-4"

    @staticmethod
    def structured_prompt(prompt, schema):
        schema_json = json.dumps(schema.model_json_schema(), ensure_ascii=False)
        return f"{prompt}\nReturn a JSON object with the exact field names in this schema:\n{schema_json}"

    def generate(self, prompt, schema=None):
        if schema is None:
            return self.primary.invoke(prompt).text
        prompt = self.structured_prompt(prompt, schema)
        try:
            return self.primary.with_structured_output(schema, method="json_mode").invoke(prompt)
        except (OutputParserException, ValidationError):
            return self.fallback.with_structured_output(schema, method="json_mode").invoke(prompt)

    async def a_generate(self, prompt, schema=None):
        if schema is None:
            return (await self.primary.ainvoke(prompt)).text
        prompt = self.structured_prompt(prompt, schema)
        try:
            return await self.primary.with_structured_output(schema, method="json_mode").ainvoke(prompt)
        except (OutputParserException, ValidationError):
            return await self.fallback.with_structured_output(schema, method="json_mode").ainvoke(prompt)


def movie_context(document):
    metadata = document.metadata
    return (
        f"{document.page_content}\n상영 시간: {metadata['runtime']}분"
        f"\n개봉일: {metadata['release_date']}\n원어 코드: {metadata['original_language']}"
    )


def generate_candidates():
    movies_by_title = {doc.metadata["title"]: doc for doc in load_movie_documents()}
    movies = [movies_by_title[title] for title in MOVIE_TITLES]
    singles = [(movie,) for movie in movies]
    pairs = list(combinations(movies, 2))
    model = SolarSynthesizerModel()
    candidates = []
    seen_questions = set()

    for question_type, instruction in QUESTION_TYPES.items():
        groups = pairs if question_type == "두 영화 비교" else singles
        synthesizer = Synthesizer(
            model=model,
            max_concurrent=5,
            evolution_config=EvolutionConfig(num_evolutions=0),
            styling_config=StylingConfig(
                scenario="한국어 영화 질문 도우미 이용자가 영화를 찾거나 영화 정보를 확인한다.",
                task=instruction,
                input_format=f"자연스러운 한국어 질문 한 문장. {instruction}",
                expected_output_format="근거 문서에 있는 사실로 답하는 짧은 한국어 답변. 근거 번호는 쓰지 않는다.",
            ),
        )
        count = 0
        for start in range(0, len(groups), TARGET_COUNT):
            batch = groups[start : start + TARGET_COUNT]
            sources = {tuple(movie_context(doc) for doc in group): group for group in batch}
            goldens = synthesizer.generate_goldens_from_contexts(
                contexts=[list(context) for context in sources],
                include_expected_output=True,
                max_goldens_per_context=1,
            )
            for golden in goldens:
                question = golden.input.strip()
                answer = (golden.expected_output or "").strip()
                if not question or not answer or question in seen_questions:
                    continue
                group = sources[tuple(golden.context)]
                candidates.append(
                    {
                        "id": f"candidate-{len(candidates) + 1:03}",
                        "question_type": question_type,
                        "input": question,
                        "expected_output": answer,
                        "source_movies": [
                            {"id": doc.metadata["id"], "title": doc.metadata["title"]}
                            for doc in group
                        ],
                        "context": golden.context,
                    }
                )
                seen_questions.add(question)
                count += 1
                if count == TARGET_COUNT:
                    break
            if count == TARGET_COUNT:
                break
        print(f"{question_type} 후보 {count}개 생성 (목표 {TARGET_COUNT}개)", flush=True)

    return candidates


if __name__ == "__main__":
    candidates = generate_candidates()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = OUTPUT_PATH.with_suffix(".tmp")
    temporary_path.write_text(
        json.dumps(candidates, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    temporary_path.replace(OUTPUT_PATH)
    counts = Counter(candidate["question_type"] for candidate in candidates)
    movie_ids = {movie["id"] for candidate in candidates for movie in candidate["source_movies"]}
    print(f"저장 위치: {OUTPUT_PATH}")
    print(f"전체 후보 수: {len(candidates)}, 고유 근거 영화 수: {len(movie_ids)}")
    for question_type in QUESTION_TYPES:
        print(f"{question_type}: {counts[question_type]}")
