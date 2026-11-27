"""Known prediction strategies used only by evaluation."""

from __future__ import annotations

from typing import Any, Callable

from app.config import get_settings
from app.evaluation.models import EvaluationExample, PredictionOutput
from app.moderation.graph import moderation_graph
from app.moderation.llm.dynamic_few_shot import select_dynamic_few_shot_examples
from app.moderation.llm.analyzer import (
    analyze_comment_with_dynamic_few_shot_base_llm,
    analyze_comment_with_dynamic_few_shot_llm,
    analyze_comment_with_dynamic_few_shot_guardrailed_llm,
    analyze_comment_with_dynamic_few_shot_guided_llm,
    analyze_comment_with_few_shot_llm,
    analyze_comment_with_llm,
)


def build_initial_state(
    example: EvaluationExample, available_guidelines: list[dict]
) -> dict[str, Any]:
    return {
        "comment_id": example.id,
        "comment_content": example.comment,
        "author_name": "Evaluation Runner",
        "course_name": "Evaluation Dataset",
        "lesson_name": "Synthetic Case",
        "run_id": example.id,
        "available_guidelines": [
            {**guideline, "id": str(guideline["id"])} for guideline in available_guidelines
        ],
        "steps": [],
        "errors": [],
        "metadata": {
            "source": "evaluation",
            "notes": example.notes,
        },
    }


def _predict_with_heuristic(
    example: EvaluationExample,
    available_guidelines: list[dict],
    _: dict[str, Any],
) -> PredictionOutput:
    final_state = moderation_graph.invoke(
        build_initial_state(example, available_guidelines)
    )
    predicted_policy_rules = [
        reference["code"]
        for reference in final_state.get("policy_references", [])
        if isinstance(reference, dict) and reference.get("code")
    ]
    return PredictionOutput(
        predicted_action=final_state.get("recommended_action"),
        predicted_risk_level=final_state.get("risk_level"),
        predicted_category=final_state.get("category"),
        predicted_policy_rules=predicted_policy_rules,
    )


def _predict_with_llm(
    example: EvaluationExample,
    available_guidelines: list[dict],
    evaluation_context: dict[str, Any],
) -> PredictionOutput:
    response = analyze_comment_with_llm(
        example.comment,
        available_guidelines,
        trace_metadata={
            **evaluation_context,
            "comment": example.comment,
            "expected_category": example.expected_category,
            "expected_risk_level": example.expected_risk_level,
            "expected_action": example.expected_action,
            "expected_policy_rules": example.expected_policy_rules,
        },
    )
    return PredictionOutput(
        predicted_action=response.get("recommended_action"),
        predicted_risk_level=response.get("risk_level"),
        predicted_category=response.get("category"),
        predicted_policy_rules=[
            str(rule) for rule in response.get("policy_references", [])
        ],
    )


def _predict_with_few_shot_llm(
    example: EvaluationExample,
    available_guidelines: list[dict],
    evaluation_context: dict[str, Any],
) -> PredictionOutput:
    response = analyze_comment_with_few_shot_llm(
        example.comment,
        available_guidelines,
        trace_metadata={
            **evaluation_context,
            "comment": example.comment,
            "expected_category": example.expected_category,
            "expected_risk_level": example.expected_risk_level,
            "expected_action": example.expected_action,
            "expected_policy_rules": example.expected_policy_rules,
        },
    )
    return PredictionOutput(
        predicted_action=response.get("recommended_action"),
        predicted_risk_level=response.get("risk_level"),
        predicted_category=response.get("category"),
        predicted_policy_rules=[
            str(rule) for rule in response.get("policy_references", [])
        ],
    )


def _predict_with_dynamic_few_shot_llm(
    example: EvaluationExample,
    available_guidelines: list[dict],
    evaluation_context: dict[str, Any],
) -> PredictionOutput:
    return _predict_with_dynamic_few_shot_variant(
        example,
        available_guidelines,
        evaluation_context,
        analyzer=analyze_comment_with_dynamic_few_shot_llm,
    )


def _predict_with_dynamic_few_shot_base_llm(
    example: EvaluationExample,
    available_guidelines: list[dict],
    evaluation_context: dict[str, Any],
) -> PredictionOutput:
    return _predict_with_dynamic_few_shot_variant(
        example,
        available_guidelines,
        evaluation_context,
        analyzer=analyze_comment_with_dynamic_few_shot_base_llm,
    )


def _predict_with_dynamic_few_shot_guided_llm(
    example: EvaluationExample,
    available_guidelines: list[dict],
    evaluation_context: dict[str, Any],
) -> PredictionOutput:
    return _predict_with_dynamic_few_shot_variant(
        example,
        available_guidelines,
        evaluation_context,
        analyzer=analyze_comment_with_dynamic_few_shot_guided_llm,
    )


def _predict_with_dynamic_few_shot_guardrailed_llm(
    example: EvaluationExample,
    available_guidelines: list[dict],
    evaluation_context: dict[str, Any],
) -> PredictionOutput:
    return _predict_with_dynamic_few_shot_variant(
        example,
        available_guidelines,
        evaluation_context,
        analyzer=analyze_comment_with_dynamic_few_shot_guardrailed_llm,
    )


def _predict_with_dynamic_few_shot_variant(
    example: EvaluationExample,
    available_guidelines: list[dict],
    evaluation_context: dict[str, Any],
    *,
    analyzer: Callable[[str, list[dict], dict[str, Any] | None], dict],
) -> PredictionOutput:
    selection = select_dynamic_few_shot_examples(example.comment)
    response = analyzer(
        example.comment,
        available_guidelines,
        trace_metadata={
            **evaluation_context,
            "comment": example.comment,
            "expected_category": example.expected_category,
            "expected_risk_level": example.expected_risk_level,
            "expected_action": example.expected_action,
            "expected_policy_rules": example.expected_policy_rules,
        },
    )
    return PredictionOutput(
        predicted_action=response.get("recommended_action"),
        predicted_risk_level=response.get("risk_level"),
        predicted_category=response.get("category"),
        predicted_policy_rules=[
            str(rule) for rule in response.get("policy_references", [])
        ],
        selection_tags=selection.matched_tags,
        selected_feedback_example_ids=selection.selected_example_ids,
        selection_fallback_used=selection.used_fallback,
        few_shot_examples_count=len(selection.examples),
    )


PREDICTORS: dict[
    str, Callable[[EvaluationExample, list[dict], dict[str, Any]], PredictionOutput]
] = {
    "heuristic": _predict_with_heuristic,
    "llm": _predict_with_llm,
    "few-shot": _predict_with_few_shot_llm,
    "dynamic-few-shot": _predict_with_dynamic_few_shot_llm,
    "dynamic-few-shot-base": _predict_with_dynamic_few_shot_base_llm,
    "dynamic-few-shot-guided": _predict_with_dynamic_few_shot_guided_llm,
    "dynamic-few-shot-guardrailed": _predict_with_dynamic_few_shot_guardrailed_llm,
}


def _resolve_predictor(
    mode: str,
) -> Callable[[EvaluationExample, list[dict], dict[str, Any]], PredictionOutput]:
    try:
        return PREDICTORS[mode]
    except KeyError as error:
        raise ValueError(f"Unsupported evaluation mode: {mode}") from error


def _ensure_llm_evaluation_available() -> None:
    if not get_settings().openai_api_key:
        raise RuntimeError("OPENAI_API_KEY is required for LLM evaluation mode.")
