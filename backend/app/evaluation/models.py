"""Shared data shapes for evaluation inputs, predictions, and results."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class EvaluationExample:
    id: str
    comment: str
    expected_category: str
    expected_risk_level: str
    expected_action: str
    expected_policy_rules: list[str]
    notes: str | None = None


@dataclass
class EvaluationResult:
    example: EvaluationExample
    success: bool
    latency_ms: int
    predicted_action: str | None
    predicted_risk_level: str | None
    predicted_category: str | None
    predicted_policy_rules: list[str]
    selection_tags: list[str] | None = None
    selected_feedback_example_ids: list[str] | None = None
    selection_fallback_used: bool | None = None
    few_shot_examples_count: int | None = None
    error_message: str | None = None


@dataclass
class PredictionOutput:
    predicted_action: str | None
    predicted_risk_level: str | None
    predicted_category: str | None
    predicted_policy_rules: list[str]
    selection_tags: list[str] | None = None
    selected_feedback_example_ids: list[str] | None = None
    selection_fallback_used: bool | None = None
    few_shot_examples_count: int | None = None
