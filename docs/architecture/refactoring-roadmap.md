# Refactoring roadmap

## Why this work matters

ModerationFlow AI is a portfolio project, so its code and documentation should show how a moderation decision can be traced, tested, and changed safely. File size alone is not the goal. The work below protects behavior first, repairs an audit gap, then reduces concrete coupling without redesigning the system.

## Current architecture and constraints

The main API runs a deterministic heuristic LangGraph, stores its recommendation and steps, and leaves the final decision to a human moderator. LLM variants are evaluated separately, as recorded in [ADR-001](adr-001-moderation-strategy-decision.md). The human decision currently happens through an API call after graph execution; it is not a persisted LangGraph `interrupt`. PostgreSQL is the audit source. Langfuse and LangSmith are optional observability services with different data policies.

The architecture baseline and CI tests were repaired in spec 049. Spec 050 linked human decisions and feedback to the selected AI run with PostgreSQL transaction checks.

## Sequence

| Spec | Outcome | Main evidence |
| --- | --- | --- |
| [049](../../.agents/specs/049-architecture-baseline-and-characterization.md) | Accurate architecture and behavior tests | Route, critic, fallback, auth, and CI checks |
| [050](../../.agents/specs/050-human-review-audit-integrity.md) | Human decision linked to AI recommendation and feedback | PostgreSQL transaction and comparison tests |
| [051](../../.agents/specs/051-graph-module-boundaries.md) | Smaller graph modules with unchanged behavior | Same route, recommendation, and node sequence |
| [052](../../.agents/specs/052-moderation-service-and-persistence-boundaries.md) | Clear HTTP, service, and SQL ownership | API compatibility and transaction tests |
| [053](../../.agents/specs/053-llm-experiment-module-boundaries.md) | Isolated LLM invocation, validation, and calibration | Mocked provider and privacy tests |
| [054](../../.agents/specs/054-evaluation-runner-and-reporting-boundaries.md) | Separated evaluation, metrics, and reporting | Same deterministic reports and CLI |
| [055](../../.agents/specs/055-admin-review-frontend-boundaries.md) | Maintainable review page with correct run comparison | Interaction, auth, lint, and build checks |
| [056](../../.agents/specs/056-public-engineering-practices-section.md) | Public engineering section backed by repository evidence | Accurate claims, working links, mobile and keyboard checks |

Implement one spec at a time. Specs 053-054 are structural; a behavioral change discovered during extraction needs its own review and evidence. Spec 055 can run after 050 and 052, independently of the LLM/evaluation extraction. Spec 056 can run after 049 and 050, when its public claims have matching evidence.

Specs 049-056 are implemented and validated locally. No further spec is defined in this sequence. Spec 053 preserved all 18 deterministic LLM fixtures. Spec 054 preserved synthetic reports, comparison fields, and the 32-example blind heuristic report after excluding latency; 45 backend tests passed with migrated isolated PostgreSQL. Spec 055 passed eight focused frontend behavior tests, lint, build, and an isolated synthetic browser smoke of historical run comparison, analysis refresh, keyboard help, and decision submission. Spec 056 added a public engineering section with desktop/mobile and keyboard checks; all evidence paths existed on the published `main` branch and returned unauthenticated HTTP 200. Its CI card remains marked `Em evolução` until the newer local checks are published and observed in GitHub Actions. The existing literal overlaps in blind are documented in `docs/evaluation.md`. The PostgreSQL integration job has not yet been observed on GitHub Actions.

## Evolution after the refactor

Document extension points without building a generic plugin framework now:

1. **Analysis strategy:** keep the heuristic production path and LLM research path separate. Introduce a shared, validated recommendation contract at the service boundary only when a candidate strategy is ready for a controlled production trial. Promotion requires a new ADR, independent evaluation, latency/cost evidence, privacy review, and rollback path.
2. **Human review:** retain the explicit API decision and audit transaction in V1. A future graph interrupt/checkpointer design should be justified by a need to resume a persisted graph, with migration and concurrency behavior specified; it must not be added merely to claim LangGraph HITL.
3. **Guideline retrieval:** keep structured guideline lookup until semantic search demonstrates a measurable benefit. A retrieval change needs source provenance, failure fallback, and evaluation against the current baseline.
4. **Observability:** keep external traces optional and content-free by default; PostgreSQL records remain the authoritative audit trail.

Before adopting newer LangGraph persistence or interrupt APIs, check their compatibility with the version pinned in `backend/requirements.txt` and plan any dependency upgrade separately.

## Portfolio evidence

For each completed spec, capture the before/after dependency or module map, tests and CI result, any deliberately unchanged behavior, and a short explanation of trade-offs. Publish measured evaluation results with dataset and run count; avoid claims of production accuracy from synthetic data alone.

## References for future implementation

- [FastAPI testing and dependency overrides](https://fastapi.tiangolo.com/advanced/testing-dependencies/) for isolated API checks.
- [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) for a future persisted resume design; examples on that page describe current APIs and must be checked against this project's pinned version.
