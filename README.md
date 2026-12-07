# Somewhere.fm

[![ci](https://github.com/yesjermo/somewhere-fm/actions/workflows/ci.yml/badge.svg)](https://github.com/yesjermo/somewhere-fm/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-7954EC.svg)](LICENSE)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3FA7E8?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-4CC47A?logo=fastapi&logoColor=white)
![Next.js 16](https://img.shields.io/badge/Next.js-16-222222?logo=nextdotjs&logoColor=white)
![React 19](https://img.shields.io/badge/React-19-FF7FAF?logo=react&logoColor=white)
![Prototype](https://img.shields.io/badge/status-local%20prototype-FF8A4C)
[![Live app](https://img.shields.io/badge/live%20app-onrender-4CC47A)](https://somewhere-fm.onrender.com)
[![Project page](https://img.shields.io/badge/project%20page-live-B06BEB)](https://yesjermo.github.io/somewhere-fm/)

*Someone, somewhere, listens like you.*

**Live app: https://somewhere-fm.onrender.com** (free host: the first visit after a quiet spell takes up to a minute to wake)  
**Project page: https://yesjermo.github.io/somewhere-fm/**

Somewhere.fm is a music social discovery app. It finds the people whose listening looks like yours, explains why with plain numbers, and gives you slow, low-pressure ways to say hello. The matching engine is called **Resonance**.

Two features carry the product:

- **Parallel Lives** pairs you with a daily stranger whose listening history runs alongside yours. You get a side-by-side timeline, the rare artists you share, and the months you found the same music.
- **Midnight Radio** shows who is listening right now. Check in with what's playing and see live listeners near your mood.

There's also a **wrapped twin finder**. Type in what your year-end twin card said, plus what it would say about you. It checks every posted card in both directions, because twin cards don't always point back.

Everything else supports those two: Music DNA (fingerprint, listening clock, evolution, posters), postcards, campus circles, the archive, and an explorer that shows the maths.

> **Status: prototype.** Every person in the demo network is synthetic. **Sign in with Spotify** works once the server has Spotify app credentials ([docs/DEPLOY.md](docs/DEPLOY.md)). Other music services, campus verification and contact exchange are not built. See [docs/PROGRESS.md](docs/PROGRESS.md) for what works and what doesn't.

## Layout

```
apps/api                FastAPI service (somewhere_api)
apps/web                Next.js 16 app
packages/resonance      matching engine (pure Python, no web dependencies)
packages/design-system  CSS tokens
packages/shared-types   TypeScript API types
migrations              Alembic
scripts                 synthetic world generator
experiments             benchmark harness and results
docs                    product, architecture, engine, roadmap, progress, brand
infrastructure          Dockerfiles
```

## Run it

You need Python 3.12 with [uv](https://docs.astral.sh/uv/) and Node 22.

```bash
uv sync --all-packages
```

```bash
uv run python scripts/generate_synthetic.py
```

```bash
uv run --directory apps/api uvicorn somewhere_api.main:app --port 8000
```

In a second terminal:

```bash
npm --prefix apps/web install
```

```bash
npm --prefix apps/web run dev
```

Open http://localhost:3000. You start out browsing as a prepared demo listener. Press **find my twin** to go through onboarding and get your own matches.

The API uses SQLite at `apps/api/somewhere.db` unless `DATABASE_URL` is set. For Postgres, install the driver with `uv sync --all-packages --all-extras` and run `uv run alembic upgrade head`. All variables are listed in [.env.example](.env.example).

`docker compose up` describes the full stack (Postgres with pgvector, Redis, API, web), but it hasn't been run yet. Docker wasn't available on the development machine.

## Host it

`render.yaml` deploys the whole app as one free Render web service, built from `infrastructure/app.Dockerfile`. [docs/DEPLOY.md](docs/DEPLOY.md) covers the deploy, the free plan's limits, and setting up Spotify sign-in.

## Test

```bash
uv run pytest -q packages/resonance/tests apps/api/tests
```

```bash
npm --prefix apps/web test
```

```bash
npm --prefix apps/web run test:e2e
```

The end-to-end tests expect both servers to be running. Set `BASE_URL` if the web app isn't on port 3000.

```bash
uv run python experiments/benchmark.py
```

The benchmark writes `experiments/results/benchmark.json`. [docs/BENCHMARKS.md](docs/BENCHMARKS.md) explains the results.

## Ground rules

- Somewhere.fm doesn't scrape, download, redistribute or synchronise audio. It only works with listening metadata the user supplies.
- Screenshot imports are read in the browser, and the image never leaves it.
- Integrations that don't exist are shown as unavailable, not faked.
- Matching weights live in a versioned file (`packages/resonance/config/weights.v1.json`) and are experimental.
