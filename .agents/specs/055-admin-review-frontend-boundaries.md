# Spec: 055 -- Admin review frontend boundaries

## Objective

Make the moderation review screen easier to maintain and ensure it displays the AI run actually reviewed by each human decision.

## Context

`frontend/app/admin/moderation/comments/[id]/page.tsx` is a large client page that owns fetching, analysis actions, sorting, comparison logic, and most presentation. It currently compares the latest run to the latest decision, which can be misleading when a newer run exists after that decision. Spec 050 wires the selected run into decision creation and persists the link needed for an accurate comparison.

## Scope

This spec includes:

- extract focused review sections and the page's data/action orchestration where that reduces repeated state handling;
- use `ModerationDecision.run_id` to display the recommendation associated with a human decision; label human-only decisions clearly;
- align frontend API types and error handling with the stable backend contract from 050-052;
- test loading, error, analysis, review submission, and run/decision comparison behavior;
- check keyboard access, labels, focus, and feedback for actions in the review flow.

This spec does not include a visual redesign, a public moderation UI, new moderation choices, client-side final decisions, or changes to admin authentication.

## Files Likely Affected

- `frontend/app/admin/moderation/comments/[id]/page.tsx`
- `frontend/components/moderation/`
- `frontend/services/moderationApi.ts`
- `frontend/lib/moderation.ts`
- frontend test files and scripts if a focused test tool is justified
- `.github/workflows/ci.yml` (only if tests are added)
- `docs/frontend-moderation-ux.md`

## Implementation Requirements

1. Read `frontend/AGENTS.md` and the relevant installed Next.js guides before changing frontend code.
2. Keep route protection and authenticated API calls in the existing service layer. Never expose privileged review actions in the public demo.
3. Compare a decision with its linked run, not whichever run is newest today. Treat old decisions with `run_id=NULL` as human-only or legacy data without inventing an AI recommendation.
4. Keep data fetching, mutation status, and user messages coherent after analysis or a human decision. Avoid stale comparison state after reload.
5. Extract UI components around stable concepts such as comment, recommendation, execution steps, and decision history. Do not create one-file-per-element abstractions.
6. Add behavior tests for run association and failed API calls. Use a new test dependency only if it makes these interactions meaningfully verifiable; document the choice and run the tests in CI.

## Architecture Rules

- The backend remains the source of truth for status, AI recommendation, and human decision.
- The frontend may format and compare data but must not infer or overwrite audit history.
- Preserve existing theme and component conventions.

## Acceptance Criteria

- A later analysis run does not change the displayed AI-versus-human comparison for an earlier decision.
- Human-only and legacy decisions are displayed without a fabricated agreement result.
- Admin auth, URLs, and decision submission behavior remain intact.
- Loading, error, and success states are understandable with keyboard and screen reader use.
- Frontend lint, tests added by this spec, and production build pass.

## Validation Commands

```bash
cd frontend
npm run lint
npm run build
```

Run the chosen frontend interaction tests and a manual admin review smoke test with synthetic data. Record the exact commands in the spec completion notes.

## Dependency

Start after 050 and 052 so the run/decision API contract is stable. It can proceed independently of 053-054.
