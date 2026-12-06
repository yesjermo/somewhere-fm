"""Simulated wrapped-twin cards so the board isn't empty in a fresh copy of the app.

Built deterministically (seed 2026) from the synthetic world at first use and kept in memory,
never written to the database. Every card here belongs to a simulated listener and is shown
with that label. Some twin pairs are reciprocal, some are one-way, because real twin cards
aren't guaranteed to point back at you.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Any

from resonance.wrapped import ZODIAC
from somewhere_api.services.engine import service

YEAR = 2026
_NOTES = (
    "if this is you, send a postcard!",
    "my card said {city}. we have the same top artist apparently??",
    "still looking. {artist} people where are you",
    "happy wrapped day. please be real",
    "found out my twin and i joined the same month. that's all i know",
    "",
    "",
)
_GHOST_CITIES = ("oklahoma city", "ashburn", "aachen", "helsinki", "lima", "manila")


@dataclass(frozen=True)
class SimCard:
    id: str
    user_id: str
    facts: dict[str, Any]
    clues: dict[str, Any]
    note: str
    posted_days_ago: int


def _facts(uid: str, rng: random.Random) -> dict[str, Any]:
    m = service.meta[uid]
    p = service.engine.profiles[uid]
    first = min(p.first_listen.values()) if p.first_listen else f"{YEAR - 2}-01"
    year = max(2012, int(first[:4]) - rng.randint(0, 4))
    return {
        "city": m.get("city"), "country": m.get("country"), "age": m.get("age"), "zodiac": rng.choice(ZODIAC),
        "joined": f"{year}-{rng.randint(1, 12):02d}",
        "artists": [service.engine.catalog.artist_name.get(a, a) for a in p.favourites[:3]],
        "genre": max(p.genre, key=p.genre.get) if p.genre else None,
    }


def _clues_from(facts: dict[str, Any], rng: random.Random) -> dict[str, Any]:
    """What a twin card would have said: mostly exact, sometimes partial or an age off by one."""
    c = dict(facts)
    c["artists"] = list(facts.get("artists") or [])[:2]
    if rng.random() < 0.25 and c.get("age"):
        c["age"] = c["age"] + 1
    for k in ("zodiac", "genre", "country"):
        if rng.random() < 0.3:
            c.pop(k, None)
    return c


class SimCards:
    def __init__(self) -> None:
        self._cards: list[SimCard] | None = None

    def all(self) -> list[SimCard]:
        if self._cards is None:
            self._cards = self._build()
        return self._cards

    def by_user(self, uid: str) -> SimCard | None:
        return next((c for c in self.all() if c.user_id == uid), None)

    def _build(self) -> list[SimCard]:
        rng = random.Random(2026)
        pool = sorted(u for u, m in service.meta.items() if m.get("simulated") and not m.get("demo") and u in service.engine.profiles and not u.startswith("demo-"))
        holders = pool[::7]
        for special in ("demo-you", "demo-mei"):
            if special in service.engine.profiles and special in service.meta:
                holders.append(special)
        facts = {u: _facts(u, rng) for u in holders}
        clues: dict[str, dict[str, Any]] = {}
        order = [u for u in holders if not u.startswith("demo-")]
        rng.shuffle(order)
        for i in range(0, len(order) - 1, 2):
            a, b = order[i], order[i + 1]
            roll = rng.random()
            if roll < 0.35:  # reciprocal twins
                clues[a], clues[b] = _clues_from(facts[b], rng), _clues_from(facts[a], rng)
            elif roll < 0.7:  # one-way: a's card points at b; b's twin never posted
                clues[a] = _clues_from(facts[b], rng)
        for u in holders:
            if u not in clues:
                ghost = _facts(rng.choice(pool), rng) | {"city": rng.choice(_GHOST_CITIES)}
                clues[u] = _clues_from(ghost, rng)
        if "demo-you" in facts and "demo-mei" in facts:
            clues["demo-you"] = _clues_from(facts["demo-mei"], random.Random(1))
            clues["demo-mei"] = _clues_from(facts["demo-you"], random.Random(2))
            clues[order[0]] = _clues_from(facts["demo-you"], random.Random(3))  # a stranger looking for the demo listener
        cards = []
        for n, u in enumerate(holders):
            f = facts[u]
            note = rng.choice(_NOTES).format(city=clues[u].get("city") or "somewhere", artist=(f["artists"] or ["my top artist"])[0])
            cards.append(SimCard(id=f"sim-{u}", user_id=u, facts=f, clues=clues[u], note=note, posted_days_ago=n % 4))
        return cards


sim_cards = SimCards()
