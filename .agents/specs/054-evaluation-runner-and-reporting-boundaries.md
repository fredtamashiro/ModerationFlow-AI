# Spec: 054 -- Evaluation runner and reporting boundaries

## Objective

Make the evaluation pipeline easier to extend and audit without changing dataset semantics or published results.

## Context

`backend/app/evaluation/runner.py` combines dataset loading, prediction adapters, multiple comparison modes, metrics, error analysis, and text formatting in a large module. This makes a new strategy or metric more likely to affect unrelated report code.

## Scope

This spec includes:

- separate dataset parsing/validation, prediction dispatch, metric aggregation, comparison orchestration, and report formatting into cohesive modules;
- keep `scripts/evaluate_moderation.py` and existing mode names as the public command surface;
- add deterministic tests for dataset validation, confusion counts, comparison deltas, stable report fields, and failures;
- document which datasets are tuning sets, holdout sets, adversarial validation sets, and feedback sources;
- update CI to execute the deterministic evaluation tests without OpenAI or a database.

This spec does not include changing labels, tuning prompts or heuristics, adding metrics without a separate evaluation rationale, uploading results to an external platform, or promoting a strategy to production.

## Files Likely Affected

- `backend/app/evaluation/runner.py`
- new focused modules under `backend/app/evaluation/`
- `backend/scripts/evaluate_moderation.py`
- `backend/tests/`
- `docs/evaluation.md`
- `docs/architecture.md`
- `.github/workflows/ci.yml`

## Implementation Requirements

1. Preserve CLI flags, mode names, exit behavior, and documented report keys. Introduce a temporary import shim only if an existing caller requires it; document its removal condition.
2. Keep prediction strategies independently selectable. Use a simple mapping of known strategies rather than a registry framework for hypothetical plugins.
3. Do not let feedback examples leak into blind/holdout evaluation or silently change dataset selection.
4. Freeze representative deterministic report outputs before extraction; normalize only unstable timing or run identifiers in comparisons.
5. Distinguish an evaluator or provider failure from a wrong prediction in reports. Do not convert exceptions into synthetic successful predictions.
6. Keep live LLM evaluation optional and out of the standard CI gate.

## Architecture Rules

- Evaluation reads production code to measure it; evaluation code must not control production moderation decisions.
- Metrics and report formatting must not mutate predictions or datasets.
- Avoid a generic experiment platform until a concrete need appears.

## Acceptance Criteria

- Existing CLI examples in `docs/development-runbook.md` still work.
- The same synthetic inputs yield the same deterministic metrics, confusion tables, and JSON field names.
- Invalid or overlapping datasets fail with useful errors.
- CI executes evaluation unit tests without real credentials.
- Module responsibilities are clear enough that a new metric can be added without editing prediction dispatch or formatting logic unnecessarily.

## Validation Commands

```bash
cd backend
python -m compileall app tests
python -m unittest discover -s tests -v
```

With migrated PostgreSQL available, run `python scripts/evaluate_moderation.py --dataset blind --mode heuristic` and compare a pre-refactor and post-refactor deterministic report after removing only timing fields. Record any difference explicitly.

## Dependency

Start after 049 and 053. Keep this extraction separate from new evaluation experiments.

## Implementation record (2026-11-27)

- Replaced the 1,600-line `runner.py` with focused modules for models, dataset parsing, prediction dispatch, execution, metrics, comparison, and report formatting. The CLI imports those modules directly, so no compatibility shim is needed for repository callers.
- Frozen a synthetic pre-extraction fixture containing metrics, confusion counts, selection analysis, four comparisons, and six formatted reports. All fields and text matched after extraction. The migrated-PostgreSQL blind heuristic report also matched for all stable lines after removing only average latency; 32 examples completed with no failures.
- Validation now rejects empty datasets, blank IDs, malformed policy lists, duplicate IDs, and duplicate comments within a file. Existing feedback validation rejects literal reuse of evaluation comments. Two pre-existing cross-dataset blind overlaps remain documented in `docs/evaluation.md`; changing those datasets would require a separate baseline decision.
- CI has an explicit credential-free deterministic evaluation test step. Locally, `compileall` and all 45 backend tests passed with isolated PostgreSQL. No live LLM evaluation or remote CI result is claimed.
