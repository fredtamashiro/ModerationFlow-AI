# Spec: 049 -- Architecture baseline and characterization

## Objective

Document the architecture that exists today and add fast tests that protect its behavior before moving code between modules.

## Context

`docs/architecture.md` still describes the initial cleanup. The production path is now a heuristic LangGraph recommendation followed by a separate human decision API; LLM strategies remain evaluation experiments under ADR-001. The backend CI job compiles code but does not run the existing tests. These gaps make a structural refactor hard to verify and the portfolio narrative less accurate.

## Scope

This spec includes:

- replace the stale current-state section of `docs/architecture.md` with an accurate component and data-flow view;
- document that V1 human review occurs through a persisted API decision after graph analysis, rather than a LangGraph interrupt;
- record present boundaries, known coupling, failure handling, and the evidence required before a research strategy can enter the production path;
- add deterministic characterization tests for graph routing, critic activation, input fallback, guideline references, and mandatory human review;
- add focused service/API tests for error fallback and protected admin routes without external OpenAI or Langfuse calls;
- make backend CI execute the fast tests with telemetry disabled and synthetic inputs.

This spec does not include reorganizing modules, changing heuristics or prompts, promoting an LLM strategy, introducing a graph checkpoint, or changing database schema.

## Files Likely Affected

- `docs/architecture.md`
- `docs/architecture/adr-001-moderation-strategy-decision.md` (link only, if useful)
- `backend/tests/`
- `.github/workflows/ci.yml`
- `docs/ci-cd.md`
- `README.md` (short architecture link only)

## Implementation Requirements

1. Describe the actual path: admin HTTP route -> moderation service -> heuristic graph -> repository/PostgreSQL -> human decision API and feedback. Show evaluation CLI and LLM variants as a separate path.
2. Distinguish persisted audit records from optional Langfuse/LangSmith traces. Do not claim that traces replace audit records.
3. Use representative synthetic cases for each graph route and for a low-confidence or high-impact critic path. Assert observable outputs and executed nodes, not private helper implementation.
4. Assert that a graph recommendation never directly finalizes a comment or records a human decision.
5. Cover failure behavior: the service returns a safe error and attempts to persist the review fallback; telemetry failure does not alter the business result.
6. Add `python -m unittest discover -s tests` to the backend CI job, using the project's existing test style. Keep the job independent of a running database and external credentials.
7. State the present limits honestly: mostly synthetic datasets, heuristic production strategy, separate human decision step, and optional external tracing.

## Architecture Rules

- Preserve ADR-001's production versus research distinction.
- Keep all final decisions human-made in V1.
- Do not introduce interfaces or folders merely to make the diagram look layered.
- Make test assertions deterministic; exclude latency and generated prose from equality checks.

## Acceptance Criteria

- Architecture documentation matches the implemented routes and graph.
- The stale Redis/current-cleanup claim is removed or corrected.
- Fast tests exercise routing, critic, fallback, human-review invariant, and auth boundary.
- A deliberately failing backend test would fail CI.
- No API response, database migration, moderation recommendation, or dataset label changes.

## Validation Commands

```bash
cd backend
python -m compileall app tests
python -m unittest discover -s tests -v
```

```bash
cd frontend
npm run lint
npm run build
```

## Completion Evidence

Report the tested routes, the CI command, and any behavior that cannot be covered without PostgreSQL. This spec must finish before 050-054.

## Implementation Record

- `docs/architecture.md` now describes the actual heuristic graph, separate human decision API, experimental LLM path, persistence, and optional traces.
- Local characterization tests cover the five graph routes, critic gate, invalid input, missing guidelines, admin read/write authorization, health, and the separation between AI recommendation and human decision.
- Backend CI now compiles `app` and `tests` and runs `python -m unittest discover -s tests -v`, with external tracing disabled. The GitHub-hosted run has not yet been observed.
- Local validation: 19 backend tests passed; backend compilation, frontend lint, and frontend build passed.
- PostgreSQL transaction behavior, migration compatibility, and persistence fallback after a database error remain for spec 050. No production moderation rules or response contracts changed in 049.
