# Spec: 052 -- Moderation service and persistence boundaries

## Objective

Make the HTTP, moderation orchestration, and SQL responsibilities easier to change independently while preserving transaction and API behavior.

## Context

`repository.py` mixes comment, guideline, run, step, decision, and feedback SQL. `service.py` mixes listing validation, HTTP exceptions, graph invocation, transaction orchestration, and error mapping. These are concrete coupling points for future changes to storage or analysis strategy.

## Scope

This spec includes:

- group SQL operations by cohesive moderation data concern without changing queries or schema unnecessarily;
- keep transaction ownership explicit for the run lifecycle and human decision plus feedback write;
- separate HTTP status/detail mapping from reusable moderation orchestration where doing so removes a real dependency;
- add service and API tests for success, not-found, invalid input, persistence failure, and admin authorization;
- document module ownership and transaction boundaries.

This spec does not include switching ORM, introducing CQRS or a generic repository interface, changing public endpoints, new authorization roles, changing analysis strategy, or changing the database schema unless a bug found in 050 requires a separate approved correction.

## Files Likely Affected

- `backend/app/moderation/repository.py`
- `backend/app/moderation/service.py`
- `backend/app/moderation/router.py`
- focused persistence modules under `backend/app/moderation/`
- `backend/tests/`
- `docs/architecture.md`

## Implementation Requirements

1. Preserve the SQL parameterization, ordering, pagination, response schemas, and admin dependency on every existing route.
2. Keep each atomic write in one transaction. Do not open hidden sessions inside a function that accepts an active session.
3. Extract only boundaries used by existing callers. Prefer explicit functions and small domain errors over a new framework of abstract base classes.
4. Keep external error responses stable and free of SQL, secrets, or comment text.
5. Preserve the audit behavior established in 050, including run linkage, agreement semantics, and append-only decisions.
6. Remove obsolete imports/facades after all callers are updated, or document a temporary compatibility shim with a removal condition.

## Architecture Rules

- Router owns HTTP transport; service owns use-case decisions; persistence modules own SQL.
- The graph remains unaware of database sessions and FastAPI exceptions.
- Human review stays mandatory, including on analysis failure.

## Acceptance Criteria

- Existing endpoint URLs, authorization, status codes, and response payloads remain compatible.
- Unit and PostgreSQL integration tests cover transaction commit and rollback.
- Analysis failure leaves a reviewable comment and records the safe failure state when persistence is available.
- No SQL is executed by graph nodes or HTTP route functions.
- The module split reduces mixed responsibilities without adding unused interfaces.

## Validation Commands

```bash
cd backend
python -m compileall app tests
python -m unittest discover -s tests -v
```

Run the PostgreSQL integration suite from 050 and a local API health check. Run frontend lint/build to verify response compatibility.

## Dependency

Start after 050 and 051 so the audit contract and graph behavior are already protected.

## Implementation Record

- Removed the mixed `service.py` and `repository.py` modules. `queries.py`, `analysis.py`, and `review.py` now own the respective use cases; `persistence/comments.py`, `guidelines.py`, `runs.py`, `run_lifecycle.py`, and `decisions.py` own SQL by data concern. The unused latest-run SQL helper was removed. No generic repository interface or compatibility facade was added.
- `errors.py` defines expected domain failures without FastAPI imports. `api_errors.py`, registered in `main.py`, maps them to the existing 400/404/500 response details. The router keeps its endpoints, admin dependency, and response models. Unhandled persistence errors continue to receive the framework's generic 500 response without SQL detail.
- `review.py` owns the single decision/status/feedback transaction and constructs trusted feedback provenance. `run_lifecycle.py` retains separate atomic transactions for run creation, completion, and safe failure. SQL functions accepting a session use that session and do not commit.
- Local PostgreSQL integration exercised all read routes, analysis then human decision, safe failure, rollback of a partial step write, and the 050 audit/rollback cases. The `blind` heuristic evaluation still completed 32/32 runs with the same action, risk, category, and policy-match rates as before the refactor.
- Local validation: backend compilation and 33 tests passed with isolated PostgreSQL; frontend lint and build passed. The hosted GitHub Actions run has not yet been observed.
