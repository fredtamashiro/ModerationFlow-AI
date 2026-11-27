from time import perf_counter
from typing import Any, Callable

from langgraph.graph import END, START, StateGraph

from app.moderation.graph.critic import confidence_gate, critic_agent
from app.moderation.graph.decision import decision_builder
from app.moderation.graph.guard import input_guard
from app.moderation.graph.paths import (
    ambiguous_deep_review,
    fallback_human_review,
    low_risk_path,
    spam_fast_path,
    toxic_fast_path,
)
from app.moderation.graph.retrieval import guideline_retriever
from app.moderation.graph.risk import risk_analyzer
from app.moderation.graph.routing import intent_router
from app.moderation.graph.state import ModerationGraphState, ModerationRoute
from app.observability.langfuse import finish, observe


def _observed_node(name: str, node: Callable[[ModerationGraphState], dict[str, Any]]):
    """Trace the node that actually runs after LangGraph's conditional routing."""

    def execute(state: ModerationGraphState) -> dict[str, Any]:
        started_at = perf_counter()
        with observe(f"moderation.graph.{name}") as span:
            try:
                update = node(state)
            except BaseException as error:
                finish(span, started_at, "failure", metadata={"error_category": type(error).__name__})
                raise
            # Only known operational fields are exported. State and step metadata
            # may contain comment content or free-form justification.
            safe_fields = (
                "route", "risk_level", "category", "recommended_action",
                "confidence", "critic_required", "critic_applied",
                "requires_human_review", "confidence_gate_decision", "input_valid",
            )
            safe = {key: update[key] for key in safe_fields
                    if isinstance(update.get(key), (str, int, float, bool))}
            if "retrieved_guidelines" in update:
                safe["retrieved_guidelines_count"] = len(update["retrieved_guidelines"])
            finish(span, started_at, "success", metadata=safe)
            return update

    return execute


def _route_after_input_guard(state: ModerationGraphState) -> str:
    return "intent_router" if state.get("input_valid") else "fallback_human_review"


def _route_after_intent(state: ModerationGraphState) -> ModerationRoute:
    return state.get("route", "fallback_human_review")


def _route_after_confidence_gate(state: ModerationGraphState) -> str:
    return state.get("confidence_gate_decision", "high_confidence")


def build_moderation_graph():
    workflow = StateGraph(ModerationGraphState)

    for name, node in (
        ("input_guard", input_guard),
        ("intent_router", intent_router),
        ("spam_fast_path", spam_fast_path),
        ("toxic_fast_path", toxic_fast_path),
        ("low_risk_path", low_risk_path),
        ("ambiguous_deep_review", ambiguous_deep_review),
        ("fallback_human_review", fallback_human_review),
        ("guideline_retriever", guideline_retriever),
        ("risk_analyzer", risk_analyzer),
        ("confidence_gate", confidence_gate),
        ("critic_agent", critic_agent),
        ("decision_builder", decision_builder),
    ):
        workflow.add_node(name, _observed_node(name, node))

    workflow.add_edge(START, "input_guard")
    workflow.add_conditional_edges(
        "input_guard",
        _route_after_input_guard,
        {
            "intent_router": "intent_router",
            "fallback_human_review": "fallback_human_review",
        },
    )
    workflow.add_conditional_edges(
        "intent_router",
        _route_after_intent,
        {
            "spam_fast_path": "spam_fast_path",
            "toxic_fast_path": "toxic_fast_path",
            "low_risk_path": "low_risk_path",
            "ambiguous_deep_review": "ambiguous_deep_review",
            "fallback_human_review": "fallback_human_review",
        },
    )

    for path_node in (
        "spam_fast_path",
        "toxic_fast_path",
        "low_risk_path",
        "ambiguous_deep_review",
        "fallback_human_review",
    ):
        workflow.add_edge(path_node, "guideline_retriever")

    workflow.add_edge("guideline_retriever", "risk_analyzer")
    workflow.add_edge("risk_analyzer", "confidence_gate")
    workflow.add_conditional_edges(
        "confidence_gate",
        _route_after_confidence_gate,
        {
            "high_confidence": "decision_builder",
            "needs_critic": "critic_agent",
        },
    )
    workflow.add_edge("critic_agent", "decision_builder")
    workflow.add_edge("decision_builder", END)
    return workflow.compile()


moderation_graph = build_moderation_graph()
