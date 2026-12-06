"""Dynamic Time Warping with a Sakoe-Chiba band.

DTW(i, j) = d(i, j) + min(DTW(i-1, j), DTW(i, j-1), DTW(i-1, j-1))

The band is widened to at least |n - m| so sequences of unequal length always align.
The path cost is normalised by path length; with a step distance in [0, 1] the
similarity 1 - normalised cost is bounded in [0, 1].
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import TypeVar

T = TypeVar("T")


@dataclass(frozen=True)
class DTWResult:
    cost: float
    path: list[tuple[int, int]]

    @property
    def normalized_cost(self) -> float:
        return self.cost / len(self.path) if self.path else math.inf


def dtw(a: Sequence[T], b: Sequence[T], dist: Callable[[T, T], float], window: int | None = None) -> DTWResult:
    n, m = len(a), len(b)
    if n == 0 or m == 0:
        return DTWResult(math.inf, [])
    w = max(window if window is not None else max(n, m), abs(n - m))
    inf = math.inf
    cost = [[inf] * (m + 1) for _ in range(n + 1)]
    cost[0][0] = 0.0
    for i in range(1, n + 1):
        lo, hi = max(1, i - w), min(m, i + w)
        for j in range(lo, hi + 1):
            d = dist(a[i - 1], b[j - 1])
            cost[i][j] = d + min(cost[i - 1][j], cost[i][j - 1], cost[i - 1][j - 1])
    # backtrack
    path: list[tuple[int, int]] = []
    i, j = n, m
    while i > 0 and j > 0:
        path.append((i - 1, j - 1))
        options = ((cost[i - 1][j - 1], i - 1, j - 1), (cost[i - 1][j], i - 1, j), (cost[i][j - 1], i, j - 1))
        _, i, j = min(options, key=lambda o: o[0])
    path.reverse()
    return DTWResult(cost[n][m], path)


def dtw_similarity(a: Sequence[T], b: Sequence[T], dist: Callable[[T, T], float], window: int | None = None) -> float:
    """1 - path-normalised DTW cost, for step distances bounded in [0, 1]."""
    result = dtw(a, b, dist, window)
    if not result.path:
        return 0.0
    return max(0.0, min(1.0, 1.0 - result.normalized_cost))
