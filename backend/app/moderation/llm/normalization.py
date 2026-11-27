"""Normalize provider output, calibrate it, then validate the public schema."""

from __future__ import annotations

from typing import Any

from app.moderation.llm.calibration import (
    _apply_strategy_specific_calibration,
    _calibrate_policy_references,
)
from app.moderation.llm.schemas import LLMRiskAnalyzerResponse


def normalize_and_validate_response(
    payload: LLMRiskAnalyzerResponse | dict[str, Any],
    *,
    strategy: str,
    comment: str,
    trace_metadata: dict[str, Any],
) -> LLMRiskAnalyzerResponse:
    if isinstance(payload, LLMRiskAnalyzerResponse):
        raw_payload = payload.model_dump()
    else:
        raw_payload = dict(payload)

    category = str(raw_payload.get("category", "")).strip()
    risk_level = str(raw_payload.get("risk_level", "")).strip()
    recommended_action = str(raw_payload.get("recommended_action", "")).strip()
    justification = str(raw_payload.get("justification", "")).strip()

    raw_confidence = raw_payload.get("confidence", 0.0)
    try:
        confidence = float(raw_confidence)
    except (TypeError, ValueError) as error:
        raise ValueError("LLM response contains an invalid confidence value.") from error
    confidence = max(0.0, min(1.0, confidence))

    raw_policies = raw_payload.get("policy_references", [])
    if not isinstance(raw_policies, list):
        raise ValueError("LLM response contains invalid policy_references.")
    policy_references: list[str] = []
    for item in raw_policies:
        normalized = str(item).strip()
        if normalized and normalized not in policy_references:
            policy_references.append(normalized)

    policy_references, calibration_note = _calibrate_policy_references(
        category=category,
        policy_references=policy_references,
    )
    normalized_payload = {
        "category": category,
        "risk_level": risk_level,
        "recommended_action": recommended_action,
        "confidence": confidence,
        "policy_references": policy_references,
        "justification": justification,
    }
    normalized_payload, strategy_calibration_note = _apply_strategy_specific_calibration(
        normalized_payload,
        strategy=strategy,
        comment=comment,
        trace_metadata=trace_metadata,
    )
    justification = str(normalized_payload["justification"]).strip()
    if calibration_note:
        justification = f"{justification} [policy calibration: {calibration_note}]"
    if strategy_calibration_note:
        justification = f"{justification} [strategy calibration: {strategy_calibration_note}]"

    normalized_payload["justification"] = justification
    return LLMRiskAnalyzerResponse.model_validate(normalized_payload)


