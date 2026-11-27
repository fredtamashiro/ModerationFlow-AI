"""Format stable text reports from evaluation summaries."""

from __future__ import annotations

from typing import Any

from app.evaluation.models import EvaluationResult


def format_report(summary: dict[str, Any]) -> str:
    if "runs" in summary and "aggregate" in summary:
        return format_multi_run_report(summary)

    lines = [
        "ModerationFlow AI Evaluation",
        "----------------------------",
        f"Total examples: {summary['total_examples']}",
        f"Successful runs: {summary['successful_runs']}",
        f"Failed runs: {summary['failed_runs']}",
        "",
        f"Accuracy action: {summary['accuracy_action']:.2f}%",
        f"Accuracy risk level: {summary['accuracy_risk_level']:.2f}%",
        f"Accuracy category: {summary['accuracy_category']:.2f}%",
        f"Policy match rate: {summary['policy_match_rate']:.2f}%",
        f"Average latency: {summary['average_latency_ms']}ms",
    ]

    failures: list[EvaluationResult] = summary["failures"]
    if failures:
        lines.extend(["", "Failures:"])
        for failure in failures:
            lines.append(
                f"- {failure.example.id} failed with error: {failure.error_message}"
            )

    divergences: list[EvaluationResult] = summary["divergences"]
    if divergences:
        lines.extend(["", "Divergences:"])
        for result in divergences:
            lines.append(
                f"- {result.example.id} expected action {result.example.expected_action}, "
                f"got {result.predicted_action}"
            )
            lines.append(
                f"  expected risk {result.example.expected_risk_level}, "
                f"got {result.predicted_risk_level}"
            )
            lines.append(
                f"  expected category {result.example.expected_category}, "
                f"got {result.predicted_category}"
            )
            lines.append(
                f"  expected policy rules {result.example.expected_policy_rules}, "
                f"got {result.predicted_policy_rules}"
            )
            lines.append(f"  comment: {result.example.comment}")

    error_analysis = summary.get("error_analysis")
    if error_analysis:
        lines.extend(_format_error_analysis(error_analysis))

    dynamic_selection_analysis = summary.get("dynamic_selection_analysis")
    if dynamic_selection_analysis:
        lines.extend(_format_dynamic_selection_analysis(dynamic_selection_analysis))

    return "\n".join(lines)


def format_multi_run_report(summary: dict[str, Any]) -> str:
    lines = [
        "ModerationFlow AI Evaluation",
        "----------------------------",
        f"Runs executed: {len(summary['runs'])}",
        "",
        "Per-run metrics:",
    ]

    for index, run_summary in enumerate(summary["runs"], start=1):
        lines.extend(
            [
                (
                    f"- run {index}: action={run_summary['accuracy_action']:.2f}% "
                    f"risk={run_summary['accuracy_risk_level']:.2f}% "
                    f"category={run_summary['accuracy_category']:.2f}% "
                    f"policy={run_summary['policy_match_rate']:.2f}% "
                    f"latency={run_summary['average_latency_ms']}ms "
                    f"failed={run_summary['failed_runs']}"
                )
            ]
        )

    aggregate = summary["aggregate"]
    lines.extend(
        [
            "",
            "Aggregate metrics:",
            (
                f"- accuracy_action mean={aggregate['accuracy_action']['mean']:.2f}% "
                f"stddev={aggregate['accuracy_action']['stddev']:.2f} "
                f"min={aggregate['accuracy_action']['min']:.2f}% "
                f"max={aggregate['accuracy_action']['max']:.2f}%"
            ),
            (
                f"- accuracy_risk_level mean={aggregate['accuracy_risk_level']['mean']:.2f}% "
                f"stddev={aggregate['accuracy_risk_level']['stddev']:.2f} "
                f"min={aggregate['accuracy_risk_level']['min']:.2f}% "
                f"max={aggregate['accuracy_risk_level']['max']:.2f}%"
            ),
            (
                f"- accuracy_category mean={aggregate['accuracy_category']['mean']:.2f}% "
                f"stddev={aggregate['accuracy_category']['stddev']:.2f} "
                f"min={aggregate['accuracy_category']['min']:.2f}% "
                f"max={aggregate['accuracy_category']['max']:.2f}%"
            ),
            (
                f"- policy_match_rate mean={aggregate['policy_match_rate']['mean']:.2f}% "
                f"stddev={aggregate['policy_match_rate']['stddev']:.2f} "
                f"min={aggregate['policy_match_rate']['min']:.2f}% "
                f"max={aggregate['policy_match_rate']['max']:.2f}%"
            ),
            (
                f"- average_latency_ms mean={aggregate['average_latency_ms']['mean']:.2f} "
                f"stddev={aggregate['average_latency_ms']['stddev']:.2f} "
                f"min={aggregate['average_latency_ms']['min']:.2f} "
                f"max={aggregate['average_latency_ms']['max']:.2f}"
            ),
            (
                f"- failed_runs mean={aggregate['failed_runs']['mean']:.2f} "
                f"stddev={aggregate['failed_runs']['stddev']:.2f} "
                f"min={aggregate['failed_runs']['min']:.2f} "
                f"max={aggregate['failed_runs']['max']:.2f}"
            ),
        ]
    )

    error_analysis = summary.get("error_analysis_last_run")
    if error_analysis:
        lines.extend(
            [
                "",
                (
                    "Error analysis (last run only): "
                    f"run {summary['error_analysis_last_run_index']}"
                ),
            ]
        )
        lines.extend(_format_error_analysis(error_analysis))
    dynamic_selection_analysis = summary.get("dynamic_selection_analysis_last_run")
    if dynamic_selection_analysis:
        lines.extend(
            [
                "",
                "Selection analysis shown for the last run only.",
            ]
        )
        lines.extend(_format_dynamic_selection_analysis(dynamic_selection_analysis))
    return "\n".join(lines)


def format_compare_report(compare_summary: dict[str, Any]) -> str:
    heuristic_report = format_report(compare_summary["heuristic"])
    llm_report = format_report(compare_summary["llm"])
    comparison = compare_summary["comparison"]
    lines = [
        "Heuristic results",
        "-----------------",
        *heuristic_report.splitlines()[2:],
        "",
        "LLM results",
        "-----------",
        *llm_report.splitlines()[2:],
        "",
        "Comparison",
        "----------",
        f"action_accuracy_delta: {comparison['action_accuracy_delta']:.2f}%",
        (
            "risk_level_accuracy_delta: "
            f"{comparison['risk_level_accuracy_delta']:.2f}%"
        ),
        f"category_accuracy_delta: {comparison['category_accuracy_delta']:.2f}%",
        f"policy_match_rate_delta: {comparison['policy_match_rate_delta']:.2f}%",
    ]
    return "\n".join(lines)


def format_compare_few_shot_report(compare_summary: dict[str, Any]) -> str:
    heuristic_report = format_report(compare_summary["heuristic"])
    llm_report = format_report(compare_summary["llm"])
    few_shot_report = format_report(compare_summary["few_shot"])
    comparison = compare_summary["comparison"]
    lines = [
        "Heuristic results",
        "-----------------",
        *heuristic_report.splitlines()[2:],
        "",
        "LLM results",
        "-----------",
        *llm_report.splitlines()[2:],
        "",
        "Few-shot LLM results",
        "--------------------",
        *few_shot_report.splitlines()[2:],
        "",
        "Comparison",
        "----------",
        "LLM vs heuristic:",
        (
            f"action_accuracy_delta: "
            f"{comparison['llm_vs_heuristic']['action_accuracy_delta']:.2f}%"
        ),
        (
            f"risk_level_accuracy_delta: "
            f"{comparison['llm_vs_heuristic']['risk_level_accuracy_delta']:.2f}%"
        ),
        (
            f"category_accuracy_delta: "
            f"{comparison['llm_vs_heuristic']['category_accuracy_delta']:.2f}%"
        ),
        (
            f"policy_match_rate_delta: "
            f"{comparison['llm_vs_heuristic']['policy_match_rate_delta']:.2f}%"
        ),
        "",
        "Few-shot vs heuristic:",
        (
            f"action_accuracy_delta: "
            f"{comparison['few_shot_vs_heuristic']['action_accuracy_delta']:.2f}%"
        ),
        (
            f"risk_level_accuracy_delta: "
            f"{comparison['few_shot_vs_heuristic']['risk_level_accuracy_delta']:.2f}%"
        ),
        (
            f"category_accuracy_delta: "
            f"{comparison['few_shot_vs_heuristic']['category_accuracy_delta']:.2f}%"
        ),
        (
            f"policy_match_rate_delta: "
            f"{comparison['few_shot_vs_heuristic']['policy_match_rate_delta']:.2f}%"
        ),
        "",
        "Few-shot vs baseline LLM:",
        (
            f"action_accuracy_delta: "
            f"{comparison['few_shot_vs_llm']['action_accuracy_delta']:.2f}%"
        ),
        (
            f"risk_level_accuracy_delta: "
            f"{comparison['few_shot_vs_llm']['risk_level_accuracy_delta']:.2f}%"
        ),
        (
            f"category_accuracy_delta: "
            f"{comparison['few_shot_vs_llm']['category_accuracy_delta']:.2f}%"
        ),
        (
            f"policy_match_rate_delta: "
            f"{comparison['few_shot_vs_llm']['policy_match_rate_delta']:.2f}%"
        ),
    ]
    return "\n".join(lines)


def format_compare_all_report(compare_summary: dict[str, Any]) -> str:
    heuristic_report = format_report(compare_summary["heuristic"])
    llm_report = format_report(compare_summary["llm"])
    few_shot_report = format_report(compare_summary["few_shot"])
    dynamic_few_shot_report = format_report(compare_summary["dynamic_few_shot"])
    comparison = compare_summary["comparison"]
    lines = [
        "Heuristic results",
        "-----------------",
        *heuristic_report.splitlines()[2:],
        "",
        "LLM results",
        "-----------",
        *llm_report.splitlines()[2:],
        "",
        "Few-shot LLM results",
        "--------------------",
        *few_shot_report.splitlines()[2:],
        "",
        "Dynamic few-shot LLM results",
        "----------------------------",
        *dynamic_few_shot_report.splitlines()[2:],
        "",
        "Comparison",
        "----------",
        "LLM vs heuristic:",
    ]
    lines.extend(_format_comparison_delta_block(comparison["llm_vs_heuristic"]))
    lines.extend(
        [
            "",
            "Few-shot vs heuristic:",
        ]
    )
    lines.extend(_format_comparison_delta_block(comparison["few_shot_vs_heuristic"]))
    lines.extend(
        [
            "",
            "Dynamic few-shot vs heuristic:",
        ]
    )
    lines.extend(
        _format_comparison_delta_block(comparison["dynamic_few_shot_vs_heuristic"])
    )
    lines.extend(
        [
            "",
            "Dynamic few-shot vs baseline LLM:",
        ]
    )
    lines.extend(_format_comparison_delta_block(comparison["dynamic_few_shot_vs_llm"]))
    lines.extend(
        [
            "",
            "Dynamic few-shot vs static few-shot:",
        ]
    )
    lines.extend(
        _format_comparison_delta_block(comparison["dynamic_few_shot_vs_few_shot"])
    )
    return "\n".join(lines)


def format_compare_ablation_report(compare_summary: dict[str, Any]) -> str:
    llm_report = format_report(compare_summary["llm"])
    dynamic_few_shot_base_report = format_report(compare_summary["dynamic_few_shot_base"])
    dynamic_few_shot_guided_report = format_report(compare_summary["dynamic_few_shot_guided"])
    dynamic_few_shot_guardrailed_report = format_report(
        compare_summary["dynamic_few_shot_guardrailed"]
    )
    comparison = compare_summary["comparison"]
    lines = [
        "Baseline LLM results",
        "--------------------",
        *llm_report.splitlines()[2:],
        "",
        "Dynamic few-shot base results",
        "-----------------------------",
        *dynamic_few_shot_base_report.splitlines()[2:],
        "",
        "Dynamic few-shot guided results",
        "-------------------------------",
        *dynamic_few_shot_guided_report.splitlines()[2:],
        "",
        "Dynamic few-shot guardrailed results",
        "------------------------------------",
        *dynamic_few_shot_guardrailed_report.splitlines()[2:],
        "",
        "Comparison",
        "----------",
        "Base vs baseline LLM:",
    ]
    lines.extend(_format_comparison_delta_block(comparison["base_vs_llm"]))
    lines.extend(
        [
            "",
            "Guided vs base:",
        ]
    )
    lines.extend(_format_comparison_delta_block(comparison["guided_vs_base"]))
    lines.extend(
        [
            "",
            "Guardrailed vs guided:",
        ]
    )
    lines.extend(_format_comparison_delta_block(comparison["guardrailed_vs_guided"]))
    lines.extend(
        [
            "",
            "Guardrailed vs baseline LLM:",
        ]
    )
    lines.extend(_format_comparison_delta_block(comparison["guardrailed_vs_llm"]))
    return "\n".join(lines)


def _format_comparison_delta_block(comparison: dict[str, float]) -> list[str]:
    return [
        f"action_accuracy_delta: {comparison['action_accuracy_delta']:.2f}%",
        f"risk_level_accuracy_delta: {comparison['risk_level_accuracy_delta']:.2f}%",
        f"category_accuracy_delta: {comparison['category_accuracy_delta']:.2f}%",
        f"policy_match_rate_delta: {comparison['policy_match_rate_delta']:.2f}%",
    ]


def _format_error_analysis(error_analysis: dict[str, Any]) -> list[str]:
    lines: list[str] = ["", "Error analysis:"]
    lines.extend(
        _format_named_confusions(
            title="Category confusion",
            items=error_analysis.get("category_confusions", []),
            left_key="expected_category",
            right_key="predicted_category",
        )
    )
    lines.extend(
        _format_named_confusions(
            title="Action confusion",
            items=error_analysis.get("action_confusions", []),
            left_key="expected_action",
            right_key="predicted_action",
        )
    )
    lines.extend(
        _format_named_confusions(
            title="Risk confusion",
            items=error_analysis.get("risk_confusions", []),
            left_key="expected_risk",
            right_key="predicted_risk",
        )
    )
    lines.extend(_format_policy_confusions(error_analysis.get("policy_confusions", [])))
    lines.extend(_format_top_summary(error_analysis.get("top_summary", {})))
    return lines


def _format_named_confusions(
    *,
    title: str,
    items: list[dict[str, Any]],
    left_key: str,
    right_key: str,
) -> list[str]:
    lines = [title + ":"]
    if not items:
        lines.append("- none")
        return lines

    for item in items:
        lines.append(
            f"- {item[left_key]} -> {item[right_key]}: {item['count']}"
        )
    return lines


def _format_policy_confusions(items: list[dict[str, Any]]) -> list[str]:
    lines = ["Policy divergences:"]
    if not items:
        lines.append("- none")
        return lines

    for item in items:
        lines.append(
            f"- expected {item['expected_policy_rules']} -> predicted "
            f"{item['predicted_policy_rules']}: {item['count']}"
        )
    return lines


def _format_top_summary(top_summary: dict[str, Any]) -> list[str]:
    lines = ["Pattern summary:"]
    lines.extend(
        _format_top_named_entries(
            title="Top category mismatches",
            items=top_summary.get("top_category_mismatches", []),
            left_key="expected_category",
            right_key="predicted_category",
        )
    )
    lines.extend(
        _format_top_named_entries(
            title="Top action mismatches",
            items=top_summary.get("top_action_mismatches", []),
            left_key="expected_action",
            right_key="predicted_action",
        )
    )
    lines.extend(
        _format_top_named_entries(
            title="Top risk mismatches",
            items=top_summary.get("top_risk_mismatches", []),
            left_key="expected_risk",
            right_key="predicted_risk",
        )
    )
    lines.extend(
        _format_top_policy_entries(
            title="Top policy mismatches",
            items=top_summary.get("top_policy_mismatches", []),
        )
    )
    return lines


def _format_top_named_entries(
    *,
    title: str,
    items: list[dict[str, Any]],
    left_key: str,
    right_key: str,
) -> list[str]:
    if not items:
        return [f"- {title}: none"]
    return [
        f"- {title}: "
        + "; ".join(
            f"{item[left_key]} -> {item[right_key]} ({item['count']})"
            for item in items
        )
    ]


def _format_top_policy_entries(
    *,
    title: str,
    items: list[dict[str, Any]],
) -> list[str]:
    if not items:
        return [f"- {title}: none"]
    return [
        f"- {title}: "
        + "; ".join(
            f"{item['expected_policy_rules']} -> {item['predicted_policy_rules']} "
            f"({item['count']})"
            for item in items
        )
    ]


def _format_dynamic_selection_analysis(
    selection_analysis: dict[str, Any],
) -> list[str]:
    lines = ["", "Dynamic few-shot selection analysis:"]
    lines.extend(
        _format_selection_frequency(
            "Selection tag frequency:",
            selection_analysis.get("tag_frequency", []),
            value_key="tag",
        )
    )
    lines.extend(
        _format_selection_frequency(
            "Selected feedback examples:",
            selection_analysis.get("selected_feedback_examples", []),
            value_key="example_id",
        )
    )

    fallback_usage = selection_analysis.get("fallback_usage", {})
    lines.extend(
        [
            "Fallback usage:",
            f"- used: {fallback_usage.get('used', 0)}",
            f"- not used: {fallback_usage.get('not_used', 0)}",
        ]
    )

    lines.append("Metrics by selection tag:")
    metrics_by_tag = selection_analysis.get("metrics_by_tag", [])
    if not metrics_by_tag:
        lines.append("- none")
    else:
        for item in metrics_by_tag:
            lines.append(
                "- "
                + f"{item['tag']} | total: {item['total_examples']} | "
                + f"action: {item['accuracy_action']:.2f}% | "
                + f"risk: {item['accuracy_risk_level']:.2f}% | "
                + f"category: {item['accuracy_category']:.2f}% | "
                + f"policy: {item['policy_match_rate']:.2f}%"
            )

    lines.append("Tag divergences:")
    divergences_by_tag = selection_analysis.get("divergences_by_tag", [])
    if not divergences_by_tag:
        lines.append("- none")
    else:
        for item in divergences_by_tag:
            lines.append(f"- {item['tag']}:")
            for divergence in item.get("items", []):
                lines.append(f"  - {divergence['label']}: {divergence['count']}")

    summary = selection_analysis.get("summary", {})
    lines.extend(
        [
            "Dynamic few-shot selection summary:",
            f"- Most used tag: {summary.get('most_used_tag') or 'n/a'}",
            (
                "- Most used feedback example: "
                + f"{summary.get('most_used_feedback_example') or 'n/a'}"
            ),
            f"- Fallback rate: {summary.get('fallback_rate', 0.0):.2f}%",
            (
                "- Tag with lowest action accuracy: "
                + f"{summary.get('lowest_action_accuracy_tag') or 'n/a'}"
            ),
            (
                "- Tag with lowest category accuracy: "
                + f"{summary.get('lowest_category_accuracy_tag') or 'n/a'}"
            ),
        ]
    )
    return lines


def _format_selection_frequency(
    title: str,
    items: list[dict[str, Any]],
    *,
    value_key: str,
) -> list[str]:
    lines = [title]
    if not items:
        lines.append("- none")
        return lines

    for item in items:
        lines.append(f"- {item[value_key]}: {item['count']}")
    return lines
