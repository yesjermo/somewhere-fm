"""Same Song, Same Moment: temporal coincidence detection with a permutation baseline.

A coincidence is a pair of listening events with the same key (track or artist) whose
UTC timestamps fall within ``window`` of each other. Expected counts come from a
circular day-shift permutation test: shifting one listener's history by whole days
keeps their daily rhythm but breaks any true synchrony. Many pairwise claims are
corrected with Benjamini-Hochberg before anything is called unusual.
"""

from __future__ import annotations

import bisect
import random
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import timedelta

from resonance.features.profile import ListenEvent


@dataclass(frozen=True)
class Coincidence:
    key: str
    a_ts: str
    b_ts: str
    delta_minutes: float


@dataclass(frozen=True)
class CoincidenceTest:
    observed: int
    expected: float
    p_value: float
    permutations: int


def _index(events: Sequence[ListenEvent], by: str) -> dict[str, list[float]]:
    idx: dict[str, list[float]] = defaultdict(list)
    for e in events:
        idx[e.track_id if by == "track" else e.artist_id].append(e.ts.timestamp())
    for v in idx.values():
        v.sort()
    return idx


def _count(a_idx: dict[str, list[float]], b_idx: dict[str, list[float]], window_s: float, shift_s: float = 0.0) -> int:
    n = 0
    for key, a_times in a_idx.items():
        b_times = b_idx.get(key)
        if not b_times:
            continue
        for t in a_times:
            t = t + shift_s
            i = bisect.bisect_left(b_times, t - window_s)
            if i < len(b_times) and b_times[i] <= t + window_s:
                n += 1
    return n


def find_coincidences(
    a: Sequence[ListenEvent], b: Sequence[ListenEvent], window: timedelta = timedelta(minutes=10), by: str = "track"
) -> list[Coincidence]:
    window_s = window.total_seconds()
    b_idx: dict[str, list[ListenEvent]] = defaultdict(list)
    for e in b:
        b_idx[e.track_id if by == "track" else e.artist_id].append(e)
    for v in b_idx.values():
        v.sort(key=lambda ev: ev.ts)
    found: list[Coincidence] = []
    for e in sorted(a, key=lambda ev: ev.ts):
        key = e.track_id if by == "track" else e.artist_id
        cands = b_idx.get(key)
        if not cands:
            continue
        times = [c.ts.timestamp() for c in cands]
        t = e.ts.timestamp()
        i = bisect.bisect_left(times, t - window_s)
        best = None
        while i < len(times) and times[i] <= t + window_s:
            if best is None or abs(times[i] - t) < abs(times[best] - t):
                best = i
            i += 1
        if best is not None:
            other = cands[best]
            found.append(Coincidence(key, e.ts.isoformat(), other.ts.isoformat(), abs(times[best] - t) / 60.0))
    return found


def permutation_test(
    a: Sequence[ListenEvent],
    b: Sequence[ListenEvent],
    window: timedelta = timedelta(minutes=10),
    by: str = "track",
    permutations: int = 199,
    max_shift_days: int = 60,
    seed: int = 7,
) -> CoincidenceTest:
    """p = (1 + #{perm >= observed}) / (1 + permutations), shifting a by whole days."""
    a_idx, b_idx = _index(a, by), _index(b, by)
    window_s = window.total_seconds()
    observed = _count(a_idx, b_idx, window_s)
    rng = random.Random(seed)
    ge = 0
    total = 0
    for _ in range(permutations):
        days = rng.choice([d for d in range(-max_shift_days, max_shift_days + 1) if d != 0])
        c = _count(a_idx, b_idx, window_s, shift_s=days * 86400.0)
        total += c
        if c >= observed:
            ge += 1
    expected = total / permutations if permutations else 0.0
    p = (1 + ge) / (1 + permutations)
    return CoincidenceTest(observed, expected, p, permutations)


def benjamini_hochberg(p_values: Sequence[float], alpha: float = 0.05) -> list[bool]:
    """Return which hypotheses are rejected at false discovery rate ``alpha``."""
    m = len(p_values)
    if m == 0:
        return []
    order = sorted(range(m), key=lambda i: p_values[i])
    cutoff = -1
    for rank, i in enumerate(order, start=1):
        if p_values[i] <= alpha * rank / m:
            cutoff = rank
    rejected = [False] * m
    for rank, i in enumerate(order, start=1):
        if rank <= cutoff:
            rejected[i] = True
    return rejected
