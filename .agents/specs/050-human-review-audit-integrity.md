# Spec: 050 -- Human review and feedback audit integrity

## Objective

Make a human decision traceable to the AI run it reviewed and retain the agreement or disagreement needed for evaluation.

## Context

`create_human_decision` currently inserts `NULL` for `run_id`, `ai_recommendation`, and `was_ai_correct`. `create_feedback_example` also stores `NULL` for AI decision, category, confidence, and agreement. The schema already has these fields, but the current write path does not populate them. This weakens the Human-in-the-Loop and audit claims in `AGENTS.md`.

## Scope

This spec includes:

- accept the completed moderation run explicitly selected for review and validate its ownership inside the human-decision transaction;
- persist the run link, AI recommendation, human decision, and agreement in `moderation_decisions`;
- persist the corresponding AI fields in `feedback_examples` in the same transaction;
- define the semantics of a human-only decision when no completed AI run exists;
- test agreement, override, missing run, failed run, transaction rollback, and the existing `flag` status behavior against PostgreSQL;
- document the audit fields and how repeat human decisions are represented.

This spec does not include changing the heuristic or LLM model, automatic decisions, changing the public decision choices, promoting an experimental strategy, or a new review UI.

## Files Likely Affected

- `backend/app/moderation/service.py`
- `backend/app/moderation/repository.py`
- `backend/app/moderation/schemas.py` (only if the response contract needs clarification)
- `frontend/components/moderation/human-review-form.tsx`
- `frontend/app/admin/moderation/comments/[id]/page.tsx` (minimal run-id wiring)
- `frontend/services/moderationApi.ts`
- `backend/tests/`
- `docs/architecture.md`
- `docs/ci-cd.md`
- `.github/workflows/ci.yml` (integration job if needed)
- a database migration only if needed for queryable feedback provenance or a justified repeat-decision constraint

## Implementation Requirements

1. Add an optional `reviewed_run_id` to the decision request. The review screen sends the ID of the run visible to the moderator. Resolve and validate that run inside the existing transaction. Reject an ID from another comment or a failed/in-progress run; do not silently substitute a newer run.
2. Compare the AI's recommended action with the human decision. Store `was_ai_correct=true` when equal and `false` when different. Store `NULL` when there is no comparable AI recommendation, including `needs_human_review` or no completed run.
3. Copy AI category and confidence to the feedback example only from the selected run. Preserve the moderator's own category, risk, note, and final content. If `reviewed_run_id` is omitted, treat the action as human-only and leave AI comparison fields `NULL` rather than guessing which run was viewed.
4. Keep `moderation_decisions`, comment status, and `feedback_examples` atomic. A failure in any write must roll back the others.
5. Record the source decision ID and selected run ID as service-generated feedback provenance. Use existing metadata only if the provenance can be queried unambiguously; otherwise add a focused migration with nullable foreign keys. Do not trust client-provided metadata for this linkage.
6. Keep the decision history append-only. Document that `flag` keeps the comment in review and may be followed by another human decision; do not silently overwrite earlier decisions. Explicitly document how repeated submissions are displayed and counted. If an idempotency rule is required, define it in a separate follow-up spec rather than hiding it in a refactor.
7. Do not interpret AI agreement as ground-truth correctness beyond that moderator decision. Keep the field name for schema compatibility and explain its meaning in docs.
8. Use synthetic data and isolated PostgreSQL in integration tests; no OpenAI or tracing credentials.

## Architecture Rules

- Human decisions remain the only source of final comment status.
- Feedback is a first-class output of the transaction.
- Repository functions handle SQL; the service decides which run applies and how agreement is computed.
- Do not create a generic repository framework or broaden this spec into graph restructuring.

## Acceptance Criteria

- A decision that names a completed run includes that exact `run_id`, AI recommendation, and agreement flag, even if a newer run exists.
- An invalid, foreign, failed, or in-progress `reviewed_run_id` is rejected without a partial write.
- The feedback row carries the same comparison data and the human note.
- A feedback row has queryable provenance back to its human decision and, when applicable, the reviewed AI run.
- With no selected run, AI fields and agreement remain `NULL` while the human decision is still recorded.
- No partial decision, status update, or feedback row remains after an injected write failure.
- Existing admin authorization and response status codes remain intact.
- Tests demonstrate that the AI cannot finalize a comment by itself.
- Frontend lint/build pass after the minimal request-payload update.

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

Run the integration suite against an isolated PostgreSQL database with the project's migrations. Record the exact command and database setup in `docs/ci-cd.md`; make it reproducible in CI or state the temporary gap explicitly.

## Implementation Record

- The decision request accepts optional `reviewed_run_id`; the admin form sends the completed run shown on screen. The service validates ownership and completion after locking the comment in the existing transaction.
- Decision and feedback rows copy the selected recommendation and comparison data. Human-only decisions retain null AI fields. Feedback `metadata.provenance` contains service-generated decision and run IDs, overriding any client-supplied provenance key.
- Decision, comment status, and feedback remain atomic. The decision history remains append-only; `flag` retains `waiting_human_review` and can be followed by another decision.
- Six PostgreSQL integration tests passed locally on a disposable `pgvector/pgvector:pg16` database after both SQL migrations; a CI integration job now reproduces the setup. The hosted GitHub Actions run has not yet been observed.
- The full backend suite passed with 26 tests and PostgreSQL; frontend lint and build passed. The pre-existing Langfuse SDK test was made independent of the CI tracing-disable environment.
- `was_ai_correct` is documented as agreement with one moderator action, not independent ground-truth correctness. No migration or new dependency was necessary.

## Dependency

Start after 049. Keep this change separate from 051-054 so the audit behavior can be reviewed on its own.
