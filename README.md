<p align="center">
  <a href="https://somewhere-fm.onrender.com">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="packages/design-system/brand/lockup-midnight.svg">
      <img src="packages/design-system/brand/lockup.svg" alt="somewhere.fm" width="420">
    </picture>
  </a>
</p>

<h3 align="center"><i>someone, somewhere, listens like you.</i></h3>

<p align="center">
  <a href="https://github.com/yesjermo/somewhere-fm/actions/workflows/ci.yml"><img src="https://github.com/yesjermo/somewhere-fm/actions/workflows/ci.yml/badge.svg" alt="ci"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-7954EC.svg" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/python-3.12%2B-3FA7E8?logo=python&logoColor=white" alt="Python 3.12+">
  <img src="https://img.shields.io/badge/FastAPI-4CC47A?logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/Next.js-16-222222?logo=nextdotjs&logoColor=white" alt="Next.js 16">
  <img src="https://img.shields.io/badge/React-19-FF7FAF?logo=react&logoColor=white" alt="React 19">
  <img src="https://img.shields.io/badge/status-prototype-FF8A4C" alt="Prototype">
  <a href="https://somewhere-fm.onrender.com"><img src="https://img.shields.io/badge/live%20app-onrender-4CC47A" alt="Live app"></a>
  <a href="https://yesjermo.github.io/somewhere-fm/"><img src="https://img.shields.io/badge/project%20page-live-B06BEB" alt="Project page"></a>
</p>

<p align="center">
  <b><a href="https://somewhere-fm.onrender.com">try the live app</a></b> · <a href="https://yesjermo.github.io/somewhere-fm/">project page</a> · <a href="docs/PROGRESS.md">what works</a><br>
  <sub>free host: the first visit after a quiet spell takes up to a minute to wake</sub>
</p>

<p align="center">
  <img src="site/img/network.webp" alt="The home screen: a network of listeners, with lines showing resonance between them" width="860">
</p>

Somewhere.fm is a music social discovery app. It finds the people whose listening looks like yours, explains why with plain numbers, and gives you slow, low-pressure ways to say hello. The matching engine is called **Resonance**.

Two features carry the product:

- **Parallel Lives** pairs you with a daily stranger whose listening history runs alongside yours. You get a side-by-side timeline, the rare artists you share, and the months you found the same music.
- **Midnight Radio** shows who is listening right now. Check in with what's playing and see live listeners near your mood.

Every listener gets a **shareable profile page**, and Midnight Radio lists the **people near you**: in your city, in other cities, or anyone with the same taste.

There's also a **wrapped twin finder**. Type in what your year-end twin card said, plus what it would say about you. It checks every posted card in both directions, because twin cards don't always point back.

Everything else supports those two: Music DNA (fingerprint, listening clock, evolution, posters), postcards, campus circles, the archive, and an explorer that shows the maths.

> **Status: prototype.** Every person in the demo network is synthetic. **Sign in with Spotify** works once the server has Spotify app credentials ([docs/DEPLOY.md](docs/DEPLOY.md)). Other music services, campus verification and contact exchange are not built. See [docs/PROGRESS.md](docs/PROGRESS.md) for what works and what doesn't.

## a look around

<table>
  <tr>
    <td width="50%"><img src="site/img/parallel.webp" alt="Parallel Lives: today's stranger with a resonance score and the reasons for it"><br><sub><b>parallel lives</b> · a daily stranger whose history runs alongside yours</sub></td>
    <td width="50%"><img src="site/img/midnight.webp" alt="Midnight Radio: a dark map of live listeners with a check-in panel"><br><sub><b>midnight radio</b> · who is listening right now</sub></td>
  </tr>
  <tr>
    <td><img src="site/img/nearby.webp" alt="Midnight Radio's people near you list, on the same taste tab"><br><sub><b>people near you</b> · your city, other cities, or the same taste</sub></td>
    <td><img src="site/img/profile.webp" alt="A shareable profile page with top artists and how you compare"><br><sub><b>profile pages</b> · a shareable link at <code>/u/&lt;handle&gt;</code></sub></td>
  </tr>
  <tr>
    <td><img src="site/img/wrapped.webp" alt="The wrapped twin finder: your card, who it could be, and the board"><br><sub><b>wrapped twin finder</b> · checks twin cards in both directions</sub></td>
    <td><img src="site/img/dna.webp" alt="Music DNA: a petal fingerprint of genres"><br><sub><b>music dna</b> · your fingerprint, clock and posters</sub></td>
  </tr>
</table>

<p align="center">
  <img src="site/img/phone-network.webp" alt="The listener network on a phone" width="220">
  <img src="site/img/phone-profile.webp" alt="A profile page on a phone" width="220">
  <img src="site/img/phone-wrapped.webp" alt="The wrapped twin finder on a phone" width="220">
</p>

<sub>every listener in these screenshots is simulated.</sub>

## layout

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

## run it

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

## host it

`render.yaml` deploys the whole app as one free Render web service, built from `infrastructure/app.Dockerfile`. [docs/DEPLOY.md](docs/DEPLOY.md) covers the deploy, the free plan's limits, and setting up Spotify sign-in.

## test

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

## ground rules

- Somewhere.fm doesn't scrape, download, redistribute or synchronise audio. It only works with listening metadata the user supplies.
- Screenshot imports are read in the browser, and the image never leaves it.
- Integrations that don't exist are shown as unavailable, not faked.
- Matching weights live in a versioned file (`packages/resonance/config/weights.v1.json`) and are experimental.
