# Spec: 051 -- Graph module boundaries

## Objective

Split the large heuristic graph node module by responsibility while preserving the recommendation behavior and observable graph topology.

## Context

`backend/app/moderation/graph/nodes.py` contains input validation, routing terms, fast paths, guideline selection, risk analysis, confidence gating, critic rules, and decision consolidation in one file. The graph itself already has meaningful conditional edges. Module extraction should make those rules easier to review without changing the evaluated baseline.

## Scope

This spec includes:

- extract cohesive node functions and their directly related private helpers into focused modules under `moderation/graph/`;
- keep `workflow.py` as the single place that assembles conditional edges;
- keep state typing and persisted step metadata aligned with the extracted nodes;
- use the 049 characterization suite to compare graph outputs and executed node names before and after extraction;
- update the architecture document with the resulting module map.

This spec does not include adding LLM calls to the production graph, tuning terms or thresholds, changing guideline ranking, introducing a new agent, changing human-review semantics, or changing database schema.

## Files Likely Affected

- `backend/app/moderation/graph/nodes.py`
- `backend/app/moderation/graph/workflow.py`
- `backend/app/moderation/graph/state.py`
- new focused modules under `backend/app/moderation/graph/`
- `backend/tests/`
- `docs/architecture.md`

## Implementation Requirements

1. Group code by existing responsibilities, for example guard, router, fast paths, retrieval, risk, critic, and decision. Choose exact file names based on shared data and imports, not a fixed target file count.
2. Preserve callable node names, graph edges, route values, policy references, recommendation fields, critic thresholds, and mandatory `requires_human_review` behavior.
3. Preserve the order and meaning of `moderation_steps` entries and Langfuse node spans. Ignore only unstable durations when comparing outputs.
4. Keep term lists near the rule that uses them. Avoid a global constants module that merely moves the large file elsewhere.
5. Avoid import cycles and a compatibility facade that leaves two sources of truth. Update internal imports directly.
6. Use representative cases from main, blind, safety, and adversarial datasets only as regression inputs. Do not retune against holdout or adversarial labels.

## Architecture Rules

- Nodes remain functions over typed state; extraction must not turn deterministic functions into fake agents.
- `workflow.py` continues to expose one compiled graph used by the API and evaluation runner.
- Treat comment and guideline text as untrusted data; keep them out of external traces and error messages.

## Acceptance Criteria

- All graph characterization tests from 049 pass unchanged.
- The same synthetic inputs produce the same route, risk, action, confidence, policy codes, critic decision, and ordered node list, aside from timing fields.
- No new final moderation action is introduced.
- The backend imports and starts without circular imports.
- A reviewer can locate each graph responsibility in one focused module.

## Validation Commands

```bash
cd backend
python -m compileall app tests
python -m unittest discover -s tests -v
```

With migrated PostgreSQL available, also run `python scripts/evaluate_moderation.py --dataset blind --mode heuristic` before and after extraction. Record pre/post results and do not infer parity from tests alone. Run `npm run lint` and `npm run build` if an API payload or frontend contract changes unexpectedly.

## Dependency

Start after 049 and 050. Make this a mechanical extraction; any proposed behavior correction needs its own spec.

## Implementation Record

- Extracted the 17 existing function bodies from `nodes.py` into `common.py`, `guard.py`, `routing.py`, `paths.py`, `retrieval.py`, `risk.py`, `critic.py`, and `decision.py`. Removed `nodes.py`; `workflow.py` now imports each node directly and remains the only graph assembly point. `state.py` and graph edges did not need changes.
- Verified AST parity for all 17 function bodies against the pre-extraction module. The new snapshot test checks eight inputs selected from main, blind, safety, and adversarial datasets against the pre-extraction state and ordered step metadata, ignoring durations. The 049 graph characterization tests passed unchanged.
- With migrated disposable PostgreSQL, `python scripts/evaluate_moderation.py --dataset blind --mode heuristic` reported the same pre/post results: 32/32 successful, 0 failed, action 68.75%, risk 68.75%, category 71.88%, policy match 100%. Measured average latency was 5 ms in both local runs; this is not a performance claim.
- Backend compilation and the local unittest suite passed (27 tests, including six PostgreSQL tests skipped in the no-database run). No model, terms, threshold, recommendation, route, step name, persistence schema, API, or frontend contract changed.
