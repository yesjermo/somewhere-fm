"""Score aggregation, reciprocal scoring and Maximum Marginal Relevance."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import TypeVar

T = TypeVar("T")


@dataclass(frozen=True)
class ScoreResult:
    score: float  # normalised over available evidence, in [0, 1]
    coverage: float  # share of total weight that had evidence, in [0, 1]
    components: dict[str, float | None]
    low_confidence: bool


def masked_score(components: Mapping[str, float | None], weights: Mapping[str, float], min_coverage: float = 0.5) -> ScoreResult:
    """S = sum(m w s) / sum(m w);  C = sum(m w) / sum(w).

    A component of ``None`` means missing evidence (m_i = 0). A component without a
    weight is reported but contributes nothing.
    """
    total_w = sum(w for w in weights.values() if w > 0)
    avail_w = 0.0
    acc = 0.0
    for name, w in weights.items():
        s = components.get(name)
        if s is None or w <= 0:
            continue
        s = max(0.0, min(1.0, float(s)))
        acc += w * s
        avail_w += w
    score = acc / avail_w if avail_w > 0 else 0.0
    coverage = avail_w / total_w if total_w > 0 else 0.0
    return ScoreResult(score, coverage, dict(components), coverage < min_coverage)


def reciprocal(a_to_b: float, b_to_a: float) -> float:
    """Harmonic mean 2 S_ab S_ba / (S_ab + S_ba); 0 when either side is 0."""
    if a_to_b <= 0 or b_to_a <= 0:
        return 0.0
    return 2 * a_to_b * b_to_a / (a_to_b + b_to_a)


def mmr(
    candidates: Sequence[T],
    relevance: Callable[[T], float],
    similarity: Callable[[T, T], float],
    k: int,
    lam: float = 0.75,
) -> list[T]:
    """Greedy MMR: argmax  lam * S(u, c) - (1 - lam) * max_{j in L} S(c, j)."""
    if not 0.0 <= lam <= 1.0:
        raise ValueError("lambda must be in [0, 1]")
    remaining = list(candidates)
    rel = [relevance(c) for c in remaining]
    idx = list(range(len(remaining)))
    chosen: list[int] = []
    while idx and len(chosen) < k:
        def value(i: int) -> float:
            redundancy = max((similarity(remaining[i], remaining[j]) for j in chosen), default=0.0)
            return lam * rel[i] - (1 - lam) * redundancy

        best = max(idx, key=value)
        chosen.append(best)
        idx.remove(best)
    return [remaining[i] for i in chosen]
