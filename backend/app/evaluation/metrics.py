"""Aggregate evaluation results, confusion counts, and selection statistics."""

from __future__ import annotations

from collections import Counter
from statistics import pstdev
from typing import Any

from app.evaluation.models import EvaluationResult


def _build_error_analysis(results: list[EvaluationResult]) -> dict[str, Any]:
    successful_results = [result for result in results if result.success]

    category_confusions = Counter(
        (result.example.expected_category, result.predicted_category)
        for result in successful_results
        if result.predicted_category != result.example.expected_category
    )
    action_confusions = Counter(
        (result.example.expected_action, result.predicted_action)
        for result in successful_results
        if result.predicted_action != result.example.expected_action
    )
    risk_confusions = Counter(
        (result.example.expected_risk_level, result.predicted_risk_level)
        for result in successful_results
        if result.predicted_risk_level != result.example.expected_risk_level
    )
    policy_confusions = Counter(
        (
            tuple(result.example.expected_policy_rules),
            tuple(result.predicted_policy_rules),
        )
        for result in successful_results
        if result.example.expected_policy_rules != result.predicted_policy_rules
    )

    category_items = _counter_to_named_pairs(
        category_confusions,
        left_key="expected_category",
        right_key="predicted_category",
    )
    action_items = _counter_to_named_pairs(
        action_confusions,
        left_key="expected_action",
        right_key="predicted_action",
    )
    risk_items = _counter_to_named_pairs(
        risk_confusions,
        left_key="expected_risk",
        right_key="predicted_risk",
    )
    policy_items = _counter_to_policy_pairs(policy_confusions)

    return {
        "category_confusions": category_items,
        "action_confusions": action_items,
        "risk_confusions": risk_items,
        "policy_confusions": policy_items,
        "top_summary": {
            "top_category_mismatches": category_items[:3],
            "top_action_mismatches": action_items[:3],
            "top_risk_mismatches": risk_items[:3],
            "top_policy_mismatches": policy_items[:3],
        },
    }


def _counter_to_named_pairs(
    counter: Counter[tuple[str, str | None]],
    *,
    left_key: str,
    right_key: str,
) -> list[dict[str, Any]]:
    return [
        {
            left_key: left,
            right_key: right if right is not None else "None",
            "count": count,
        }
        for (left, right), count in counter.most_common()
    ]


def _counter_to_policy_pairs(
    counter: Counter[tuple[tuple[str, ...], tuple[str, ...]]],
) -> list[dict[str, Any]]:
    return [
        {
            "expected_policy_rules": list(expected),
            "predicted_policy_rules": list(predicted),
            "count": count,
        }
        for (expected, predicted), count in counter.most_common()
    ]


def summarize_multi_run_results(run_summaries: list[dict[str, Any]]) -> dict[str, Any]:
    if not run_summaries:
        raise ValueError("At least one run summary is required.")

    metric_names = (
        "accuracy_action",
        "accuracy_risk_level",
        "accuracy_category",
        "policy_match_rate",
        "average_latency_ms",
        "failed_runs",
    )
    aggregate: dict[str, Any] = {}
    for metric_name in metric_names:
        values = [float(summary[metric_name]) for summary in run_summaries]
        aggregate[metric_name] = {
            "mean": round(sum(values) / len(values), 2),
            "stddev": round(pstdev(values), 2),
            "min": round(min(values), 2),
            "max": round(max(values), 2),
        }

    return {
        "runs": run_summaries,
        "aggregate": aggregate,
        "error_analysis_last_run": run_summaries[-1].get("error_analysis", {}),
        "error_analysis_last_run_index": len(run_summaries),
        "dynamic_selection_analysis_last_run": run_summaries[-1].get(
            "dynamic_selection_analysis"
        ),
    }


def summarize_results(results: list[EvaluationResult]) -> dict[str, Any]:
    total_examples = len(results)
    successful_results = [result for result in results if result.success]
    failed_results = [result for result in results if not result.success]

    action_matches = sum(
        1
        for result in successful_results
        if result.predicted_action == result.example.expected_action
    )
    risk_matches = sum(
        1
        for result in successful_results
        if result.predicted_risk_level == result.example.expected_risk_level
    )
    category_matches = sum(
        1
        for result in successful_results
        if result.predicted_category == result.example.expected_category
    )
    policy_matches = sum(
        1
        for result in successful_results
        if set(result.predicted_policy_rules).intersection(
            result.example.expected_policy_rules
        )
    )

    successful_count = len(successful_results)
    average_latency_ms = (
        round(sum(result.latency_ms for result in successful_results) / successful_count)
        if successful_count
        else 0
    )

    divergences = [
        result
        for result in successful_results
        if (
            result.predicted_action != result.example.expected_action
            or result.predicted_risk_level != result.example.expected_risk_level
            or result.predicted_category != result.example.expected_category
            or not set(result.predicted_policy_rules).intersection(
                result.example.expected_policy_rules
            )
        )
    ]

    return {
        "total_examples": total_examples,
        "successful_runs": successful_count,
        "failed_runs": len(failed_results),
        "accuracy_action": _percentage(action_matches, successful_count),
        "accuracy_risk_level": _percentage(risk_matches, successful_count),
        "accuracy_category": _percentage(category_matches, successful_count),
        "policy_match_rate": _percentage(policy_matches, successful_count),
        "average_latency_ms": average_latency_ms,
        "divergences": divergences[:20],
        "failures": failed_results[:20],
        "error_analysis": _build_error_analysis(results),
        "dynamic_selection_analysis": _build_dynamic_selection_analysis(results),
    }


def _build_dynamic_selection_analysis(
    results: list[EvaluationResult],
) -> dict[str, Any] | None:
    dynamic_results = [
        result for result in results if result.selection_tags is not None
    ]
    if not dynamic_results:
        return None

    successful_dynamic_results = [
        result for result in dynamic_results if result.success
    ]
    tag_frequency: Counter[str] = Counter()
    selected_example_frequency: Counter[str] = Counter()
    fallback_used = 0

    for result in dynamic_results:
        for tag in result.selection_tags or []:
            tag_frequency[tag] += 1
        if result.selection_fallback_used:
            tag_frequency["fallback"] += 1
            fallback_used += 1
        for example_id in result.selected_feedback_example_ids or []:
            selected_example_frequency[example_id] += 1

    metrics_by_tag: list[dict[str, Any]] = []
    divergences_by_tag: list[dict[str, Any]] = []
    observed_tags = sorted(
        tag for tag in tag_frequency if tag != "fallback"
    )

    for tag in observed_tags:
        tagged_results = [
            result
            for result in successful_dynamic_results
            if tag in (result.selection_tags or [])
        ]
        if not tagged_results:
            continue

        action_matches = sum(
            1
            for result in tagged_results
            if result.predicted_action == result.example.expected_action
        )
        risk_matches = sum(
            1
            for result in tagged_results
            if result.predicted_risk_level == result.example.expected_risk_level
        )
        category_matches = sum(
            1
            for result in tagged_results
            if result.predicted_category == result.example.expected_category
        )
        policy_matches = sum(
            1
            for result in tagged_results
            if set(result.predicted_policy_rules).intersection(
                result.example.expected_policy_rules
            )
        )
        metrics_by_tag.append(
            {
                "tag": tag,
                "total_examples": len(tagged_results),
                "accuracy_action": _percentage(action_matches, len(tagged_results)),
                "accuracy_risk_level": _percentage(risk_matches, len(tagged_results)),
                "accuracy_category": _percentage(category_matches, len(tagged_results)),
                "policy_match_rate": _percentage(policy_matches, len(tagged_results)),
            }
        )

        divergence_counter: Counter[str] = Counter()
        for result in tagged_results:
            if result.predicted_action != result.example.expected_action:
                divergence_counter[
                    f"action {result.example.expected_action} -> {result.predicted_action}"
                ] += 1
            if result.predicted_risk_level != result.example.expected_risk_level:
                divergence_counter[
                    f"risk {result.example.expected_risk_level} -> {result.predicted_risk_level}"
                ] += 1
            if result.predicted_category != result.example.expected_category:
                divergence_counter[
                    f"category {result.example.expected_category} -> {result.predicted_category}"
                ] += 1
            if not set(result.predicted_policy_rules).intersection(
                result.example.expected_policy_rules
            ):
                divergence_counter[
                    "policy "
                    + f"{result.example.expected_policy_rules} -> "
                    + f"{result.predicted_policy_rules}"
                ] += 1

        if divergence_counter:
            divergences_by_tag.append(
                {
                    "tag": tag,
                    "items": [
                        {"label": label, "count": count}
                        for label, count in divergence_counter.most_common()
                    ],
                }
            )

    total_dynamic_examples = len(dynamic_results)
    most_used_tag = _pick_most_common(tag_frequency, exclude_keys={"fallback"})
    most_used_feedback_example = _pick_most_common(selected_example_frequency)
    lowest_action_tag = _pick_lowest_accuracy_tag(
        metrics_by_tag,
        metric_name="accuracy_action",
    )
    lowest_category_tag = _pick_lowest_accuracy_tag(
        metrics_by_tag,
        metric_name="accuracy_category",
    )

    return {
        "tag_frequency": [
            {"tag": tag, "count": count}
            for tag, count in tag_frequency.most_common()
        ],
        "selected_feedback_examples": [
            {"example_id": example_id, "count": count}
            for example_id, count in selected_example_frequency.most_common()
        ],
        "fallback_usage": {
            "used": fallback_used,
            "not_used": total_dynamic_examples - fallback_used,
        },
        "metrics_by_tag": sorted(
            metrics_by_tag,
            key=lambda item: (-item["total_examples"], item["tag"]),
        ),
        "divergences_by_tag": divergences_by_tag,
        "summary": {
            "most_used_tag": most_used_tag,
            "most_used_feedback_example": most_used_feedback_example,
            "fallback_rate": _percentage(fallback_used, total_dynamic_examples),
            "lowest_action_accuracy_tag": lowest_action_tag,
            "lowest_category_accuracy_tag": lowest_category_tag,
        },
    }


def _pick_most_common(
    counter: Counter[str],
    *,
    exclude_keys: set[str] | None = None,
) -> str | None:
    exclude_keys = exclude_keys or set()
    filtered_items = [
        (key, count) for key, count in counter.items() if key not in exclude_keys
    ]
    if not filtered_items:
        return None
    filtered_items.sort(key=lambda item: (-item[1], item[0]))
    return filtered_items[0][0]


def _pick_lowest_accuracy_tag(
    metrics_by_tag: list[dict[str, Any]],
    *,
    metric_name: str,
) -> str | None:
    if not metrics_by_tag:
        return None
    ordered = sorted(
        metrics_by_tag,
        key=lambda item: (item[metric_name], -item["total_examples"], item["tag"]),
    )
    return ordered[0]["tag"]


def _percentage(matches: int, total: int) -> float:
    if total == 0:
        return 0.0
    return round((matches / total) * 100, 2)
