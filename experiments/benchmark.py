"""Offline benchmark for Resonance on the synthetic world's planted ground truth.

    uv run python experiments/benchmark.py

Every number written to experiments/results/benchmark.json comes from this run on this machine.
The ground truth is synthetic (planted twins, a rare-artist trio, cold-start users), so these
numbers say whether the engine recovers structure we put there on purpose, not how real people
would rate their matches.
"""

from __future__ import annotations

import json
import platform
import random
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packages" / "resonance" / "src"))

from resonance import synthetic  # noqa: E402
from resonance.evaluation.metrics import catalogue_coverage, exposure_gini  # noqa: E402
from resonance.retrieval.index import LatentFactorIndex  # noqa: E402

K = 10
DEPTH = 50


def rank_of(ranked: list[str], target: str) -> int | None:
    try:
        return ranked.index(target) + 1
    except ValueError:
        return None


def summarize(ranks: list[int | None]) -> dict:
    n = len(ranks)
    return {
        "queries": n,
        "hit@1": round(sum(1 for r in ranks if r == 1) / n, 3),
        "hit@10": round(sum(1 for r in ranks if r and r <= 10) / n, 3),
        f"mrr@{DEPTH}": round(sum(1 / r for r in ranks if r) / n, 3),
    }


def main() -> None:
    t0 = time.perf_counter()
    world = synthetic.load(ROOT / "datasets" / "synthetic" / "out")
    engine, _ = synthetic.to_engine(world)
    engine.rebuild()
    build_s = time.perf_counter() - t0
    truth = world.truth
    rng = random.Random(7)

    totals = {u: p.total_events for u, p in engine.profiles.items()}
    svd = LatentFactorIndex(engine.index, factors=32, seed=7)

    def candidates(uid: str) -> set[str]:
        return engine.eligible_candidates(uid, ())

    methods = {
        "random": lambda uid: rng.sample(sorted(candidates(uid)), min(DEPTH, len(candidates(uid)))),
        "popularity": lambda uid: sorted(candidates(uid), key=lambda u: (-totals.get(u, 0), u))[:DEPTH],
        "tfidf_artist_cosine": lambda uid: [u for u, _ in engine.index.search(engine.tfidf(uid), DEPTH, exclude=[uid]) if u in candidates(uid)],
        "svd_32": lambda uid: [u for u, _ in svd.search_user(uid, DEPTH, exclude=[uid]) if u in candidates(uid)],
        "resonance_no_graph": lambda uid: [r.user_id for r in engine.recommend(uid, k=DEPTH, use_graph=False)],
        "resonance_no_mmr": lambda uid: [r.user_id for r in engine.recommend(uid, k=DEPTH, mmr_lambda=1.0)],
        "resonance": lambda uid: [r.user_id for r in engine.recommend(uid, k=DEPTH)],
    }

    # twin recovery, both directions. Only viewers inside the vector index are used, so every
    # method answers the same queries (the SVD baseline can't embed users outside the index,
    # e.g. the non-discoverable demo persona).
    queries, skipped = [], 0
    for a, b in truth["twins"]:
        for q, tgt in ((a, b), (b, a)):
            if q in engine.index.pos and tgt in candidates(q):
                queries.append((q, tgt))
            else:
                skipped += 1
    twin = {}
    for name, fn in methods.items():
        twin[name] = summarize([rank_of(fn(q), tgt) for q, tgt in queries])

    # rare-artist trio: each member should find the other two
    rare = {}
    group = [u for u in truth["rare_group"] if u in engine.index.pos]
    for name in ("tfidf_artist_cosine", "svd_32", "resonance"):
        found = []
        for u in group:
            top = methods[name](u)[:K]
            others = set(group) - {u}
            found.append(len(others & set(top)) / max(1, len(others)))
        rare[name] = {"members": len(group), f"recall@{K}": round(statistics.mean(found), 3) if found else None}

    # cold start: favourites-only users still get matches, flagged by coverage
    cold = [u for u in truth["cold_start"] if u in engine.profiles]
    served, cov = 0, []
    for u in cold:
        recs = engine.recommend(u, k=K)
        if recs:
            served += 1
            cov.append(statistics.mean(r.coverage for r in recs))
    cold_start = {"users": len(cold), "served_share": round(served / max(1, len(cold)), 3), "mean_coverage": round(statistics.mean(cov), 3) if cov else None}

    # beyond accuracy over a fixed sample of viewers
    sample = rng.sample(sorted(u for u in engine.profiles if u in engine.index.pos), 150)
    population = sorted(engine.index.pos)
    beyond = {}
    for name in ("popularity", "tfidf_artist_cosine", "resonance_no_mmr", "resonance"):
        lists = [methods[name](u)[:K] for u in sample]
        beyond[name] = {"catalogue_coverage": round(catalogue_coverage(lists, len(population)), 3), "exposure_gini": round(exposure_gini(lists, population), 3)}

    # latency of a full recommend(k=10) call
    lat = []
    for u in sample[:100]:
        s = time.perf_counter()
        engine.recommend(u, k=K)
        lat.append((time.perf_counter() - s) * 1000)
    lat.sort()
    latency = {"calls": len(lat), "p50_ms": round(lat[len(lat) // 2], 1), "p95_ms": round(lat[int(len(lat) * 0.95) - 1], 1), "engine_build_s": round(build_s, 2)}

    out = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "machine": f"{platform.system()} {platform.machine()}, python {platform.python_version()}",
        "world": {"users": len(engine.profiles), "seed": truth["seed"], "reference_now": truth["reference_now"]},
        "model": engine.config.version,
        "twin_recovery": twin,
        "twin_queries_skipped": skipped,
        "rare_trio": rare,
        "cold_start": cold_start,
        "beyond_accuracy": beyond,
        "latency": latency,
    }
    dest = ROOT / "experiments" / "results"
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "benchmark.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
