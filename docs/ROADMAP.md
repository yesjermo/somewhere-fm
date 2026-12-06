# Roadmap

An implementation checklist. `[x]` means done and verified locally; `[ ]` means not done.

## Foundation
- [x] uv workspace (engine + API), Next.js 16 app, shared tokens and types
- [x] SQLAlchemy models and Alembic migration (SQLite + Postgres 16, up and down)
- [x] Deterministic synthetic world with planted ground truth
- [x] CI workflow (pytest, migration, typecheck, lint, vitest, build)
- [ ] Docker compose stack run end to end
- [ ] Load `.env` automatically (currently plain environment variables)

## Engine
- [x] Decay, rarity, cosine, weighted Jaccard, JS, DTW, masking, reciprocity, MMR
- [x] Vector + graph + fallback retrieval
- [x] Coincidence permutation test, BH correction, six degrees, Louvain communities
- [x] Benchmark against random, popularity, TF-IDF and SVD baselines
- [ ] Recover rare-overlap clusters (rare trio recall is 0)
- [ ] pgvector ANN retrieval in place of in-process search
- [ ] Fit weights to feedback events once there is real, consented data

## Product
- [x] Network home with info panel, controls and list view
- [x] Six-step onboarding with saved draft, plus match reveal and empty state
- [x] Parallel Lives, connection page, dual timeline
- [x] Midnight Radio with live sessions and WebSockets
- [x] Music DNA views and posters in three sizes
- [x] Postcards, archive, campus (unverified), explorer, profile, settings, about, demo
- [x] CSV/JSON import and in-browser screenshot OCR
- [x] Wrapped twin finder (both-direction card matching, board, story poster)
- [x] Read the wrapped twin card from a screenshot (in-browser OCR, reviewed before use)
- [ ] Contact handle exchange after an accepted postcard
- [ ] Campus verification by email domain
- [ ] Concert buddy
- [ ] Music provider OAuth (Spotify, Last.fm, Apple Music), after credentials and their review
- [ ] Push notifications

## Before any public launch
- [ ] Real authentication (passkeys or email links)
- [ ] Moderation workflow for reports
- [ ] Privacy policy, terms, age assurance review
- [ ] Security review and load test
- [ ] Explicit authorisation to deploy
