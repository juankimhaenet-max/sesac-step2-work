"""검수된 골든셋으로 영화 RAG의 베이스라인을 측정합니다."""

import argparse
import json
import os
from pathlib import Path
from statistics import mean

from deepeval import evaluate
from deepeval.evaluate import AsyncConfig, CacheConfig, DisplayConfig
from deepeval.metrics import (
    AnswerRelevancyMetric,
    ContextualPrecisionMetric,
    ContextualRecallMetric,
    ContextualRelevancyMetric,
    FaithfulnessMetric,
    GEval,
    JevEval,
)
from deepeval.metrics.jev_eval.questions import Score
from deepeval.models import TypeSafeModel
from deepeval.test_case import LLMTestCase, SingleTurnParams
from dotenv import dotenv_values

from generate_golden_candidates import SolarSynthesizerModel
from movie_rag import NO_EVIDENCE, answer_movie_question


OUTPUTS = Path(__file__).resolve().parent / "outputs"
SEARCH_METRICS = {"Context Precision", "Context Recall", "Context Relevancy"}


def build_jev_judge():
    here = OUTPUTS.parent
    api_key = os.environ.get("TIMELY_API_KEY")
    for folder in (here.parents[2], here.parents[1], here.parent, here):
        env_path = folder / ".env"
        if env_path.is_file():
            api_key = dotenv_values(env_path).get("TIMELY_API_KEY") or api_key
    if not api_key:
        raise ValueError("TIMELY_API_KEY가 설정되어 있지 않습니다.")
    return TypeSafeModel(model="jev", api_key=api_key, base_url="https://api.timelyrouter.ai")


def build_metrics(judge, judge_mode="solar"):
    answer_fields = [
        SingleTurnParams.INPUT,
        SingleTurnParams.ACTUAL_OUTPUT,
        SingleTurnParams.EXPECTED_OUTPUT,
    ]
    if judge_mode == "jev":
        options = {"system_one_model": judge, "eval_mode": "system_one", "async_mode": False}
        correctness = JevEval(
            name="Answer Correctness",
            evaluation_params=answer_fields,
            system_one_model=judge,
            async_mode=False,
            questions=[
                Score(
                    question="How well does the actual answer match the expected facts for this question? Accept equivalent names, ignore citation numbers, and accept an appropriate refusal when expected.",
                    levels=[
                        "Incorrect, unsupported, or missing the answer.",
                        "Partially correct but omits key requested facts or adds significant errors.",
                        "Mostly correct with minor omissions or unsupported details.",
                        "Correct and complete with no unsupported factual additions.",
                    ],
                )
            ],
        )
    else:
        options = {"model": judge, "eval_mode": "llm", "async_mode": False}
        correctness = GEval(
            name="Answer Correctness",
            model=judge,
            async_mode=False,
            evaluation_params=answer_fields,
            evaluation_steps=[
                "Compare the factual content of the actual and expected answers in light of the question.",
                "Penalize missing requested facts, contradictions, and unsupported factual additions.",
                "Accept equivalent Korean or original-language names and ignore citation markers.",
                "For an expected refusal, reward a clear inability to answer without inventing facts.",
            ],
        )
    return {
        "Faithfulness": FaithfulnessMetric(**options),
        "Answer Relevancy": AnswerRelevancyMetric(**options),
        "Answer Correctness": correctness,
        "Context Precision": ContextualPrecisionMetric(**options),
        "Context Recall": ContextualRecallMetric(**options),
        "Context Relevancy": ContextualRelevancyMetric(**options),
    }


def summarize_metrics(rows, metric_names):
    summary = {}
    for name in metric_names:
        scores = [
            row["metrics"][name]["score"]
            for row in rows
            if name not in SEARCH_METRICS or not row["is_out_of_scope"]
        ]
        summary[name] = {
            "mean": mean(scores) if scores else None,
            "count": len(scores),
        }
    return summary


def attach_metric_results(cases, rows, metrics):
    if not cases:
        return
    result = evaluate(
        test_cases=cases,
        metrics=list(metrics.values()),
        async_config=AsyncConfig(run_async=False),
        cache_config=CacheConfig(write_cache=False),
        display_config=DisplayConfig(
            show_indicator=False, print_results=False, inspect_after_run=False
        ),
    )
    for row, test_result in zip(rows, result.test_results, strict=True):
        if test_result.input != row["input"]:
            raise RuntimeError("평가 결과의 질문이 골든셋 순서와 일치하지 않습니다.")
        if not test_result.metrics_data or len(test_result.metrics_data) != len(metrics):
            raise RuntimeError(f"{row['id']}에 평가 지표가 누락됐습니다.")
        row["metrics"] = {
            name: {"score": data.score, "reason": data.reason}
            for name, data in zip(metrics, test_result.metrics_data, strict=True)
        }


def evaluate_baseline(
    golden_path: Path, output_path: Path, limit: int | None = None, *, judge_mode="solar"
):
    if golden_path.resolve() == output_path.resolve():
        raise ValueError("골든셋과 결과 파일 경로는 달라야 합니다.")
    goldens = json.loads(golden_path.read_text(encoding="utf-8"))
    if not isinstance(goldens, list) or not goldens or (limit is not None and limit < 1):
        raise ValueError("골든셋에는 한 문항 이상이 있어야 하며 limit은 양수여야 합니다.")

    judge = build_jev_judge() if judge_mode == "jev" else SolarSynthesizerModel()
    metrics = build_metrics(judge, judge_mode)
    cases = []
    rows = []
    for golden in goldens[:limit]:
        question = golden["input"]
        expected = golden["expected_output"]
        actual, sources = answer_movie_question(question)
        retrieved = [
            {
                "number": number,
                "page_content": document.page_content,
                "metadata": document.metadata,
            }
            for number, document in sources
        ]
        cases.append(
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
        rows.append(
            {
                "id": golden["id"],
                "question_type": golden["question_type"],
                "input": question,
                "expected_output": expected,
                "actual_output": actual,
                "source_movies": golden["source_movies"],
                "retrieved_movies": retrieved,
                "is_out_of_scope": expected == NO_EVIDENCE,
            }
        )

    attach_metric_results(cases, rows, metrics)

    question_types = dict.fromkeys(row["question_type"] for row in rows)
    outside = [row for row in rows if row["is_out_of_scope"]]
    report = {
        "golden_path": str(golden_path),
        "judge": judge.get_model_name(),
        "judge_mode": judge_mode,
        "fallback_judge": "solar-mini-4-5" if judge_mode == "solar" else None,
        "limit": limit,
        "sample_count": len(rows),
        "metrics": summarize_metrics(rows, metrics),
        "metrics_by_question_type": {
            kind: summarize_metrics(
                [row for row in rows if row["question_type"] == kind], metrics
            )
            for kind in question_types
        },
        "out_of_scope_refusals": {
            "count": len(outside),
            "successful": sum(row["actual_output"] == NO_EVIDENCE for row in outside),
        },
        "items": rows,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = output_path.with_suffix(output_path.suffix + ".tmp")
    temporary_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    temporary_path.replace(output_path)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--golden", type=Path, default=OUTPUTS / "golden_set.json")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--judge", choices=("solar", "jev"), default="solar")
    parser.add_argument("--limit", type=int, help="동작 확인용 최대 문항 수")
    args = parser.parse_args()
    if not args.golden.is_file():
        parser.error(f"골든셋 파일을 찾을 수 없습니다: {args.golden}")
    suffix = "_smoke" if args.limit is not None else ""
    output = args.output or OUTPUTS / f"baseline_{args.judge}{suffix}.json"
    report = evaluate_baseline(args.golden, output, args.limit, judge_mode=args.judge)
    print(f"{report['sample_count']}문항 평가 완료: {output}")
