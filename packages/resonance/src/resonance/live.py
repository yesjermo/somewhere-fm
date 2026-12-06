"""Midnight Radio: matching temporary listening sessions."""

from __future__ import annotations

import random
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from resonance.engine import Resonance
from resonance.ranking.scoring import ScoreResult, masked_score
from resonance.similarity.vectors import jaccard, weighted_jaccard

MODES = ("same_song", "same_artist", "same_frequency", "same_mood", "after_midnight", "somewhere_else", "surprise")


@dataclass(frozen=True)
class LiveSession:
    session_id: str
    user_id: str
    track_key: str
    artist_key: str
    track_title: str
    artist_name: str
    genres: frozenset[str]
    mood: str | None
    region: str  # approximate: country or broad region only
    local_hour: int
    simulated: bool = False


def live_components(engine: Resonance, me: LiveSession, other: LiveSession) -> dict[str, float | None]:
    has_a = me.user_id in engine.profiles
    has_b = other.user_id in engine.profiles
    artist = 1.0 if me.artist_key == other.artist_key else 0.0
    if artist == 0.0 and has_a and has_b:
        favs = engine.profiles[me.user_id].favourites[:25]
        names = {engine.name(a).casefold() for a in favs}
        if other.artist_name.casefold() in names:
            artist = 0.5
    history = engine.score_parallel(me.user_id, other.user_id).score if has_a and has_b else None
    rare = weighted_jaccard(engine.tfidf(me.user_id), engine.tfidf(other.user_id)) if has_a and has_b else None
    return {
        "track": 1.0 if me.track_key == other.track_key else 0.0,
        "artist": artist,
        "genre": jaccard(set(me.genres), set(other.genres)) if me.genres and other.genres else None,
        "mood": (1.0 if me.mood == other.mood else 0.0) if me.mood and other.mood else None,
        "rare": rare,
        "history": history,
    }


def match_sessions(
    engine: Resonance,
    me: LiveSession,
    others: Iterable[LiveSession],
    mode: str = "same_frequency",
    k: int = 12,
    seed: int | None = None,
) -> list[tuple[LiveSession, ScoreResult]]:
    if mode not in MODES:
        raise ValueError(f"unknown mode {mode}")
    pool: list[tuple[LiveSession, ScoreResult]] = []
    for o in others:
        if o.session_id == me.session_id or o.user_id == me.user_id or engine.is_blocked(me.user_id, o.user_id):
            continue
        if o.user_id in engine.eligibility and not engine.eligibility[o.user_id].visible:
            continue
        res = masked_score(live_components(engine, me, o), engine.config.midnight, engine.config.min_coverage)
        pool.append((o, res))

    def keep(o: LiveSession, r: ScoreResult) -> bool:
        if mode == "same_song":
            return o.track_key == me.track_key
        if mode == "same_artist":
            return o.artist_key == me.artist_key
        if mode == "same_mood":
            return bool(me.mood) and o.mood == me.mood
        if mode == "after_midnight":
            return 0 <= o.local_hour < 5
        if mode == "somewhere_else":
            return o.region != me.region
        return True

    pool = [(o, r) for o, r in pool if keep(o, r)]
    if mode == "surprise":
        # compatible but not obvious: different track, moderate-to-high score, picked at random
        cands = [(o, r) for o, r in pool if o.track_key != me.track_key and r.score >= 0.25]
        rng = random.Random(seed)
        rng.shuffle(cands)
        return cands[:1]
    pool.sort(key=lambda x: (-x[1].score, x[0].session_id))
    return pool[:k]
