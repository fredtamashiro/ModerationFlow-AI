# Spec: 053 -- LLM experiment module boundaries

## Objective

Separate LLM invocation, strategy preparation, response normalization, and policy calibration so each can be reviewed and tested without changing research results.

## Context

`moderation/llm/analyzer.py` currently contains every strategy entry point, prompt selection, OpenAI invocation, LangSmith/Langfuse instrumentation, output normalization, and calibration heuristics. This concentrates unrelated reasons to change. The LLM path remains an experiment under ADR-001.

## Scope

This spec includes:

- extract cohesive policy calibration and dynamic selection guidance from the analyzer;
- isolate the single structured OpenAI call and its error/telemetry handling;
- keep the existing strategy entry points callable by the evaluation runner;
- add mocked-provider tests for valid output, schema failure, provider failure, missing credentials, usage metadata, and telemetry failure;
- document prompt versioning and the difference between raw provider output, validated output, and calibrated output.

This spec does not include prompt tuning, a model change, a new provider, automatic production use of the LLM, changing dataset labels, or a general plugin architecture.

## Files Likely Affected

- `backend/app/moderation/llm/analyzer.py`
- `backend/app/moderation/llm/prompt.py`
- `backend/app/moderation/llm/dynamic_few_shot.py`
- new focused modules under `backend/app/moderation/llm/`
- `backend/app/observability/langfuse.py`
- `backend/tests/`
- `docs/architecture.md`
- `docs/observability.md`

## Implementation Requirements

1. Preserve each public analyzer function name and normalized output contract until the runner is updated in 054.
2. Use `LLMRiskAnalyzerResponse` validation for every successful LLM result. An invalid schema must not become an approved moderation decision.
3. Preserve current strategy-specific calibration order, policy compatibility rules, and few-shot selection metadata. Do not alter tuning based on a benchmark during extraction.
4. Isolate external effects: the structured model call and optional telemetry should be testable with a fake response. Do not introduce a provider interface unless a second implementation or concrete test need warrants it.
5. Keep Langfuse traces content-free and fail-open. Keep the existing LangSmith experiment behavior explicit in documentation; do not merge the two providers into a misleading common abstraction.
6. Compare each strategy on deterministic fixtures before and after. Record any difference as a behavior change requiring a separate decision.

## Architecture Rules

- Experimental LLM modules must not be imported into the production heuristic graph merely because they are now easier to call.
- Prompt construction, provider I/O, validation, calibration, and observation have distinct responsibilities.
- Human review is still required if a future spec promotes an LLM strategy.

## Acceptance Criteria

- Existing evaluation modes remain callable with the same output fields.
- Mocked-provider tests cover success, malformed structured output, provider error, and tracing error.
- No prompt text, response text, comment, or exception message is sent to Langfuse.
- The same fixtures produce the same category, risk, action, confidence, policy references, and justification.
- No new runtime dependency is added solely for the module split.

## Validation Commands

```bash
cd backend
python -m compileall app tests
python -m unittest discover -s tests -v
```

With migrated PostgreSQL available, run `python scripts/evaluate_moderation.py --dataset blind --mode heuristic` as an additional smoke check. LLM calls in CI must be mocked. A live LLM comparison, if run manually, must record model, dataset, run count, and cost separately; it is not a deterministic acceptance gate.

## Dependency

Start after 049. Prefer completing 051-052 first so the production boundary stays stable during this extraction.

## Implementation record (2026-11-27)

- `analyzer.py` retains the six evaluation entry points and strategy preparation. Dynamic guidance, provider I/O and telemetry, normalization, and calibration now live in focused modules. `PROMPT_VERSION` records the unchanged `risk_analyzer.v1` identifier.
- The pre-extraction fixture covers 6 strategies x 3 synthetic comments. Post-extraction normalized results, selection metadata, generation metadata, token usage, and prompt hashes match in all 18 cases; no behavior difference was observed.
- Mocked tests cover valid output, invalid schema, provider failure, missing credentials, usage, and Langfuse/LangSmith failures. The LangSmith client-construction failure is now fail-open; tracing error messages remain out of Langfuse.
- Local validation: `compileall` and the frontend production build passed. All 39 backend tests then present passed with migrated isolated PostgreSQL; after adding a LangSmith client-failure test, the 40-test local suite passed (9 PostgreSQL tests skipped without the database). Heuristic blind evaluation completed 32/32 examples with no execution failures. No live LLM call or CI result is claimed.
