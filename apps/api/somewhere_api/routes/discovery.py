from __future__ import annotations

import random
import time
from collections import Counter
from datetime import datetime, timedelta, timezone

import networkx as nx
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from resonance.temporal.coincidence import find_coincidences, permutation_test
from somewhere_api.db import get_db
from somewhere_api.deps import assert_visible_target, current_user, require_user, viewer_id
from somewhere_api.models import tables as t
from somewhere_api.schemas.api import ExplorerIn
from somewhere_api.services.engine import service
from somewhere_api.views import recommendation_payload, rnd

router = APIRouter(prefix="/api/v1", tags=["discovery"])


def _visible_ids() -> list[str]:
    e = service.engine
    return sorted(u for u, el in e.eligibility.items() if el.visible and u in service.meta)


def _node(viewer: str, uid: str, rank: int | None = None) -> dict:
    card = service.card(uid)
    res = service.engine.score_parallel(viewer, uid) if uid != viewer else None
    return card | {
        "is_viewer": uid == viewer,
        "similarity": rnd(res.score) if res else None,
        "coverage": rnd(res.coverage) if res else None,
        "low_confidence": res.low_confidence if res else False,
        "rank": rank,
    }


@router.get("/network")
def network(limit: int = Query(60, ge=10, le=150), seed: int = Query(0, ge=0), viewer: str = Depends(viewer_id)) -> dict:
    """The living network: the viewer, their strongest matches and a sample of everyone else."""
    t0 = time.perf_counter()
    e = service.engine
    recs = e.recommend(viewer, k=min(12, limit // 3))
    ids = [r.user_id for r in recs]
    pool = [u for u in _visible_ids() if u not in ids and u != viewer and not e.is_blocked(viewer, u)]
    rng = random.Random(seed)
    rng.shuffle(pool)
    ids += pool[: max(0, limit - 1 - len(ids))]
    nodes = [_node(viewer, viewer)] + [_node(viewer, u, rank=i + 1 if i < len(recs) else None) for i, u in enumerate(ids)]
    edges = e.network_edges(ids, per_node=2, min_sim=0.08)
    for r in recs[:6]:
        edges.append({"source": viewer, "target": r.user_id, "similarity": rnd(r.similarity)})
    return {"viewer": viewer, "nodes": nodes, "edges": edges, "simulated": True, "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1)}


@router.get("/recommendations")
def recommendations(k: int = Query(10, ge=1, le=40), mode: str = Query("parallel", pattern="^(parallel|rare|opposites)$"), viewer: str = Depends(viewer_id)) -> dict:
    e = service.engine
    if mode == "parallel":
        recs = e.recommend(viewer, k=k)
        return {"mode": mode, "items": [recommendation_payload(viewer, r, explain=True) for r in recs]}
    if mode == "rare":
        recs = e.recommend(viewer, k=k * 2, weights={"rare": 1.0, "artist": 0.15}, rank_by="similarity")
        recs = sorted(recs, key=lambda r: -(r.components.get("rare") or 0))[:k]
        items = []
        for r in recs:
            p = recommendation_payload(viewer, r, explain=True)
            ex = e.explain(viewer, r.user_id)
            p["rare_overlaps"] = [{"name": x["name"], "listener_share": x["listener_share"]} for x in ex["rare_overlaps"]]
            items.append(p)
        return {"mode": mode, "items": items}
    # musical opposites: almost no shared artists, but similar rhythms and intentions
    me = e.profiles[viewer]
    rows = []
    for u in e.eligible_candidates(viewer):
        comps = e.parallel_components(viewer, u)
        if (comps["artist"] or 0) > 0.06 or comps["genre"] is None:
            continue
        habits, prefs = comps["habits"], comps["prefs"]
        parts = [(0.45, habits), (0.25, prefs), (0.30, 1 - comps["genre"])]
        have = [(w, s) for w, s in parts if s is not None]
        score = sum(w * s for w, s in have) / sum(w for w, _ in have)
        rows.append((score, u, comps))
    rows.sort(key=lambda x: (-x[0], x[1]))
    items = []
    for score, u, comps in rows[:k]:
        pk_a, pk_b = e.peak_bucket(me.hours), e.peak_bucket(e.profiles[u].hours)
        their_top = [e.name(a) for a in e.profiles[u].favourites[:3]]
        why = [f"you share almost no artists. they lean toward {', '.join(their_top)}."]
        if pk_a and pk_a == pk_b:
            why.append(f"but you both listen most {'after midnight' if pk_a == 'after midnight' else 'in the ' + pk_a}.")
        items.append({"user": service.card(u), "complement": rnd(score), "components": {k2: rnd(v) for k2, v in comps.items()}, "explanation": {"sentences": why}})
    return {"mode": mode, "items": items}


@router.get("/recommendations/daily")
def daily(viewer: str = Depends(viewer_id), db: Session = Depends(get_db)) -> dict:
    today = datetime.now(timezone.utc).date().isoformat()
    existing = db.scalar(select(t.Recommendation).where(t.Recommendation.viewer_id == viewer, t.Recommendation.mode == "daily", t.Recommendation.shown_on == today))
    e = service.engine
    if existing and existing.candidate_id in e.profiles and not e.is_blocked(viewer, existing.candidate_id):
        r = next((x for x in e.recommend(viewer, k=40, only=[existing.candidate_id])), None)
        if r:
            return {"date": today, "item": recommendation_payload(viewer, r, explain=True)}
    seen = set(db.scalars(select(t.Recommendation.candidate_id).where(t.Recommendation.viewer_id == viewer)).all())
    recs = [r for r in e.recommend(viewer, k=30, exclude=seen)]
    if not recs:
        return {"date": today, "item": None}
    r = recs[0]
    db.add(t.Recommendation(viewer_id=viewer, candidate_id=r.user_id, mode="daily", rank=1, similarity=r.similarity, mutual=r.mutual,
                            coverage=r.coverage, model_version=e.config.version, shown_on=today))
    db.commit()
    return {"date": today, "item": recommendation_payload(viewer, r, explain=True)}


@router.get("/connections/{target}/similarity")
def similarity(target: str, viewer: str = Depends(viewer_id)) -> dict:
    assert_visible_target(viewer, target)
    e = service.engine
    res = e.score_parallel(viewer, target)
    ab, ba = e.directional(viewer, target, res), e.directional(target, viewer, res)
    from resonance.ranking.scoring import reciprocal

    ex = e.explain(viewer, target, res)
    return {
        "user": service.card(target),
        "viewer": service.card(viewer),
        "similarity": rnd(res.score),
        "coverage": rnd(res.coverage),
        "low_confidence": res.low_confidence,
        "components": {k: rnd(v) for k, v in res.components.items()},
        "weights": e.config.parallel,
        "directional": {"viewer_to_them": rnd(ab), "them_to_viewer": rnd(ba)},
        "mutual": rnd(reciprocal(ab, ba)),
        "graph": {"adamic_adar": rnd(e.graph_affinity(viewer, target))},
        "explanation": ex,
        "model": e.config.version,
        "disclaimer": "musical similarity from listening data. it is not a prediction of friendship or romance.",
    }


@router.get("/connections/{target}/timeline")
def timeline(target: str, viewer: str = Depends(viewer_id)) -> dict:
    assert_visible_target(viewer, target)
    tl = service.engine.timeline(viewer, target)
    tl["user"] = service.card(target)
    tl["viewer"] = service.card(viewer)
    return tl


@router.get("/connections/{target}/coincidences")
def coincidences(target: str, window_minutes: int = Query(10, ge=1, le=120), viewer: str = Depends(viewer_id)) -> dict:
    assert_visible_target(viewer, target)
    a, b = service.events_by.get(viewer, []), service.events_by.get(target, [])
    if not a or not b:
        return {"available": False, "reason": "both listeners need imported listening history", "items": []}
    found = find_coincidences(a, b, window=timedelta(minutes=window_minutes))
    test = permutation_test(a, b, window=timedelta(minutes=window_minutes), permutations=199)
    cat = service.engine.catalog
    items = [{"track": cat.track_title.get(c.key, c.key), "artist": service.artist_display.get(cat.track_artist.get(c.key, ""), ""),
              "viewer_at": c.a_ts, "them_at": c.b_ts, "minutes_apart": round(c.delta_minutes, 1)} for c in found[:30]]
    unusual = test.p_value <= 0.01  # strict single-pair threshold; batch claims go through benjamini_hochberg
    return {
        "available": True, "window_minutes": window_minutes, "observed": test.observed, "expected_by_chance": round(test.expected, 2),
        "p_value": round(test.p_value, 4), "permutations": test.permutations, "unusual": unusual, "items": items,
        "note": "expected count comes from shifting one history by whole days (keeps daily rhythm, breaks synchrony).",
    }


@router.get("/connections/{target}/path")
def six_degrees(target: str, viewer: str = Depends(viewer_id)) -> dict:
    assert_visible_target(viewer, target)
    e = service.engine
    g = e.graph
    sources = [f"a:{a}" for a, _ in sorted(e.tfidf(viewer).items(), key=lambda kv: -kv[1])[:30] if g.has_node(f"a:{a}")]
    tgt = f"u:{target}"
    if not sources or not g.has_node(tgt):
        return {"path": [], "hops": None}
    sub = g.subgraph(n for n, d in g.nodes(data=True) if d.get("kind") in {"user", "artist"} and not (n.startswith("u:") and e.is_blocked(viewer, n[2:])))
    try:
        _, path = nx.multi_source_dijkstra(sub, set(sources), target=tgt, weight=lambda u, v, d: 1)
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return {"path": [], "hops": None}
    steps = [{"kind": "you", "label": "you"}]
    for n in path:
        if n.startswith("a:"):
            steps.append({"kind": "artist", "label": e.name(n[2:])})
        elif n == tgt:
            steps.append({"kind": "listener", "label": service.card(target)["alias"]})
        else:
            m = service.meta.get(n[2:], {})
            steps.append({"kind": "listener", "label": f"a listener in {m.get('country') or 'somewhere'}"})
    return {"path": steps, "hops": len(steps) - 1}


@router.get("/dna")
def dna(viewer: str = Depends(viewer_id)) -> dict:
    d = service.engine.dna(viewer)
    d["user"] = service.card(viewer)
    return d


@router.get("/dna/evolution")
def dna_evolution(viewer: str = Depends(viewer_id)) -> dict:
    d = service.engine.dna(viewer)
    return {"evolution": d["evolution"], "months_of_history": d["months_of_history"]}


@router.get("/dna/diversity")
def dna_diversity(viewer: str = Depends(viewer_id)) -> dict:
    m = service.engine.dna(viewer)["metrics"]
    return {k: m[k] for k in ("genre_diversity", "artist_diversity", "top5_concentration", "niche")}


@router.post("/dna/capsule", status_code=201)
def save_capsule(user: t.User = Depends(require_user), db: Session = Depends(get_db)) -> dict:
    d = service.engine.dna(user.id)
    snap = t.FeatureSnapshot(user_id=user.id, feature_version=service.engine.config.version, kind="time_capsule",
                             features={"genres": d["genres"], "artists": [a["name"] for a in d["artists"][:20]], "metrics": d["metrics"]})
    db.add(snap)
    db.commit()
    return {"id": snap.id, "created_at": snap.created_at.isoformat()}


@router.get("/dna/capsules")
def list_capsules(user: t.User = Depends(require_user), db: Session = Depends(get_db)) -> dict:
    now = service.engine.dna(user.id)
    now_artists = [a["name"] for a in now["artists"][:20]]
    out = []
    for s in db.scalars(select(t.FeatureSnapshot).where(t.FeatureSnapshot.user_id == user.id, t.FeatureSnapshot.kind == "time_capsule").order_by(t.FeatureSnapshot.created_at.desc())).all():
        then = s.features
        shifts = {g: round(now["genres"].get(g, 0) - then["genres"].get(g, 0), 4) for g in set(now["genres"]) | set(then["genres"])}
        out.append({"id": s.id, "created_at": s.created_at.isoformat(), "added": [a for a in now_artists if a not in then["artists"]],
                    "dropped": [a for a in then["artists"] if a not in now_artists],
                    "genre_shifts": dict(sorted(shifts.items(), key=lambda kv: -abs(kv[1]))[:6])})
    return {"capsules": out}


@router.post("/explorer/simulate")
def explorer(body: ExplorerIn, viewer: str = Depends(viewer_id)) -> dict:
    e = service.engine
    t0 = time.perf_counter()
    weights = {k: max(0.0, float(v)) for k, v in body.weights.items() if k in e.config.parallel} or dict(e.config.parallel)
    recs = e.recommend(viewer, k=body.k, weights=weights, mmr_lambda=body.mmr_lambda, pool=body.pool, use_graph=body.use_graph,
                       horizon_blend=body.horizon_blend, rank_by=body.rank_by)
    elapsed = (time.perf_counter() - t0) * 1000
    items = []
    for i, r in enumerate(recs):
        p = recommendation_payload(viewer, r)
        ex = e.explain(viewer, r.user_id)
        p["rank"] = i + 1
        p["why"] = ex["sentences"][:2]
        items.append(p)
    ids = [r.user_id for r in recs]
    edges = e.network_edges(ids, per_node=2, min_sim=0.05) + [{"source": viewer, "target": r.user_id, "similarity": rnd(r.similarity)} for r in recs]
    total = sum(weights.values()) or 1.0
    return {"items": items, "edges": edges, "viewer": service.card(viewer), "weights": {k: round(v / total, 4) for k, v in weights.items()},
            "elapsed_ms": round(elapsed, 1), "candidate_pool": body.pool}


@router.get("/catalog/artists")
def search_artists(q: str = Query(..., min_length=1, max_length=100), limit: int = Query(8, ge=1, le=20)) -> dict:
    return {"items": service.search_artists(q, limit)}


@router.get("/users/{target}")
def public_user(target: str, viewer: str = Depends(viewer_id)) -> dict:
    assert_visible_target(viewer, target)
    return service.card(target)


@router.get("/campus")
def campus(user: t.User | None = Depends(current_user), viewer: str = Depends(viewer_id)) -> dict:
    counts = Counter(service.meta[u]["university"] for u in _visible_ids() if service.meta[u].get("university"))
    mine = service.meta.get(viewer, {}).get("university")
    return {"mine": mine, "verified": False, "universities": [{"name": n, "listeners": c} for n, c in counts.most_common()]}


@router.get("/campus/members")
def campus_members(university: str = Query(..., min_length=2, max_length=128), k: int = Query(12, ge=1, le=40), viewer: str = Depends(viewer_id)) -> dict:
    members = [u for u in _visible_ids() if (service.meta[u].get("university") or "") == university.lower()]
    if not members:
        raise HTTPException(status_code=404, detail="no discoverable listeners at that university yet")
    recs = service.engine.recommend(viewer, k=k, only=members)
    return {"university": university.lower(), "listeners": len(members), "items": [recommendation_payload(viewer, r, explain=True) for r in recs]}


@router.get("/stats")
def stats() -> dict:
    w = service.world
    return {"listeners": len(service.engine.profiles), "simulated_listeners": len(w.users), "artists": len(w.artists), "tracks": len(w.tracks),
            "listening_events": len(w.events), "live_sessions_simulated": len(w.sessions), "model": service.engine.config.version,
            "reference_now": w.truth["reference_now"], "seed": w.truth["seed"]}
