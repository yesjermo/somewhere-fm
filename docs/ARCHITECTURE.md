# Architecture

```
 browser ──HTTP/WS──▶ apps/api (FastAPI) ──▶ services/engine.py ──▶ packages/resonance
    │                      │                                         (pure Python)
    │                      ├── SQLAlchemy ──▶ SQLite (dev) │ Postgres + pgvector
    │                      └── presence ───▶ in-memory │ Redis
    └── apps/web (Next.js 16, client components, TanStack Query, zustand)
```

The three layers stay independent:

1. **Maths:** `packages/resonance`. It knows nothing about HTTP or databases. It takes profiles, eligibility and config, and returns scores, explanations and rankings.
2. **Business logic:** `apps/api`. It handles who may see whom, consent, rate limits, persistence and sessions.
3. **Presentation:** `apps/web`. It renders, animates and keeps local drafts.

## Engine (`packages/resonance`)

| Module | Responsibility |
| --- | --- |
| `features/profile.py`, `normalize.py` | Build user profiles from events: decayed artist vectors (30/180/730-day), genre and hour distributions, monthly genre series |
| `features/rarity.py` | Artist IDF and TF-IDF weights |
| `similarity/vectors.py` | Cosine, weighted Jaccard, Jensen–Shannon, evenness |
| `temporal/` | Exponential decay, DTW with a Sakoe–Chiba band, coincidence counting with a permutation test and Benjamini–Hochberg |
| `retrieval/index.py` | Exact sparse cosine search (SciPy CSR). pgvector ANN is the production path |
| `graph/network.py` | User–artist–genre graph (NetworkX), personalised PageRank retrieval, Adamic–Adar, shortest path, Louvain |
| `ranking/scoring.py` | Masked weighted score with coverage, reciprocal harmonic mean, MMR |
| `engine.py` | `Resonance` facade: recommend, explain, timeline, coincidences, path, DNA |
| `live.py` | Midnight session matching |
| `wrapped.py` | Wrapped twin finder: normalise typed card fields, score clues against facts in both directions |
| `synthetic.py` | Deterministic synthetic world (seed 20261201) with planted twins, a rare trio and cold-start users |
| `config.py` + `config/weights.v1.json` | Versioned weights and parameters |

Recommendation runs in four stages:

1. Retrieve candidates by vector search, graph PPR and a genre fallback.
2. Filter them through eligibility (visible, not blocked).
3. Score each candidate in both directions.
4. Combine with the harmonic mean, then re-rank with MMR for diversity.

## API (`apps/api/somewhere_api`)

- `routes/` holds thin handlers:
  - `account` covers demo start, onboarding, me, preferences and export/delete.
  - `discovery` covers network, recommendations, connections, DNA, explorer, catalogue, campus and stats.
  - `sessions` is Midnight.
  - `social` covers postcards, save, archive, feedback, block and report.
  - `imports` handles CSV/JSON import.
  - `wrapped` covers the wrapped twin card (`/wrapped/me`), its matches and the board.
  - `ws` serves presence, discovery and notifications.
- `services/` holds `engine.py` (singleton engine and synthetic world loading), `imports.py` (parse and preview) `presence.py` (memory or Redis) and `wrapped.py` (simulated wrapped cards, built in memory with seed 2026 and never stored).
- `middleware/core.py` does request IDs, rate limiting and security headers.
- Auth is an opaque bearer token per local account. There are no passwords, because there is no real sign-in yet.
- `models/tables.py` defines users, profiles, artists, genres, artist_genres, tracks, listening_events, user_preferences, feature_snapshots, user_embeddings, recommendations, match_explanations, listening_sessions, connections, postcards, feedback_events, blocks, reports, consents, imports, model_versions and wrapped_cards (one per user per year).
- Migrations live in `migrations/versions` (initial schema, then wrapped cards). The pgvector column is created only when the extension is available. Both directions were verified on Postgres 16 and SQLite.

The synthetic world is loaded from `datasets/synthetic/out` when the API starts. Accounts created in the app are stored in the database and added to the engine at runtime. Demo accounts older than a week are cleared when the server restarts.

## Web (`apps/web`)

- **App Router, client components.** Each page fetches through `lib/api.ts`, using TanStack Query keyed by token.
- **Network canvas.** `lib/network/engine.ts` runs d3-force on a `<canvas>`, with hit-testing, selection, reveal animation and pulse. `components/network/NetworkCanvas.tsx` wraps it and renders a hidden button list for keyboard and screen-reader users.
- **State.** `stores/session.ts` (zustand persist) holds the token, onboarding draft, reveal and settings.
- **Reduced motion.** It follows the system preference unless overridden in settings, via `hooks/useSessionTools.ts`.
- **Midnight.** It switches the theme via `data-theme="midnight"` and uses the same canvas engine.
- **OCR.** `tesseract.js` runs in the browser. Only the parsed text lines are sent.
- **Design tokens.** They live in `packages/design-system/tokens.css`: warm white `#F8F8F4`, violet `#7954EC`, Geist and IBM Plex Mono.

## Deployment

Not deployed. `docker-compose.yml` and `infrastructure/*.Dockerfile` describe a local stack, but they haven't been run. CI is in `.github/workflows/ci.yml`; it runs pytest, a SQLite migration, typecheck, lint, vitest and the build. It needs no secrets.
