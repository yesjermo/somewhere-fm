"""Offline ranking metrics."""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence


def precision_at_k(ranked: Sequence[str], relevant: set[str], k: int) -> float:
    if k <= 0:
        return 0.0
    return sum(1 for x in ranked[:k] if x in relevant) / k


def recall_at_k(ranked: Sequence[str], relevant: set[str], k: int) -> float:
    if not relevant:
        return 0.0
    return sum(1 for x in ranked[:k] if x in relevant) / len(relevant)


def ndcg_at_k(ranked: Sequence[str], gains: Mapping[str, float], k: int) -> float:
    dcg = sum(gains.get(x, 0.0) / math.log2(i + 2) for i, x in enumerate(ranked[:k]))
    ideal = sorted(gains.values(), reverse=True)[:k]
    idcg = sum(g / math.log2(i + 2) for i, g in enumerate(ideal))
    return dcg / idcg if idcg > 0 else 0.0


def reciprocal_rank(ranked: Sequence[str], relevant: set[str]) -> float:
    for i, x in enumerate(ranked):
        if x in relevant:
            return 1.0 / (i + 1)
    return 0.0


def catalogue_coverage(lists: Iterable[Sequence[str]], population: int) -> float:
    seen: set[str] = set()
    for lst in lists:
        seen.update(lst)
    return len(seen) / population if population else 0.0


def exposure_gini(lists: Iterable[Sequence[str]], population: Iterable[str]) -> float:
    """Gini coefficient of how often each user is recommended (0 = perfectly even)."""
    counts = Counter(x for lst in lists for x in lst)
    values = sorted(counts.get(u, 0) for u in population)
    n = len(values)
    total = sum(values)
    if n == 0 or total == 0:
        return 0.0
    cum = sum((i + 1) * v for i, v in enumerate(values))
    return (2 * cum) / (n * total) - (n + 1) / n


def intra_list_diversity(lst: Sequence[str], sim: Callable[[str, str], float]) -> float:
    pairs = [(a, b) for i, a in enumerate(lst) for b in lst[i + 1 :]]
    if not pairs:
        return 0.0
    return 1.0 - sum(sim(a, b) for a, b in pairs) / len(pairs)
