"""User representation U_i = (A, T, G, H, D, R, P).

A  artist preference vectors (recent / medium / long horizons, exponential decay)
T  track preference vector
G  genre probability distribution
H  historical sequence: monthly genre distributions + first-listen month per artist
D  24-bin local-hour listening distribution
R  rarity-weighted artists (computed by the engine, needs population statistics)
P  explicit discovery preferences
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from resonance.temporal.decay import decay_weight

LISTEN_TIME_HOURS: dict[str, range] = {
    "early morning": range(5, 10),
    "afternoon": range(12, 18),
    "evening": range(18, 24),
    "after midnight": range(0, 5),
    "throughout the day": range(0, 24),
}


@dataclass(frozen=True)
class ListenEvent:
    user_id: str
    track_id: str
    artist_id: str
    ts: datetime  # timezone-aware, UTC
    tz_offset_min: int = 0  # listener's local UTC offset at the time
    duration_s: float = 0.0

    @property
    def local_ts(self) -> datetime:
        return self.ts + timedelta(minutes=self.tz_offset_min)


@dataclass
class Catalog:
    artist_name: dict[str, str] = field(default_factory=dict)
    artist_genres: dict[str, list[str]] = field(default_factory=dict)
    track_title: dict[str, str] = field(default_factory=dict)
    track_artist: dict[str, str] = field(default_factory=dict)

    def genres_of(self, artist_id: str) -> list[str]:
        return self.artist_genres.get(artist_id, [])


@dataclass(frozen=True)
class ExplicitPrefs:
    looking_for: frozenset[str] = frozenset()
    languages: frozenset[str] = frozenset()
    listen_times: frozenset[str] = frozenset()
    listener_type: str | None = None


@dataclass
class UserProfile:
    user_id: str
    artist: dict[str, float]  # medium-term decayed counts (primary A)
    artist_recent: dict[str, float]
    artist_long: dict[str, float]
    track: dict[str, float]
    genre: dict[str, float]  # probability distribution
    hours: list[float] | None  # 24 bins, probability distribution
    monthly: list[tuple[str, dict[str, float]]]  # chronological (YYYY-MM, genre distribution)
    first_listen: dict[str, str]  # artist -> YYYY-MM of first record
    favourites: list[str]  # ordered artist ids, strongest first
    total_events: int
    monthly_counts: dict[str, int] = field(default_factory=dict)
    unique_tracks: int = 0
    prefs: ExplicitPrefs | None = None
    source: str = "history"  # history | manual

    @property
    def has_history(self) -> bool:
        return self.source == "history" and len(self.monthly) > 0


def _month(dt: datetime) -> str:
    return f"{dt.year:04d}-{dt.month:02d}"


def _normalize(d: Mapping[str, float]) -> dict[str, float]:
    total = sum(d.values())
    return {k: v / total for k, v in d.items()} if total > 0 else {}


def _genre_distribution(artist_weights: Mapping[str, float], catalog: Catalog) -> dict[str, float]:
    g: dict[str, float] = defaultdict(float)
    for artist, w in artist_weights.items():
        genres = catalog.genres_of(artist)
        for genre in genres:
            g[genre] += w / len(genres)
    return _normalize(g)


def hours_from_listen_times(times: Iterable[str]) -> list[float] | None:
    bins = [0.0] * 24
    for t in times:
        for h in LISTEN_TIME_HOURS.get(t, ()):
            bins[h] += 1.0
    total = sum(bins)
    return [b / total for b in bins] if total > 0 else None


def build_profile_from_events(
    user_id: str,
    events: Sequence[ListenEvent],
    catalog: Catalog,
    now: datetime,
    half_life_days: Mapping[str, float],
    prefs: ExplicitPrefs | None = None,
) -> UserProfile:
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    recent: dict[str, float] = defaultdict(float)
    medium: dict[str, float] = defaultdict(float)
    long: dict[str, float] = defaultdict(float)
    track: dict[str, float] = defaultdict(float)
    hours = [0.0] * 24
    monthly_artists: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    first: dict[str, datetime] = {}
    raw: dict[str, int] = defaultdict(int)
    seen: set[tuple[str, datetime]] = set()

    for e in sorted(events, key=lambda ev: ev.ts):
        key = (e.track_id, e.ts)
        if key in seen:  # exact duplicate record
            continue
        seen.add(key)
        age = (now - e.ts).total_seconds() / 86400.0
        recent[e.artist_id] += decay_weight(age, half_life_days["recent"])
        medium[e.artist_id] += decay_weight(age, half_life_days["medium"])
        long[e.artist_id] += decay_weight(age, half_life_days["long"])
        track[e.track_id] += decay_weight(age, half_life_days["medium"])
        hours[e.local_ts.hour] += 1.0
        monthly_artists[_month(e.local_ts)][e.artist_id] += 1.0
        raw[e.artist_id] += 1
        first.setdefault(e.artist_id, e.local_ts)

    total = len(seen)
    hour_total = sum(hours)
    monthly = [(m, _genre_distribution(monthly_artists[m], catalog)) for m in sorted(monthly_artists)]
    monthly = [(m, g) for m, g in monthly if g]
    favourites = [a for a, _ in sorted(long.items(), key=lambda kv: -kv[1])]
    return UserProfile(
        user_id=user_id,
        artist=dict(medium),
        artist_recent=dict(recent),
        artist_long=dict(long),
        track=dict(track),
        genre=_genre_distribution(long, catalog),
        hours=[h / hour_total for h in hours] if hour_total else None,
        monthly=monthly,
        first_listen={a: _month(t) for a, t in first.items()},
        favourites=favourites,
        total_events=total,
        monthly_counts={m: int(sum(v.values())) for m, v in monthly_artists.items()},
        unique_tracks=len(track),
        prefs=prefs,
        source="history",
    )


def build_profile_from_favourites(
    user_id: str,
    artists: Sequence[str],
    tracks: Sequence[str],
    catalog: Catalog,
    prefs: ExplicitPrefs | None = None,
) -> UserProfile:
    """Manual onboarding: ordered favourites become linearly decreasing preference strengths."""
    n = len(artists)
    artist = {a: float(n - i) for i, a in enumerate(dict.fromkeys(artists))}
    m = len(tracks)
    track = {t: float(m - i) for i, t in enumerate(dict.fromkeys(tracks))}
    # a favourite track also expresses its artist
    for t in track:
        a = catalog.track_artist.get(t)
        if a and a not in artist:
            artist[a] = 1.0
    return UserProfile(
        user_id=user_id,
        artist=artist,
        artist_recent=dict(artist),
        artist_long=dict(artist),
        track=track,
        genre=_genre_distribution(artist, catalog),
        hours=hours_from_listen_times(prefs.listen_times) if prefs else None,
        monthly=[],
        first_listen={},
        favourites=list(artist),
        total_events=0,
        prefs=prefs,
        source="manual",
    )
