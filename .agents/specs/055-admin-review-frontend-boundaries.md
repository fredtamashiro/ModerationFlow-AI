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

## Implementation record (2026-11-27; complete)

- Extracted stable comment, recommendation, decision, and audit sections into `review-sections.tsx`. `review-data.ts` loads an atomic review snapshot and separates a failed mutation from a successful mutation whose refresh failed. The route remains under `AdminPageShell`; authenticated calls remain in `moderationApi.ts`.
- `review-comparison.ts` resolves each decision's `run_id` against its linked run, including history rows. Human-only/legacy decisions and unavailable linked runs do not receive a fabricated AI result. A successful analysis followed by refresh failure blocks new review submission until reload.
- Added eight synthetic behavior tests using Node's built-in TypeScript stripping; no new dependency. `npm test`, `npm run lint`, and `npm run build` passed locally. CI now runs `npm test`.
- Local validation commands: `cd frontend`, `npm test`, `npm run lint`, `npm run build`.
- Manual smoke used a temporary synthetic API (`node .review-smoke.cjs` on port 8111) and `npm run dev -- -p 3003` with `NEXT_PUBLIC_API_URL=http://localhost:8111` and `INTERNAL_API_URL=http://127.0.0.1:8111`. In an isolated Chrome profile, the review page displayed an older decision against its linked `run-old` after a newer run existed. After `Executar análise`, the new recommendation appeared while the older comparison remained tied to `run-old`. The risk help dialog opened, retained keyboard focus through Tab, and closed with Escape. A synthetic human decision of `Remover` against the new `Sinalizar` recommendation saved successfully, displayed `Divergência`, and linked the decision to `run-3`.
- The smoke checked the UI with mocked auth and API responses; it does not establish behavior against a live backend. The isolated browser profile, temporary API file, and servers were removed. Remote CI has not been observed.
