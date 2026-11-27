"""Single structured LLM invocation and experiment telemetry."""

from __future__ import annotations

from time import perf_counter
from typing import Any

from langchain_openai import ChatOpenAI

from app.config import get_settings
from app.moderation.llm.normalization import normalize_and_validate_response
from app.moderation.llm.prompt import PROMPT_VERSION, SYSTEM_PROMPT
from app.moderation.llm.schemas import LLMRiskAnalyzerResponse
from app.observability import finalize_langsmith_run, start_langsmith_run
from app.observability.langfuse import finish as finish_langfuse
from app.observability.langfuse import observe, provider_usage


def invoke_structured_analysis(
    *,
    comment: str,
    available_guidelines: list[dict],
    prompt: str,
    trace_metadata: dict[str, Any] | None,
    strategy: str,
    few_shot_examples_count: int,
) -> dict:
    settings = get_settings()
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY is required for LLM evaluation mode.")

    started_at = perf_counter()
    metadata = {
        **(trace_metadata or {}),
        "strategy": strategy,
        "few_shot_examples_count": few_shot_examples_count,
    }
    run_context = start_langsmith_run(
        name="llm_risk_analyzer",
        inputs={
            "comment": comment,
            "prompt": prompt,
            "guidelines": available_guidelines,
        },
        metadata=metadata,
        tags=["moderation-flow-ai", "llm-experiment", strategy],
    )

    llm = ChatOpenAI(
        model=settings.openai_chat_model,
        temperature=settings.openai_chat_temperature,
        api_key=settings.openai_api_key,
    ).with_structured_output(LLMRiskAnalyzerResponse, include_raw=True)

    raw_response_payload: dict[str, Any] | None = None
    raw_response: object | None = None
    generation_started_at = perf_counter()
    with observe(
        "moderation.llm.risk_analyzer",
        as_type="generation",
        metadata={"strategy": strategy, "few_shot_examples_count": few_shot_examples_count,
                  "prompt_id": PROMPT_VERSION},
        model=settings.openai_chat_model,
    ) as generation:
        try:
            response = llm.invoke(
                [
                    ("system", SYSTEM_PROMPT),
                    ("human", prompt),
                ]
            )

            raw_response = response.get("raw")
            parsed_response = response.get("parsed")
            parsing_error = response.get("parsing_error")
            raw_response_payload = {
                "content": getattr(raw_response, "content", None),
                "additional_kwargs": getattr(raw_response, "additional_kwargs", {}),
                "response_metadata": getattr(raw_response, "response_metadata", {}),
            }

            if parsing_error is not None:
                raise parsing_error
            if parsed_response is None:
                raise ValueError("LLM response could not be parsed into the expected schema.")

            normalized = normalize_and_validate_response(
                parsed_response,
                strategy=strategy,
                comment=comment,
                trace_metadata=metadata,
            ).model_dump()
            response_metadata = getattr(raw_response, "response_metadata", {}) or {}
            actual_model = response_metadata.get("model_name") if isinstance(response_metadata, dict) else None
            finish_langfuse(
                generation, generation_started_at, "success",
                metadata={"schema_valid": True, "category": normalized["category"],
                          "risk_level": normalized["risk_level"],
                          "recommended_action": normalized["recommended_action"]},
                model=actual_model or settings.openai_chat_model,
                usage=provider_usage(raw_response),
            )
            latency_ms = max(0, round((perf_counter() - started_at) * 1000))
            finalize_langsmith_run(
                run_context,
                outputs={"raw_response": raw_response_payload, "parsed_response": normalized},
                metadata={
                    **metadata, "schema_valid": True, "latency_ms": latency_ms,
                    "predicted_category": normalized.get("category"),
                    "predicted_risk_level": normalized.get("risk_level"),
                    "predicted_action": normalized.get("recommended_action"),
                    "predicted_policy_references": normalized.get("policy_references"),
                },
                tags=["success"],
            )
            return normalized
        except Exception as error:
            finish_langfuse(
                generation, generation_started_at, "failure",
                metadata={"schema_valid": False, "error_category": type(error).__name__},
                usage=provider_usage(raw_response) if raw_response is not None else None,
            )
            latency_ms = max(0, round((perf_counter() - started_at) * 1000))
            finalize_langsmith_run(
                run_context,
                outputs={"raw_response": raw_response_payload} if raw_response_payload else None,
                error=str(error),
                metadata={**metadata, "schema_valid": False, "latency_ms": latency_ms},
                tags=["error", strategy],
            )
            raise


