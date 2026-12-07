# Progress

This is a shared tracker, so any person or agent can pick the work up. Update it when you finish or drop something.

_Last updated 2026-12-06._

## Where things stand

The full local prototype runs: engine, API, and every page in the web app. It is tracked in a local git repository with no remote, and nothing is deployed.

### Verified
- **Python.** 53 tests pass (`uv run pytest -q packages/resonance/tests apps/api/tests`).
- **Web unit tests.** 17 vitest tests pass.
- **Web end to end.** 10 Playwright tests pass: 5 specs on desktop and on Pixel 7, against the dev servers.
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

### Wrapped twin finder (2026-12-06)
- Engine `resonance/wrapped.py`, table `wrapped_cards` with migration `9b56721868a0` (up and down checked on SQLite), routes under `/api/v1/wrapped`, page `/wrapped`, and nav entries on desktop and mobile.
- The board starts with 156 simulated cards: reciprocal, one-way, and twins who never posted. The demo listener's card points at mei, and mei's points back.
- Tests: 6 engine and 2 API tests, 2 unit tests, and 1 e2e spec on desktop and mobile. Posting, matching and the poster were checked in the browser at desktop and 375px width.
- Screenshot reading: `parseWrappedTwin` in `apps/web/lib/ocr.ts` turns tesseract.js text into suggested fields, matched by label ("joined", "top artists", "top genre") or by shape ("27 years old", "March 2017"). Each field is ticked or unticked before it fills the form, and the image stays in the browser. 4 unit tests; checked in the browser with a made-up card drawn on a canvas, where all 7 fields were read correctly.
- Not done: checking against real Wrapped twin screenshots. The real card layout is unknown, so the parser may miss fields on it.

### Spotify sign-in and hosting (2026-12-06)
- Sign in with Spotify, or connect it to an existing profile: Authorization Code with PKCE, read-only scopes, a one-time import of top artists, top songs and the last 50 plays, and the token thrown away. New accounts start private with a generic alias, and 18+ is confirmed first. Off until `SPOTIFY_CLIENT_ID` is set.
- Verified: tests against a fake Spotify (sign-in, re-sign-in without duplicate plays, connect, account already linked, denied, expired). A configured local server redirected the browser to Spotify's real authorize page.
- Not verified: a real Spotify account signing in. That needs the owner's Spotify app.
- One-container deploy (`infrastructure/app.Dockerfile`, `start.sh`, `render.yaml`): FastAPI on the public port proxies pages to Next.js. Verified natively with a production web build behind the proxy (pages, API, websocket, Spotify handoff). The Docker image itself hasn't been built, because Docker isn't installed on the development machine.

### Profile pages and people nearby (2026-12-06)
- Every member gets a link name (`/u/<handle>`), made from their alias plus four digits and editable in settings. Simulated listeners use their id. Migration `c3d1a7e5b912`.
- `/u/<handle>` shows a shareable page: top artists and genres, how you compare (for signed-in viewers), their closest listener, and buttons to share or send a postcard. Private, hidden or blocked people return 404; your own private page stays visible to you.
- Midnight Radio has a "people near you" list with three tabs: your city, other cities, and same taste (`GET /api/v1/nearby`). Each entry opens that person's page.
- Covered by `test_profile_pages_handles_and_visibility` and `test_nearby_scopes`.
- Review fixes: aliases starting with a reserved word (demo, admin, …) fall back to `listener-NNNN`; a handle is only ever filled once, so parallel `/me` calls can't disagree; university stays off public pages unless set to "everyone"; the demo persona's page is a 404 (`test_handle_edge_cases_and_university_visibility`).

### Logo (2026-12-06)
- Cartoon logo: a doodle mascot (two listeners sharing earbuds, the cable making a heart) and a multicolour hand-lettered wordmark. It replaced a first, minimal "s" mark the same day. The artwork lives as data in `apps/web/lib/brand.ts`. Used in the header and on the DNA and wrapped posters. It also covers the favicon (svg and ico), Apple icon, PWA manifest icons and a social preview image, all generated from the masters by `brand:icons`. See [BRAND.md](BRAND.md).
- Checked in the browser: day, midnight and mobile headers, the DNA poster and the served icon routes.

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
