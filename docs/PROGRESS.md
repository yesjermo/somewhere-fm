# Progress

This is a shared tracker, so any person or agent can pick the work up. Update it when you finish or drop something.

_Last updated 2026-12-05._

## Where things stand

The full local prototype runs: engine, API, and every page in the web app. Nothing is committed to git yet, and nothing is deployed.

### Verified
- **Python.** 45 tests pass (`uv run pytest -q packages/resonance/tests apps/api/tests`).
- **Web unit tests.** 11 vitest tests pass.
- **Web end to end.** 8 Playwright tests pass: 4 specs on desktop and on Pixel 7, against the dev servers.
- **Static checks.** `tsc --noEmit` and ESLint are clean.
- **Browser checks, desktop and mobile:**
  - network selection and pulse
  - connection page
  - Midnight check-in and matches
  - DNA and posters
  - explorer
  - postcards
  - full onboarding through the reveal to the best match
- No console errors on those pages.
- **Migration.** Upgrade and downgrade work on SQLite and on Postgres 16 (pgvector step skipped when the extension is missing).
- **Benchmark.** Run once; results are in [BENCHMARKS.md](BENCHMARKS.md).

### Not verified
- `docker compose up`, because Docker wasn't installed.
- The CI workflow hasn't run on GitHub; there is no remote yet.
- Redis presence. Only the in-memory store has been exercised.

## Known issues
- No method recovers the rare trio (recall@10 = 0).
- TF-IDF cosine beats the full Resonance score at hit@1 on planted twins (1.0 against 0.875).
- Campus membership is self-declared and labelled unverified.
- Postcards can be accepted, but no contact details are exchanged afterwards.

## Decisions
- The demo persona is non-discoverable, so demo clones never match it.
- The page header has a fade backdrop, which is turned off on canvas pages (home, Midnight).
- Timeline labels are rotated to avoid collisions.
- Navigation hooks sit inside `<Suspense>`, and nothing time- or random-dependent runs during render.
- Hydration and motion checks use `useSyncExternalStore` instead of setState in effects.

## Next up
See the unchecked items in [ROADMAP.md](ROADMAP.md). Rare-overlap retrieval and running the Docker stack are the most useful next steps.
