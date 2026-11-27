from time import perf_counter
from typing import Any

from app.moderation.graph.common import _step
from app.moderation.graph.state import ModerationGraphState


def decision_builder(state: ModerationGraphState) -> dict[str, Any]:
    started_at = perf_counter()
    critic_applied = state.get("critic_applied", False)
    recommended_action = state.get("recommended_action", "needs_human_review")
    final_action = (
        state.get("critic_adjusted_action", recommended_action)
        if critic_applied
        else recommended_action
    )
    final_risk_level = (
        state.get("critic_adjusted_risk_level", state.get("risk_level", "unknown"))
        if critic_applied
        else state.get("risk_level", "unknown")
    )
    final_confidence = (
        state.get("critic_adjusted_confidence", state.get("confidence", 0.0))
        if critic_applied
        else state.get("confidence", 0.0)
    )
    final_justification = state.get("ai_justification", "")
    if critic_applied and state.get("critic_summary"):
        final_justification = (
            f"{final_justification} Critic: {state['critic_summary']}"
            if final_justification
            else state["critic_summary"]
        )
    return {
        "recommended_action": final_action,
        "risk_level": final_risk_level,
        "confidence": final_confidence,
        "ai_justification": final_justification,
        "critic_applied": critic_applied,
        "requires_human_review": True,
        "steps": [
            _step(
                "decision_builder",
                started_at,
                {
                    "recommended_action": final_action,
                    "risk_level": final_risk_level,
                    "confidence": final_confidence,
                    "requires_human_review": True,
                    "critic_applied": critic_applied,
                    "confidence_gate_decision": state.get("confidence_gate_decision"),
                    "critic_summary": state.get("critic_summary"),
                    "policy_codes": [
                        reference["code"]
                        for reference in state.get("policy_references", [])
                    ],
                },
            )
        ],
    }
