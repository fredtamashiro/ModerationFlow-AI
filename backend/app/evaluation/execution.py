"""Run one or more evaluation passes and retain provider failures."""

from __future__ import annotations

from pathlib import Path
from time import perf_counter
from typing import Any, Callable

from app.evaluation.dataset import load_dataset
from app.evaluation.metrics import summarize_multi_run_results, summarize_results
from app.evaluation.models import EvaluationExample, EvaluationResult, PredictionOutput
from app.evaluation.prediction import _ensure_llm_evaluation_available, _resolve_predictor
from app.moderation.persistence import guidelines


def run_evaluation(
    dataset_path: Path,
    mode: str = "heuristic",
    runs: int = 1,
) -> dict[str, Any]:
    if runs < 1:
        raise ValueError("runs must be >= 1")
    if mode in {
        "llm",
        "few-shot",
        "dynamic-few-shot",
        "dynamic-few-shot-base",
        "dynamic-few-shot-guided",
        "dynamic-few-shot-guardrailed",
    }:
        _ensure_llm_evaluation_available()
    examples = load_dataset(dataset_path)
    available_guidelines = guidelines.list_guidelines_for_analysis()
    predictor = _resolve_predictor(mode)
    if runs == 1:
        return _run_prediction_pass(
            examples,
            available_guidelines,
            predictor,
            mode=mode,
            dataset_name=dataset_path.stem,
        )

    run_summaries = [
        _run_prediction_pass(
            examples,
            available_guidelines,
            predictor,
            mode=mode,
            dataset_name=dataset_path.stem,
            run_label=f"run_{index}",
        )
        for index in range(1, runs + 1)
    ]
    return summarize_multi_run_results(run_summaries)


def _run_prediction_pass(
    examples: list[EvaluationExample],
    available_guidelines: list[dict],
    predictor: Callable[[EvaluationExample, list[dict], dict[str, Any]], PredictionOutput],
    *,
    mode: str,
    dataset_name: str,
    run_label: str | None = None,
) -> dict[str, Any]:
    results: list[EvaluationResult] = []

    for example in examples:
        started_at = perf_counter()
        try:
            prediction = predictor(
                example,
                available_guidelines,
                {
                    "dataset": dataset_name,
                    "mode": mode,
                    "example_id": example.id,
                    "run_label": run_label,
                },
            )
            latency_ms = max(0, round((perf_counter() - started_at) * 1000))
            results.append(
                EvaluationResult(
                    example=example,
                    success=True,
                    latency_ms=latency_ms,
                    predicted_action=prediction.predicted_action,
                    predicted_risk_level=prediction.predicted_risk_level,
                    predicted_category=prediction.predicted_category,
                    predicted_policy_rules=prediction.predicted_policy_rules,
                    selection_tags=prediction.selection_tags,
                    selected_feedback_example_ids=prediction.selected_feedback_example_ids,
                    selection_fallback_used=prediction.selection_fallback_used,
                    few_shot_examples_count=prediction.few_shot_examples_count,
                )
            )
        except Exception as error:
            latency_ms = max(0, round((perf_counter() - started_at) * 1000))
            results.append(
                EvaluationResult(
                    example=example,
                    success=False,
                    latency_ms=latency_ms,
                    predicted_action=None,
                    predicted_risk_level=None,
                    predicted_category=None,
                    predicted_policy_rules=[],
                    selection_tags=None,
                    selected_feedback_example_ids=None,
                    selection_fallback_used=None,
                    few_shot_examples_count=None,
                    error_message=str(error),
                )
            )

    return summarize_results(results)
