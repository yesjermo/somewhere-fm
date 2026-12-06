from datetime import datetime, timedelta, timezone

import pytest

from resonance.evaluation.metrics import (
    catalogue_coverage,
    exposure_gini,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)
from resonance.features.profile import ListenEvent
from resonance.ranking.scoring import masked_score, mmr, reciprocal
from resonance.temporal.coincidence import benjamini_hochberg, find_coincidences, permutation_test

W = {"a": 0.5, "b": 0.3, "c": 0.2}


def test_masked_score_full_and_missing():
    full = masked_score({"a": 1.0, "b": 0.5, "c": 0.0}, W)
    assert full.score == pytest.approx(0.65) and full.coverage == pytest.approx(1.0)
    part = masked_score({"a": 1.0, "b": None, "c": None}, W)
    assert part.score == pytest.approx(1.0)  # normalised over available evidence
    assert part.coverage == pytest.approx(0.5)
    none = masked_score({"a": None}, W)
    assert none.score == 0.0 and none.coverage == 0.0 and none.low_confidence


def test_insufficient_evidence_flagged():
    r = masked_score({"c": 1.0}, W, min_coverage=0.5)
    assert r.low_confidence and r.coverage == pytest.approx(0.2)


def test_reciprocal_harmonic():
    assert reciprocal(0.8, 0.8) == pytest.approx(0.8)
    assert reciprocal(1.0, 0.0) == 0.0
    assert reciprocal(0.9, 0.3) == pytest.approx(2 * 0.27 / 1.2)
    assert reciprocal(0.9, 0.3) < (0.9 + 0.3) / 2  # punishes one-sided interest


def test_mmr_diversifies():
    items = ["x1", "x2", "y1"]
    rel = {"x1": 1.0, "x2": 0.95, "y1": 0.7}
    sim = lambda p, q: 1.0 if p[0] == q[0] else 0.0
    assert mmr(items, rel.get, sim, k=2, lam=1.0) == ["x1", "x2"]
    assert mmr(items, rel.get, sim, k=2, lam=0.5) == ["x1", "y1"]
    with pytest.raises(ValueError):
        mmr(items, rel.get, sim, k=2, lam=2)


def _ev(uid, track, minutes, off=0):
    base = datetime(2026, 3, 1, 12, tzinfo=timezone.utc)
    return ListenEvent(uid, track, "art", base + timedelta(minutes=minutes), off)


def test_coincidences_across_time_zones():
    # same UTC moment, listeners nine hours apart in local time
    a = [_ev("a", "t1", 0, off=540), _ev("a", "t2", 300, off=540)]
    b = [_ev("b", "t1", 6, off=-480), _ev("b", "t2", 900, off=-480)]
    found = find_coincidences(a, b, window=timedelta(minutes=10))
    assert len(found) == 1 and found[0].key == "t1" and found[0].delta_minutes == pytest.approx(6)


def test_permutation_detects_planted_synchrony():
    a = [_ev("a", f"t{i % 5}", i * 1440 + (i % 7) * 30) for i in range(80)]
    b = [_ev("b", e.track_id, (e.ts - a[0].ts).total_seconds() / 60 + 3) for e in a[:40]]
    res = permutation_test(a, b, window=timedelta(minutes=10), permutations=99)
    assert res.observed >= 40
    assert res.expected < res.observed
    assert res.p_value <= 0.05


def test_benjamini_hochberg():
    assert benjamini_hochberg([0.001, 0.2, 0.03, 0.5], alpha=0.05) == [True, False, False, False]
    assert benjamini_hochberg([]) == []
    assert all(benjamini_hochberg([0.01, 0.02, 0.03]))


def test_metrics():
    ranked = ["a", "b", "c", "d"]
    assert precision_at_k(ranked, {"a", "c"}, 2) == 0.5
    assert recall_at_k(ranked, {"a", "c"}, 4) == 1.0
    assert reciprocal_rank(ranked, {"c"}) == pytest.approx(1 / 3)
    assert ndcg_at_k(["a", "b"], {"a": 1.0, "b": 1.0}, 2) == pytest.approx(1.0)
    assert ndcg_at_k(["b", "a"], {"a": 2.0, "b": 0.0}, 2) < 1.0
    assert catalogue_coverage([["a"], ["a", "b"]], 4) == 0.5
    assert exposure_gini([["a"], ["a"]], ["a", "b"]) == pytest.approx(0.5)
    assert exposure_gini([["a"], ["b"]], ["a", "b"]) == pytest.approx(0.0)
