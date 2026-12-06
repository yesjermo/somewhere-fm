from __future__ import annotations

import math


def decay_rate(half_life_days: float) -> float:
    if half_life_days <= 0:
        raise ValueError("half life must be positive")
    return math.log(2) / half_life_days


def decay_weight(age_days: float, half_life_days: float) -> float:
    """w(t) = exp(-lambda t), lambda = ln 2 / half_life. Future events (age < 0) weigh 1."""
    return math.exp(-decay_rate(half_life_days) * max(0.0, age_days))
