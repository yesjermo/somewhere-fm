"""TF-IDF rarity weighting for artists.

IDF(a) = log((N + 1) / (n_a + 1)) + 1
W(u, a) = log(1 + c(u, a)) * IDF(a)

``min_population`` floors n_a so an artist with one or two listeners cannot dominate
(and so near-unique artists do not single people out). ``cap`` bounds IDF.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping


def document_frequency(user_items: Iterable[Iterable[str]]) -> tuple[dict[str, int], int]:
    df: dict[str, int] = {}
    n = 0
    for items in user_items:
        n += 1
        for item in set(items):
            df[item] = df.get(item, 0) + 1
    return df, n


class Rarity:
    def __init__(self, df: Mapping[str, int], n_users: int, min_population: int = 1, cap: float | None = None):
        if n_users < 0:
            raise ValueError("n_users must be non-negative")
        self.df = dict(df)
        self.n = n_users
        self.min_population = max(0, min_population)
        self.cap = cap

    def idf(self, item: str) -> float:
        n_a = max(self.df.get(item, 0), self.min_population)
        value = math.log((self.n + 1) / (n_a + 1)) + 1.0
        if self.cap is not None:
            value = min(value, self.cap)
        return max(value, 0.0)

    def weights(self, counts: Mapping[str, float]) -> dict[str, float]:
        return {k: math.log1p(c) * self.idf(k) for k, c in counts.items() if c > 0}

    def share(self, item: str) -> float:
        """Fraction of eligible listeners associated with the item."""
        return self.df.get(item, 0) / self.n if self.n else 0.0
