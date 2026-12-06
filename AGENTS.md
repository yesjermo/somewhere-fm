# Working on Somewhere.fm

Read this before changing anything. It applies to people and coding agents alike.

## Map

- `packages/resonance` is the engine. It's pure Python and must stay importable without FastAPI or a database. Formulas are documented in [docs/RESONANCE.md](docs/RESONANCE.md).
- `apps/api` is FastAPI in layers: `routes/` → `services/` → `models/`, with schemas in `schemas/api.py`. The engine is loaded once, in `services/engine.py`.
- `apps/web` is Next.js 16 with the App Router. Pages live in `app/`, shared pieces in `components/`, and client state in `stores/` (zustand). This Next.js version differs from older ones, so read [apps/web/AGENTS.md](apps/web/AGENTS.md) first.
- Brand: the logo artwork is data in `apps/web/lib/brand.ts`, and `npm --prefix apps/web run brand:icons` generates the masters in `packages/design-system/brand/` and every icon from it. Usage rules are in [docs/BRAND.md](docs/BRAND.md).
- `migrations/` holds Alembic migrations. Every schema change ships with one, and its downgrade must work.

## Commands

| What | Command |
| --- | --- |
| install | `uv sync --all-packages` and `npm --prefix apps/web install` |
| synthetic data | `uv run python scripts/generate_synthetic.py` |
| api | `uv run --directory apps/api uvicorn somewhere_api.main:app --port 8000` |
| web | `npm --prefix apps/web run dev` |
| python tests | `uv run pytest -q packages/resonance/tests apps/api/tests` |
| web checks | `npm --prefix apps/web run typecheck`, `run lint`, `test` |
| e2e | `npm --prefix apps/web run test:e2e` (servers running) |
| benchmark | `uv run python experiments/benchmark.py` |

## Rules

1. **Never commit secrets.** `.env*` is ignored apart from `.env.example`, which holds placeholders only.
2. **Fixtures are synthetic.** Never add real people's listening data, names or contact details.
3. **Be honest about integrations.** Something that doesn't work (provider sign-in, campus verification, contact exchange) is labelled unavailable in the UI and the docs.
4. **Don't fabricate numbers.** Benchmark figures in the docs come from `experiments/results/benchmark.json`. Re-run the benchmark when the engine changes.
5. **No audio handling.** Don't scrape, download, redistribute or synchronise playback.
6. **Weights are config.** Change `packages/resonance/config/weights.v*.json` by adding a new version file. Don't edit a version in place.
7. **Safety first.** Blocked users never appear anywhere. Hidden or non-discoverable users never enter the graph. Every reveal is opt-in, and users must be 18 or older.
8. **Accessibility.** The network canvas always has a list-view equivalent. Respect `prefers-reduced-motion` and the in-app motion setting.
9. **Web rendering.** Don't call `Date.now()` or `Math.random()` while a client component renders, and wrap navigation hooks in `<Suspense>`.
10. **Keep [docs/PROGRESS.md](docs/PROGRESS.md) current** when you finish or drop something.
