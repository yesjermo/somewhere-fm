from datetime import datetime, timedelta, timezone

import pytest

from resonance import synthetic
from resonance.engine import Eligibility, Resonance
from resonance.features.profile import (
    Catalog,
    ExplicitPrefs,
    ListenEvent,
    build_profile_from_events,
    build_profile_from_favourites,
)
from resonance.live import LiveSession, match_sessions

NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)
HL = {"recent": 30, "medium": 180, "long": 730}


@pytest.fixture(scope="module")
def world_engine():
    world = synthetic.generate(n_users=160, n_artists=220, seed=11, n_twins=6, n_cold=10)
    engine, events = synthetic.to_engine(world)
    return world, engine, events


def _catalog():
    return Catalog(
        artist_name={f"a{i}": f"artist {i}" for i in range(12)},
        artist_genres={f"a{i}": ["g1" if i < 6 else "g2"] for i in range(12)},
        track_title={f"t{i}": f"track {i}" for i in range(12)},
        track_artist={f"t{i}": f"a{i}" for i in range(12)},
    )


def _events(uid, artists, months=6, off=0, hour=1):
    out = []
    for m in range(months):
        for k, a in enumerate(artists):
            ts = datetime(2026, 5 + m // 12, 1 + k, hour, tzinfo=timezone.utc) + timedelta(days=30 * m)
            out.append(ListenEvent(uid, "t" + a[1:], a, ts - timedelta(minutes=off), off))
    return out


def _engine(profiles, elig=None):
    e = Resonance(catalog=_catalog())
    for p in profiles:
        e.add_profile(p, (elig or {}).get(p.user_id))
    e.rebuild()
    return e


def test_identical_profiles_score_one():
    cat = _catalog()
    p1 = build_profile_from_events("x", _events("x", ["a1", "a2", "a3"]), cat, NOW, HL)
    p2 = build_profile_from_events("y", _events("y", ["a1", "a2", "a3"]), cat, NOW, HL)
    e = _engine([p1, p2])
    r = e.score_parallel("x", "y")
    assert r.components["artist"] == pytest.approx(1.0)
    assert r.components["genre"] == pytest.approx(1.0)
    assert r.components["history"] == pytest.approx(1.0)


def test_disjoint_profiles_score_low():
    cat = _catalog()
    p1 = build_profile_from_events("x", _events("x", ["a1", "a2"]), cat, NOW, HL)
    p2 = build_profile_from_events("y", _events("y", ["a7", "a8"], hour=15), cat, NOW, HL)
    e = _engine([p1, p2])
    r = e.score_parallel("x", "y")
    assert r.components["artist"] == 0.0 and r.components["rare"] == 0.0
    assert r.components["genre"] == pytest.approx(0.0)
    assert r.score < 0.2


def test_duplicate_records_are_ignored():
    cat = _catalog()
    evs = _events("x", ["a1"], months=3)
    p1 = build_profile_from_events("x", evs, cat, NOW, HL)
    p2 = build_profile_from_events("x", evs + evs, cat, NOW, HL)
    assert p1.total_events == p2.total_events == 3
    assert p1.artist == p2.artist


def test_time_zone_local_hours():
    cat = _catalog()
    # 01:00 local in tokyo is 16:00 utc the previous day
    p = build_profile_from_events("x", _events("x", ["a1"], off=540, hour=1), cat, NOW, HL)
    assert p.hours is not None and p.hours[1] == pytest.approx(1.0)


def test_cold_start_missing_history_uses_available_evidence():
    cat = _catalog()
    prefs = ExplicitPrefs(frozenset({"new friends"}), frozenset({"english"}), frozenset({"after midnight"}))
    manual = build_profile_from_favourites("m", ["a1", "a2"], ["t3"], cat, prefs)
    hist = build_profile_from_events("h", _events("h", ["a1", "a2", "a3"]), cat, NOW, HL, prefs)
    e = _engine([manual, hist])
    r = e.score_parallel("m", "h")
    assert r.components["history"] is None  # no history -> missing, not zero
    assert 0 < r.coverage < 1
    assert r.score > 0.5
    assert manual.artist["a3"] == 1.0  # favourite track implies its artist


def test_empty_profile_is_safe():
    cat = _catalog()
    empty = build_profile_from_favourites("e", [], [], cat)
    other = build_profile_from_events("o", _events("o", ["a1"]), cat, NOW, HL)
    e = _engine([empty, other])
    r = e.score_parallel("e", "o")
    assert r.score == 0.0 and r.low_confidence


def test_blocked_and_invisible_users_never_recommended(world_engine):
    world, engine, _ = world_engine
    uid = world.truth["twins"][0][0]
    twin = world.truth["twins"][0][1]
    assert twin in [r.user_id for r in engine.recommend(uid, k=10)]
    engine.block(uid, twin)
    assert twin not in [r.user_id for r in engine.recommend(uid, k=50)]
    engine.blocks.clear()
    engine.set_eligibility(twin, Eligibility(discoverable=False))
    assert twin not in [r.user_id for r in engine.recommend(uid, k=50)]
    engine.set_eligibility(twin, Eligibility())
    engine.rebuild()


def test_planted_twins_recovered(world_engine):
    world, engine, _ = world_engine
    ranks = []
    for a, b in world.truth["twins"]:
        ids = [r.user_id for r in engine.recommend(a, k=5)]
        ranks.append(b in ids)
    assert sum(ranks) / len(ranks) >= 0.8


def test_rare_overlap_rewarded(world_engine):
    world, engine, _ = world_engine
    g = world.truth["rare_group"]
    rare = set(world.truth["rare_artists"])
    shared = {s["artist_id"] for s in engine.shared_artists(g[0], g[1])}
    assert rare <= shared
    assert all(engine.rarity.idf(a) >= engine.rarity.idf("a-slowdive") for a in rare)


def test_ranking_is_reproducible(world_engine):
    world, engine, _ = world_engine
    uid = world.users[5]["id"]
    first = [r.user_id for r in engine.recommend(uid, k=10)]
    second = [r.user_id for r in engine.recommend(uid, k=10)]
    assert first == second
    world2 = synthetic.generate(n_users=160, n_artists=220, seed=11, n_twins=6, n_cold=10)
    assert world2.events[:50] == world.events[:50]


def test_directional_scores_and_reciprocity(world_engine):
    _, engine, _ = world_engine
    a, b = "demo-you", "demo-mei"
    res = engine.score_parallel(a, b)
    ab, ba = engine.directional(a, b, res), engine.directional(b, a, res)
    assert 0 <= ab <= 1 and 0 <= ba <= 1
    rec = next(r for r in engine.recommend(a, k=10) if r.user_id == b)
    assert rec.mutual <= max(ab, ba) + 1e-9


def test_explanations_only_cite_real_records(world_engine):
    _, engine, _ = world_engine
    ex = engine.explain("demo-you", "demo-mei")
    pa, pb = engine.profiles["demo-you"], engine.profiles["demo-mei"]
    for s in ex["shared_artists"]:
        assert s["artist_id"] in pa.artist_long and s["artist_id"] in pb.artist_long
    for c in ex["discovery_coincidences"]:
        assert pa.first_listen[c["artist_id"]] == pb.first_listen[c["artist_id"]] == c["month"]
    assert ex["sentences"]


def test_timeline_links_are_consistent(world_engine):
    _, engine, _ = world_engine
    tl = engine.timeline("demo-you", "demo-mei")
    assert tl["has_history"] and tl["alignment"]
    for link in tl["links"]:
        assert link["exact"] == (link["a_month"] == link["b_month"])


def test_dna_metrics_bounded(world_engine):
    _, engine, _ = world_engine
    d = engine.dna("demo-you")
    for k, v in d["metrics"].items():
        if v is not None and k != "discoveries_per_month":
            assert 0.0 <= v <= 1.0, k
    assert d["archetype"]["disclaimer"]
    assert abs(sum(d["hours"]) - 1.0) < 1e-3


def test_network_edges_respect_blocks(world_engine):
    world, engine, _ = world_engine
    ids = [u["id"] for u in world.users[:40]]
    edges = engine.network_edges(ids)
    assert edges and all(0 < e["similarity"] <= 1.0 + 1e-9 for e in edges)
    a, b = edges[0]["source"], edges[0]["target"]
    engine.block(a, b)
    assert not any({e["source"], e["target"]} == {a, b} for e in engine.network_edges(ids))
    engine.blocks.clear()


def test_live_matching_modes(world_engine):
    _, engine, _ = world_engine
    mk = lambda sid, uid, track, artist, mood, region, hour: LiveSession(sid, uid, track, artist, track, artist, frozenset({"shoegaze"}), mood, region, hour)
    me = mk("s0", "demo-you", "k1", "slowdive", "calm", "united states", 1)
    others = [
        mk("s1", "demo-mei", "k1", "slowdive", "calm", "japan", 2),
        mk("s2", "u0001", "k2", "slowdive", "restless", "united states", 14),
        mk("s3", "u0002", "k3", "lamp", None, "japan", 3),
    ]
    assert [s.session_id for s, _ in match_sessions(engine, me, others, "same_song")] == ["s1"]
    assert {s.session_id for s, _ in match_sessions(engine, me, others, "same_artist")} == {"s1", "s2"}
    assert {s.session_id for s, _ in match_sessions(engine, me, others, "after_midnight")} == {"s1", "s3"}
    assert {s.session_id for s, _ in match_sessions(engine, me, others, "somewhere_else")} == {"s1", "s3"}
    top = match_sessions(engine, me, others, "same_frequency")
    assert top[0][0].session_id == "s1"
    with pytest.raises(ValueError):
        match_sessions(engine, me, others, "nope")
