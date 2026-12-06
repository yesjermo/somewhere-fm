import math

import pytest

from resonance.features.normalize import normalize_name, track_key
from resonance.features.rarity import Rarity, document_frequency
from resonance.similarity.vectors import (
    cosine,
    entropy,
    jaccard,
    js_similarity,
    jensen_shannon,
    normalized_entropy,
    weighted_jaccard,
)
from resonance.temporal.decay import decay_weight
from resonance.temporal.dtw import dtw, dtw_similarity


def test_cosine_identical_disjoint_empty():
    a = {"x": 1.0, "y": 2.0}
    assert cosine(a, a) == pytest.approx(1.0)
    assert cosine(a, {"z": 3.0}) == 0.0
    assert cosine({}, a) == 0.0
    assert cosine({"x": 0.0}, a) == 0.0  # zero vector is safe


def test_cosine_scale_invariant():
    assert cosine({"x": 1.0, "y": 2.0}, {"x": 10.0, "y": 20.0}) == pytest.approx(1.0)


def test_weighted_jaccard():
    assert weighted_jaccard({"a": 1, "b": 2}, {"a": 1, "b": 2}) == pytest.approx(1.0)
    assert weighted_jaccard({"a": 1}, {"b": 1}) == 0.0
    assert weighted_jaccard({}, {}) == 0.0
    assert weighted_jaccard({"a": 2, "b": 1}, {"a": 1, "b": 1}) == pytest.approx(2 / 3)
    with pytest.raises(ValueError):
        weighted_jaccard({"a": -1}, {"a": 1})


def test_jaccard_sets():
    assert jaccard({"a", "b"}, {"b", "c"}) == pytest.approx(1 / 3)
    assert jaccard(set(), set()) == 0.0


def test_jensen_shannon_bounds_and_similarity():
    p = [0.5, 0.5, 0.0]
    assert jensen_shannon(p, p) == pytest.approx(0.0)
    assert jensen_shannon([1, 0], [0, 1]) == pytest.approx(1.0)  # base-2 upper bound
    assert js_similarity([1, 0], [0, 1]) == pytest.approx(0.0)
    assert js_similarity({"a": 2, "b": 2}, {"a": 1, "b": 1}) == pytest.approx(1.0)  # normalises
    with pytest.raises(ValueError):
        jensen_shannon([0, 0], [1, 0])


def test_entropy_and_normalisation():
    assert entropy([1, 1, 1, 1]) == pytest.approx(2.0)
    assert normalized_entropy([1, 1, 1, 1]) == pytest.approx(1.0)
    assert normalized_entropy([5]) == 0.0
    assert 0 < normalized_entropy([10, 1, 1]) < 1


def test_rarity_idf_floor_and_cap():
    df, n = document_frequency([["a", "b"], ["a"], ["a", "c"], ["a"]])
    r = Rarity(df, n)
    assert r.idf("a") == pytest.approx(math.log(5 / 5) + 1)
    assert r.idf("c") > r.idf("a")
    floored = Rarity(df, n, min_population=3)
    assert floored.idf("c") == pytest.approx(floored.idf("never"))  # rare items floored together
    capped = Rarity(df, 10_000, cap=2.0)
    assert capped.idf("c") == 2.0
    w = r.weights({"a": 9, "c": 0})
    assert "c" not in w and w["a"] == pytest.approx(math.log(10) * r.idf("a"))


def test_decay_half_life():
    assert decay_weight(0, 30) == 1.0
    assert decay_weight(30, 30) == pytest.approx(0.5)
    assert decay_weight(-5, 30) == 1.0
    with pytest.raises(ValueError):
        decay_weight(1, 0)


def test_dtw_unequal_lengths_and_window():
    d = lambda x, y: abs(x - y)
    res = dtw([0, 0, 1, 2, 3], [0, 1, 2, 3], d, window=1)
    assert res.cost == pytest.approx(0.0)  # stretched alignment is free
    assert res.path[0] == (0, 0) and res.path[-1] == (4, 3)
    assert dtw_similarity([0.0], [1.0], d) == pytest.approx(0.0)
    assert dtw_similarity([], [1.0], d) == 0.0
    assert dtw_similarity([0, 0, 1, 1], [0, 1, 1, 1], d, window=1) == pytest.approx(1.0)


def test_normalisation_merges_variants():
    assert normalize_name("  Wave To Earth ") == "wave to earth"
    assert track_key("Clairo", "Sofia (feat. Someone)") == track_key("clairo", "sofia")
    assert track_key("Slowdive", "Alison - Remastered 2010") == track_key("slowdive", "alison")
