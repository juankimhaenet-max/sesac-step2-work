"""같은 골든셋으로 네 영화 검색 설정과 의미 검색 베이스라인을 비교합니다."""

import argparse
import json
from pathlib import Path

from deepeval.test_case import LLMTestCase

from evaluate_baseline import (
    OUTPUTS,
    attach_metric_results,
    build_jev_judge,
    build_metrics,
    summarize_metrics,
)
from movie_filters import build_movie_filter
from movie_hybrid_search import retrieve_movie_rankings
from movie_rag import NO_EVIDENCE, answer_with_evidence
from movie_search import search_movies
from movie_search_settings import CANDIDATE_K, SETTINGS, TOP_K, select_documents
from movie_search_settings import search_for_setting as search_for_setting


BASELINE = "5단계 Jev 베이스라인"


def evaluate_search_settings(
    golden_path: Path, output_path: Path, limit: int | None = None
) -> dict:
    if golden_path.resolve() == output_path.resolve():
        raise ValueError("골든셋과 결과 파일 경로는 달라야 합니다.")
    goldens = json.loads(golden_path.read_text(encoding="utf-8"))
    if not isinstance(goldens, list) or not goldens or (limit is not None and limit < 1):
        raise ValueError("골든셋에는 한 문항 이상이 있어야 하며 limit은 양수여야 합니다.")

    judge = build_jev_judge()
    metric_names = build_metrics(judge, "jev").keys()
    rows_by_setting = {setting: [] for setting in (BASELINE, *SETTINGS)}
    cases_by_setting = {setting: [] for setting in rows_by_setting}
    for golden in goldens[:limit]:
        question = golden["input"]
        expected = golden["expected_output"]
        outside = expected == NO_EVIDENCE
        movie_filter = build_movie_filter(question)
        rankings = retrieve_movie_rankings(question, movie_filter, k=CANDIDATE_K)
        filter_record = {
            "conditions": [
                condition.model_dump(mode="json", exclude_defaults=True)
                for condition in movie_filter.conditions
            ],
            "matched_ids": movie_filter.matched_ids,
            "applied": rankings.filter_applied,
            "fallback_reason": movie_filter.fallback_reason or (
                "Chroma에 일치하는 영화 없음"
                if movie_filter.chroma_filter and not rankings.filter_applied
                else None
            ),
        }
        if rankings.filter_applied:
            baseline = [document for document, _ in search_movies(question, k=TOP_K)]
        else:
            baseline = rankings.semantic[:TOP_K]

        for setting, rows in rows_by_setting.items():
            documents = baseline if setting == BASELINE else select_documents(
                question, setting, rankings
            )
            actual = answer_with_evidence(question, documents)
            retrieved = [
                {
                    "number": number,
                    "page_content": document.page_content,
                    "metadata": document.metadata,
                }
                for number, document in enumerate(documents, start=1)
            ]
            rows.append(
                {
                    "id": golden["id"],
                    "question_type": golden["question_type"],
                    "input": question,
                    "expected_output": expected,
                    "actual_output": actual,
                    "source_movies": golden["source_movies"],
                    "retrieved_movies": retrieved,
                    "filter": None if setting == BASELINE else filter_record,
                    "is_out_of_scope": outside,
                    "refusal_success": actual.strip() == NO_EVIDENCE if outside else None,
                }
            )
            if not outside:
                cases_by_setting[setting].append(
                    LLMTestCase(
                        input=question,
                        expected_output=expected,
                        actual_output=actual,
                        context=golden["context"],
                        retrieval_context=[
                            json.dumps(source, ensure_ascii=False) for source in retrieved
                        ],
                    )
                )
        print(f"{golden['id']} 검색·답변 완료", flush=True)

    report = {
        "golden_path": str(golden_path),
        "judge": judge.get_model_name(),
        "judge_mode": "jev",
        "sample_count": len(goldens[:limit]),
        "limit": limit,
        "settings": {},
    }
    for setting, rows in rows_by_setting.items():
        inside = [row for row in rows if not row["is_out_of_scope"]]
        outside = [row for row in rows if row["is_out_of_scope"]]
        attach_metric_results(cases_by_setting[setting], inside, build_metrics(judge, "jev"))
        question_types = dict.fromkeys(row["question_type"] for row in inside)
        report["settings"][setting] = {
            "metrics": summarize_metrics(inside, metric_names),
            "metrics_by_question_type": {
                kind: summarize_metrics(
                    [row for row in inside if row["question_type"] == kind], metric_names
                )
                for kind in question_types
            },
            "out_of_scope_refusals": {
                "count": len(outside),
                "successful": sum(row["refusal_success"] for row in outside),
            },
            "items": rows,
        }
        print(f"{setting} 평가 완료", flush=True)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = output_path.with_suffix(output_path.suffix + ".tmp")
    temp_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp_path.replace(output_path)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--golden", type=Path, default=OUTPUTS / "golden_set.json")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--limit", type=int, help="동작 확인용 최대 문항 수")
    args = parser.parse_args()
    if not args.golden.is_file():
        parser.error(f"골든셋 파일을 찾을 수 없습니다: {args.golden}")
    suffix = "_smoke" if args.limit is not None else ""
    output = args.output or OUTPUTS / f"search_settings_jev{suffix}.json"
    report = evaluate_search_settings(args.golden, output, args.limit)
    print(f"{report['sample_count']}문항 검색 설정 비교 완료: {output}")
