"""Public entry points for the six LLM evaluation strategies."""

from __future__ import annotations

from typing import Any

from app.moderation.llm.dynamic_few_shot import select_dynamic_few_shot_examples
from app.moderation.llm.few_shot import load_selected_few_shot_examples
from app.moderation.llm.prompt import build_few_shot_llm_prompt, build_llm_prompt
from app.moderation.llm.provider import invoke_structured_analysis
from app.moderation.llm.selection_guidance import build_dynamic_selection_guidance


def analyze_comment_with_llm(
    comment: str,
    available_guidelines: list[dict],
    trace_metadata: dict[str, Any] | None = None,
) -> dict:
    prompt = build_llm_prompt(comment, available_guidelines)
    return invoke_structured_analysis(
        comment=comment,
        available_guidelines=available_guidelines,
        prompt=prompt,
        trace_metadata=trace_metadata,
        strategy="baseline_llm",
        few_shot_examples_count=0,
    )


def analyze_comment_with_few_shot_llm(
    comment: str,
    available_guidelines: list[dict],
    trace_metadata: dict[str, Any] | None = None,
) -> dict:
    selected_examples = load_selected_few_shot_examples()
    prompt = build_few_shot_llm_prompt(
        comment,
        available_guidelines,
        selected_examples,
    )
    return invoke_structured_analysis(
        comment=comment,
        available_guidelines=available_guidelines,
        prompt=prompt,
        trace_metadata=trace_metadata,
        strategy="few_shot_llm",
        few_shot_examples_count=len(selected_examples),
    )


def analyze_comment_with_dynamic_few_shot_llm(
    comment: str,
    available_guidelines: list[dict],
    trace_metadata: dict[str, Any] | None = None,
) -> dict:
    return _analyze_comment_with_dynamic_few_shot_variant(
        comment=comment,
        available_guidelines=available_guidelines,
        trace_metadata=trace_metadata,
        include_selection_guidance=True,
        include_guardrail=True,
        strategy_label="dynamic_few_shot_llm",
    )


def analyze_comment_with_dynamic_few_shot_base_llm(
    comment: str,
    available_guidelines: list[dict],
    trace_metadata: dict[str, Any] | None = None,
) -> dict:
    return _analyze_comment_with_dynamic_few_shot_variant(
        comment=comment,
        available_guidelines=available_guidelines,
        trace_metadata=trace_metadata,
        include_selection_guidance=False,
        include_guardrail=False,
        strategy_label="dynamic_few_shot_base_llm",
    )


def analyze_comment_with_dynamic_few_shot_guided_llm(
    comment: str,
    available_guidelines: list[dict],
    trace_metadata: dict[str, Any] | None = None,
) -> dict:
    return _analyze_comment_with_dynamic_few_shot_variant(
        comment=comment,
        available_guidelines=available_guidelines,
        trace_metadata=trace_metadata,
        include_selection_guidance=True,
        include_guardrail=False,
        strategy_label="dynamic_few_shot_guided_llm",
    )


def analyze_comment_with_dynamic_few_shot_guardrailed_llm(
    comment: str,
    available_guidelines: list[dict],
    trace_metadata: dict[str, Any] | None = None,
) -> dict:
    return _analyze_comment_with_dynamic_few_shot_variant(
        comment=comment,
        available_guidelines=available_guidelines,
        trace_metadata=trace_metadata,
        include_selection_guidance=True,
        include_guardrail=True,
        strategy_label="dynamic_few_shot_guardrailed_llm",
    )


def _analyze_comment_with_dynamic_few_shot_variant(
    *,
    comment: str,
    available_guidelines: list[dict],
    trace_metadata: dict[str, Any] | None,
    include_selection_guidance: bool,
    include_guardrail: bool,
    strategy_label: str,
) -> dict:
    selection = select_dynamic_few_shot_examples(comment)
    selection_guidance = (
        build_dynamic_selection_guidance(
            comment=comment,
            matched_tags=selection.matched_tags,
        )
        if include_selection_guidance
        else []
    )
    prompt = build_few_shot_llm_prompt(
        comment,
        available_guidelines,
        selection.examples,
        selection_guidance=selection_guidance,
    )
    return invoke_structured_analysis(
        comment=comment,
        available_guidelines=available_guidelines,
        prompt=prompt,
        trace_metadata={
            **(trace_metadata or {}),
            "few_shot_selection_tags": selection.matched_tags,
            "few_shot_selection_fallback": selection.used_fallback,
            "selected_feedback_example_ids": selection.selected_example_ids,
            "dynamic_selection_guidance": selection_guidance,
            "dynamic_guardrail_enabled": include_guardrail,
        },
        strategy=strategy_label,
        few_shot_examples_count=len(selection.examples),
    )
