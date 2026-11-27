"""Orchestrate the supported pairwise evaluation comparisons."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.evaluation.execution import run_evaluation
from app.evaluation.prediction import _ensure_llm_evaluation_available


def run_compare_evaluation(dataset_path: Path, runs: int = 1) -> dict[str, Any]:
    if runs != 1:
        raise ValueError("runs > 1 is not supported for compare mode.")
    _ensure_llm_evaluation_available()
    heuristic_summary = run_evaluation(dataset_path, mode="heuristic")
    llm_summary = run_evaluation(dataset_path, mode="llm")
    return {
        "heuristic": heuristic_summary,
        "llm": llm_summary,
        "comparison": {
            "action_accuracy_delta": round(
                llm_summary["accuracy_action"] - heuristic_summary["accuracy_action"],
                2,
            ),
            "risk_level_accuracy_delta": round(
                llm_summary["accuracy_risk_level"]
                - heuristic_summary["accuracy_risk_level"],
                2,
            ),
            "category_accuracy_delta": round(
                llm_summary["accuracy_category"]
                - heuristic_summary["accuracy_category"],
                2,
            ),
            "policy_match_rate_delta": round(
                llm_summary["policy_match_rate"]
                - heuristic_summary["policy_match_rate"],
                2,
            ),
        },
    }


def run_compare_few_shot_evaluation(dataset_path: Path, runs: int = 1) -> dict[str, Any]:
    if runs != 1:
        raise ValueError("runs > 1 is not supported for compare-few-shot mode.")
    _ensure_llm_evaluation_available()
    heuristic_summary = run_evaluation(dataset_path, mode="heuristic")
    llm_summary = run_evaluation(dataset_path, mode="llm")
    few_shot_summary = run_evaluation(dataset_path, mode="few-shot")
    return {
        "heuristic": heuristic_summary,
        "llm": llm_summary,
        "few_shot": few_shot_summary,
        "comparison": {
            "llm_vs_heuristic": {
                "action_accuracy_delta": round(
                    llm_summary["accuracy_action"] - heuristic_summary["accuracy_action"],
                    2,
                ),
                "risk_level_accuracy_delta": round(
                    llm_summary["accuracy_risk_level"]
                    - heuristic_summary["accuracy_risk_level"],
                    2,
                ),
                "category_accuracy_delta": round(
                    llm_summary["accuracy_category"]
                    - heuristic_summary["accuracy_category"],
                    2,
                ),
                "policy_match_rate_delta": round(
                    llm_summary["policy_match_rate"]
                    - heuristic_summary["policy_match_rate"],
                    2,
                ),
            },
            "few_shot_vs_heuristic": {
                "action_accuracy_delta": round(
                    few_shot_summary["accuracy_action"] - heuristic_summary["accuracy_action"],
                    2,
                ),
                "risk_level_accuracy_delta": round(
                    few_shot_summary["accuracy_risk_level"]
                    - heuristic_summary["accuracy_risk_level"],
                    2,
                ),
                "category_accuracy_delta": round(
                    few_shot_summary["accuracy_category"]
                    - heuristic_summary["accuracy_category"],
                    2,
                ),
                "policy_match_rate_delta": round(
                    few_shot_summary["policy_match_rate"]
                    - heuristic_summary["policy_match_rate"],
                    2,
                ),
            },
            "few_shot_vs_llm": {
                "action_accuracy_delta": round(
                    few_shot_summary["accuracy_action"] - llm_summary["accuracy_action"],
                    2,
                ),
                "risk_level_accuracy_delta": round(
                    few_shot_summary["accuracy_risk_level"]
                    - llm_summary["accuracy_risk_level"],
                    2,
                ),
                "category_accuracy_delta": round(
                    few_shot_summary["accuracy_category"]
                    - llm_summary["accuracy_category"],
                    2,
                ),
                "policy_match_rate_delta": round(
                    few_shot_summary["policy_match_rate"]
                    - llm_summary["policy_match_rate"],
                    2,
                ),
            },
        },
    }


def run_compare_all_evaluation(dataset_path: Path, runs: int = 1) -> dict[str, Any]:
    if runs != 1:
        raise ValueError("runs > 1 is not supported for compare-all mode.")
    _ensure_llm_evaluation_available()
    heuristic_summary = run_evaluation(dataset_path, mode="heuristic")
    llm_summary = run_evaluation(dataset_path, mode="llm")
    few_shot_summary = run_evaluation(dataset_path, mode="few-shot")
    dynamic_few_shot_summary = run_evaluation(dataset_path, mode="dynamic-few-shot")
    return {
        "heuristic": heuristic_summary,
        "llm": llm_summary,
        "few_shot": few_shot_summary,
        "dynamic_few_shot": dynamic_few_shot_summary,
        "comparison": {
            "llm_vs_heuristic": _build_comparison_delta(
                heuristic_summary,
                llm_summary,
            ),
            "few_shot_vs_heuristic": _build_comparison_delta(
                heuristic_summary,
                few_shot_summary,
            ),
            "dynamic_few_shot_vs_heuristic": _build_comparison_delta(
                heuristic_summary,
                dynamic_few_shot_summary,
            ),
            "dynamic_few_shot_vs_llm": _build_comparison_delta(
                llm_summary,
                dynamic_few_shot_summary,
            ),
            "dynamic_few_shot_vs_few_shot": _build_comparison_delta(
                few_shot_summary,
                dynamic_few_shot_summary,
            ),
        },
    }


def run_compare_ablation_evaluation(dataset_path: Path, runs: int = 1) -> dict[str, Any]:
    if runs != 1:
        raise ValueError("runs > 1 is not supported for compare-ablation mode.")
    _ensure_llm_evaluation_available()
    llm_summary = run_evaluation(dataset_path, mode="llm")
    dynamic_few_shot_base_summary = run_evaluation(
        dataset_path,
        mode="dynamic-few-shot-base",
    )
    dynamic_few_shot_guided_summary = run_evaluation(
        dataset_path,
        mode="dynamic-few-shot-guided",
    )
    dynamic_few_shot_guardrailed_summary = run_evaluation(
        dataset_path,
        mode="dynamic-few-shot-guardrailed",
    )
    return {
        "llm": llm_summary,
        "dynamic_few_shot_base": dynamic_few_shot_base_summary,
        "dynamic_few_shot_guided": dynamic_few_shot_guided_summary,
        "dynamic_few_shot_guardrailed": dynamic_few_shot_guardrailed_summary,
        "comparison": {
            "base_vs_llm": _build_comparison_delta(
                llm_summary,
                dynamic_few_shot_base_summary,
            ),
            "guided_vs_base": _build_comparison_delta(
                dynamic_few_shot_base_summary,
                dynamic_few_shot_guided_summary,
            ),
            "guardrailed_vs_guided": _build_comparison_delta(
                dynamic_few_shot_guided_summary,
                dynamic_few_shot_guardrailed_summary,
            ),
            "guardrailed_vs_llm": _build_comparison_delta(
                llm_summary,
                dynamic_few_shot_guardrailed_summary,
            ),
        },
    }


def _build_comparison_delta(
    left_summary: dict[str, Any],
    right_summary: dict[str, Any],
) -> dict[str, float]:
    return {
        "action_accuracy_delta": round(
            right_summary["accuracy_action"] - left_summary["accuracy_action"],
            2,
        ),
        "risk_level_accuracy_delta": round(
            right_summary["accuracy_risk_level"]
            - left_summary["accuracy_risk_level"],
            2,
        ),
        "category_accuracy_delta": round(
            right_summary["accuracy_category"] - left_summary["accuracy_category"],
            2,
        ),
        "policy_match_rate_delta": round(
            right_summary["policy_match_rate"] - left_summary["policy_match_rate"],
            2,
        ),
    }
