"""Vector and distribution similarity measures.

Sparse vectors are plain ``Mapping[str, float]``. Every function handles empty and
zero vectors without dividing by zero.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence

SparseVec = Mapping[str, float]


def cosine(a: SparseVec, b: SparseVec) -> float:
    """Cosine similarity A.B / (|A||B|). Returns 0.0 when either vector has no mass."""
    if not a or not b:
        return 0.0
    small, large = (a, b) if len(a) <= len(b) else (b, a)
    dot = sum(v * large.get(k, 0.0) for k, v in small.items())
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return max(-1.0, min(1.0, dot / (na * nb)))


def weighted_jaccard(a: SparseVec, b: SparseVec) -> float:
    """Weighted Jaccard sum(min) / sum(max) over non-negative weights."""
    keys = set(a) | set(b)
    num = den = 0.0
    for k in keys:
        x, y = a.get(k, 0.0), b.get(k, 0.0)
        if x < 0 or y < 0:
            raise ValueError("weighted_jaccard requires non-negative weights")
        num += min(x, y)
        den += max(x, y)
    return num / den if den > 0 else 0.0


def jaccard(a: set[str] | frozenset[str], b: set[str] | frozenset[str]) -> float:
    union = a | b
    return len(a & b) / len(union) if union else 0.0


def _normalize(p: Sequence[float]) -> list[float]:
    total = float(sum(p))
    if any(x < 0 for x in p):
        raise ValueError("distribution has negative entries")
    if total <= 0:
        raise ValueError("distribution has no mass")
    return [x / total for x in p]


def _align(p: SparseVec | Sequence[float], q: SparseVec | Sequence[float]) -> tuple[list[float], list[float]]:
    if isinstance(p, Mapping) and isinstance(q, Mapping):
        keys = sorted(set(p) | set(q))
        return [p.get(k, 0.0) for k in keys], [q.get(k, 0.0) for k in keys]
    if isinstance(p, Mapping) or isinstance(q, Mapping):
        raise TypeError("both distributions must be the same kind")
    if len(p) != len(q):
        raise ValueError("distributions must have equal length")
    return list(p), list(q)


def kl_divergence(p: Sequence[float], q: Sequence[float], base: float = 2.0) -> float:
    total = 0.0
    for x, y in zip(p, q):
        if x > 0:
            if y <= 0:
                return math.inf
            total += x * math.log(x / y, base)
    return total


def jensen_shannon(p: SparseVec | Sequence[float], q: SparseVec | Sequence[float]) -> float:
    """Base-2 Jensen-Shannon divergence, bounded in [0, 1]."""
    pa, qa = _align(p, q)
    pn, qn = _normalize(pa), _normalize(qa)
    m = [(x + y) / 2 for x, y in zip(pn, qn)]
    jsd = 0.5 * kl_divergence(pn, m) + 0.5 * kl_divergence(qn, m)
    return max(0.0, min(1.0, jsd))


def js_similarity(p: SparseVec | Sequence[float], q: SparseVec | Sequence[float]) -> float:
    """S_JS = 1 - sqrt(JSD). sqrt(JSD) is a metric, so this is a bounded similarity."""
    return 1.0 - math.sqrt(jensen_shannon(p, q))


def entropy(p: SparseVec | Sequence[float], base: float = 2.0) -> float:
    values = list(p.values()) if isinstance(p, Mapping) else list(p)
    values = [v for v in values if v > 0]
    if not values:
        return 0.0
    probs = _normalize(values)
    return -sum(x * math.log(x, base) for x in probs)


def normalized_entropy(p: SparseVec | Sequence[float]) -> float:
    """Pielou evenness H / log(n) over the n items with support. 0 for n <= 1."""
    values = list(p.values()) if isinstance(p, Mapping) else list(p)
    n = sum(1 for v in values if v > 0)
    if n <= 1:
        return 0.0
    return entropy(values, base=2.0) / math.log2(n)
