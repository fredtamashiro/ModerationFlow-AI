# Spec: 056 -- Public engineering practices section

## Objective

Add a concise, evidence-based software engineering section to the public landing page so portfolio visitors can inspect how the project is built and verified.

## Context

The landing page at `/` already explains the moderation problem, product flow, experiments, ADR-001, and technology stack. It does not yet show the engineering practices behind those features. A portfolio section should connect concrete practices to code, tests, CI, and design decisions. It must reflect the state of the public repository at the time of implementation, including work still in progress.

## Scope

This spec includes:

- add a section with `id="engineering"` between the existing technical-decision and technology sections on `/`;
- present four or five short evidence cards covering architecture boundaries, testing and CI, human-review audit, observability/privacy, and evaluation/decision records;
- provide useful links to the public GitHub repository, relevant files or documentation, and existing read-only demo routes;
- use explicit status language for practices still being improved;
- add the section to the portfolio demo narrative and, if it fits the current layout, add one footer anchor link.

This spec does not include a new public route, backend changes, new telemetry, dynamic CI/coverage widgets, external content fetching, admin data exposure, or a redesign of the landing page.

## Files Likely Affected

- `frontend/app/page.tsx`
- `frontend/components/layout/app-footer.tsx` (optional anchor link)
- a focused landing component only if it improves readability of `page.tsx`
- `docs/portfolio-demo.md`
- `docs/architecture/refactoring-roadmap.md` (status/link only, if useful)

## Content and Evidence Requirements

| Topic | What the page may say | Evidence to link or inspect |
| --- | --- | --- |
| Architecture | HTTP, moderation service, graph, and persistence have identifiable responsibilities; the heuristic path and LLM experiments are separate. | `docs/architecture.md`, graph workflow, ADR-001. |
| Verification | Backend behavior tests and frontend lint/build run in CI after spec 049 is complete. | `.github/workflows/ci.yml` and relevant tests. |
| Human review | The moderator makes the final decision; after spec 050, decisions and feedback are linked to the reviewed run. | Read-only demo and decision persistence code. |
| Observability | Langfuse traces are optional and content-free; PostgreSQL holds the audit records. | `docs/observability.md` and Langfuse integration code. |
| Evaluation | Research strategies are evaluated separately and promotion is explained in ADR-001. | `/demo/evaluations`, `docs/evaluation.md`, ADR-001. |

For every visible claim, verify the linked file exists on the published `main` branch and that the wording matches implemented behavior. The repository URL is `https://github.com/fredtamashiro/ModerationFlow-AI`; use stable file links under that repository only after checking they resolve publicly. If a spec is incomplete, label the item `Em evolução` or omit the claim. Do not display a static “CI passing” badge or a coverage percentage without a live, verifiable source. A workflow badge is optional, not required.

## Implementation Requirements

1. Read `frontend/AGENTS.md` and the relevant guides in the installed Next.js package before changing frontend code.
2. Keep the visual language of the current landing page: `PageContainer`, `SectionTitle`, theme tokens, and clear typography. Keep the section compact enough to support the demo journey.
3. Use a heading and short explanatory sentence such as “Engenharia de software” and “Decisões, testes e limites que você pode inspecionar no código.” Cards should explain an implemented practice and its practical purpose, not list slogans such as “Clean Code” or “SOLID” without evidence.
4. Link to code or docs with descriptive text. External links must be accessible by keyboard, show visible focus, and use safe `rel` attributes when opening a new tab. The section must work on mobile and not require authentication.
5. Distinguish current main-flow behavior from LLM experiments. State that human review occurs through the decision API after graph analysis; do not describe it as a LangGraph interrupt.
6. Keep the page truthful after future refactors: update the cards and evidence links as part of the relevant spec's completion checklist. Avoid fragile line-number links.
7. Do not introduce a dependency or automated test that only checks static card text. Validate layout, links, and accessibility through lint/build and a focused manual review.

## Architecture Rules

- The public section communicates engineering evidence; it does not expose operational data or privileged actions.
- PostgreSQL audit and optional external traces must be described as separate concerns.
- Claims of test coverage, security certification, production readiness, latency, or accuracy require measured evidence and must not be inferred from tool adoption.

## Acceptance Criteria

- `/` contains one clear engineering section between “Decisão técnica” and “Tecnologias”.
- Each card has a concrete practice, an accurate status, and a working evidence path or demo link.
- No claim suggests that the LLM is the current production moderation strategy or that the graph pauses for human input.
- The section is readable on narrow screens and keyboard-accessible; external links have descriptive labels.
- The public demo remains read-only and admin routes remain protected.
- `npm run lint` and `npm run build` pass.
- `docs/portfolio-demo.md` explains how to use the section in a short technical presentation.

## Validation Commands

```bash
cd frontend
npm run lint
npm run build
```

Manually inspect `/` at desktop and mobile widths, follow every evidence link in a signed-out browser, and confirm the copy against the published repository. Record any item marked `Em evolução` in the completion summary.

## Dependency

Implement after 049 and 050 so the architecture/test evidence and decision audit claims are accurate. This spec can proceed independently of 051-055. Keep 049 as the active spec until it is completed.

## Implementation record (2026-11-27; complete locally)

- Added `#engineering` between the technical decision and technology sections, with five evidence cards and a footer anchor. The cards distinguish the heuristic main path from LLM experiments and describe human review as an API action after graph analysis. The CI card is explicitly marked `Em evolução` because the public `main` workflow still lagged the local tests at implementation time.
- Updated `docs/portfolio-demo.md` with a short interview narrative and a reminder to check published CI runs before claiming success.
- Verified the public `main` commit with `git ls-remote origin refs/heads/main` and checked every linked path against `origin/main`. In a signed-out isolated browser, inspected desktop and approximately 500 px mobile layouts and verified a visible keyboard focus outline on the first evidence link. Opening that GitHub link in the browser reached a temporary GitHub error page; direct unauthenticated HTTP HEAD checks then returned 200 for all six GitHub evidence URLs. Both local demo URLs returned 200. The complete set of GitHub links was not traversed visually in the browser because of that temporary error.
- Local validation commands: `cd frontend`, `npm run lint`, `npm run build`. No backend or admin-auth code changed; admin pages still use `AdminPageShell`.
