"""Wrapped twin finder: match what someone's year-end "twin" card said against other people's cards.

Each card has two halves, both typed in by the person:

* ``facts``: about them (so their twin can find them)
* ``clues``: what their twin card said about the twin

Fields (all optional): city, country, age, zodiac, joined ("YYYY" or "YYYY-MM"), artists, genre.

For a clue set C and a fact set F, each field present in both gets a similarity s_i in [0, 1]
and a weight w_i. The direction score is

    S(C -> F) = sum(w_i s_i) / sum(w_i)        evidence E = sum(w_i)

A direction counts as a candidate when E >= MIN_EVIDENCE, S >= THRESHOLD and no identifying
field (city, age, zodiac, joined) flatly contradicts. Twin cards are not necessarily
reciprocal, so both directions are scored and reported separately: "they could be your twin",
"you could be theirs", or both ("mutual").
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping

from resonance.features.normalize import normalize_name

WEIGHTS: dict[str, float] = {"city": 3.0, "country": 1.0, "age": 2.0, "zodiac": 1.5, "joined": 2.0, "artists": 3.0, "genre": 1.0}
IDENTIFYING = ("city", "age", "zodiac", "joined")
MIN_EVIDENCE = 4.0
THRESHOLD = 0.6

ZODIAC = ("aries", "taurus", "gemini", "cancer", "leo", "virgo", "libra", "scorpio", "sagittarius", "capricorn", "aquarius", "pisces")

_CITY_ALIASES = {
    "nyc": "new york", "new york city": "new york", "ny": "new york", "la": "los angeles", "sf": "san francisco",
    "san fran": "san francisco", "dc": "washington", "washington dc": "washington", "cdmx": "mexico city",
    "ciudad de mexico": "mexico city", "são paulo": "sao paulo", "helsingfors": "helsinki",
    "münchen": "munich", "munchen": "munich", "köln": "cologne", "koln": "cologne", "hk": "hong kong",
}
_COUNTRY_ALIASES = {
    "us": "united states", "usa": "united states", "u s": "united states", "america": "united states",
    "uk": "united kingdom", "gb": "united kingdom", "england": "united kingdom", "korea": "south korea",
    "deutschland": "germany", "suomi": "finland", "españa": "spain", "espana": "spain", "brasil": "brazil",
}


def norm_place(value: str | None, aliases: Mapping[str, str]) -> str | None:
    if not value:
        return None
    s = normalize_name(value)
    return aliases.get(s, s) or None


def norm_joined(value: str | None) -> tuple[int, int | None] | None:
    """'2018', '2018-10' or '2018/1' -> (year, month or None)."""
    if not value:
        return None
    parts = str(value).strip().replace("/", "-").split("-")
    try:
        year = int(parts[0])
        month = int(parts[1]) if len(parts) > 1 and parts[1] else None
    except ValueError:
        return None
    if not 2006 <= year <= 2100 or (month is not None and not 1 <= month <= 12):
        return None
    return year, month


def normalize_card_half(raw: Mapping[str, Any] | None) -> dict[str, Any]:
    """Canonical form used for matching. Unknown or empty fields are dropped."""
    raw = raw or {}
    out: dict[str, Any] = {}
    city = norm_place(raw.get("city"), _CITY_ALIASES)
    if city:
        out["city"] = city
    country = norm_place(raw.get("country"), _COUNTRY_ALIASES)
    if country:
        out["country"] = country
    age = raw.get("age")
    if isinstance(age, (int, float)) and not isinstance(age, bool) and 13 <= int(age) <= 120:
        out["age"] = int(age)
    z = (raw.get("zodiac") or "").strip().casefold()
    if z in ZODIAC:
        out["zodiac"] = z
    j = norm_joined(raw.get("joined"))
    if j:
        out["joined"] = j
    artists = [normalize_name(a) for a in (raw.get("artists") or []) if a and normalize_name(a)]
    if artists:
        out["artists"] = list(dict.fromkeys(artists))[:5]
    genre = normalize_name(raw.get("genre") or "")
    if genre:
        out["genre"] = genre
    return out


def _field_similarity(name: str, c: Any, f: Any) -> tuple[float, bool]:
    """(similarity in [0, 1], contradicts?) for one field."""
    if name in ("city", "country", "zodiac", "genre"):
        same = c == f
        return (1.0 if same else 0.0), (not same and name in IDENTIFYING)
    if name == "age":
        d = abs(c - f)
        # a birthday may have passed since the card was made, and the account age may be off by one
        return {0: 1.0, 1: 0.6}.get(d, 0.0), d > 2
    if name == "joined":
        (cy, cm), (fy, fm) = c, f
        if cy != fy:
            return 0.0, True
        if cm is None or fm is None:
            return 0.75, False
        return (1.0, False) if cm == fm else (0.3, abs(cm - fm) > 1)
    if name == "artists":
        return len(set(c) & set(f)) / min(len(c), len(f)), False
    return 0.0, False


@dataclass(frozen=True)
class Direction:
    score: float
    evidence: float
    matched: tuple[str, ...]
    mismatched: tuple[str, ...]
    contradicted: bool
    shared_artists: tuple[str, ...] = ()

    @property
    def candidate(self) -> bool:
        return self.evidence >= MIN_EVIDENCE and self.score >= THRESHOLD and not self.contradicted


def score_direction(clues: Mapping[str, Any], facts: Mapping[str, Any]) -> Direction:
    num = den = 0.0
    matched: list[str] = []
    mismatched: list[str] = []
    contradicted = False
    for name, w in WEIGHTS.items():
        if name not in clues or name not in facts:
            continue
        s, contra = _field_similarity(name, clues[name], facts[name])
        num += w * s
        den += w
        (matched if s >= 0.6 else mismatched).append(name)
        contradicted = contradicted or contra
    theirs = set(facts.get("artists", []))
    shared = tuple(a for a in clues.get("artists", []) if a in theirs)
    return Direction(num / den if den else 0.0, den, tuple(matched), tuple(mismatched), contradicted, shared)


@dataclass(frozen=True)
class WrappedCard:
    id: str
    user_id: str
    facts: dict[str, Any]
    clues: dict[str, Any]


@dataclass(frozen=True)
class WrappedMatch:
    card: WrappedCard
    forward: Direction  # my clues vs their facts: could they be my twin?
    backward: Direction  # their clues vs my facts: could I be theirs?
    kind: str  # mutual | yours | theirs

    @property
    def best(self) -> float:
        return max(d.score for d in (self.forward, self.backward) if d.candidate)


_ORDER = {"mutual": 0, "yours": 1, "theirs": 2}


def match_cards(mine: WrappedCard, others: Iterable[WrappedCard], limit: int = 20) -> list[WrappedMatch]:
    """Candidates for ``mine`` among ``others``, mutual first. Callers filter visibility and blocks."""
    out: list[WrappedMatch] = []
    for other in others:
        if other.user_id == mine.user_id:
            continue
        fwd = score_direction(mine.clues, other.facts)
        bwd = score_direction(other.clues, mine.facts)
        if fwd.candidate and bwd.candidate:
            kind = "mutual"
        elif fwd.candidate:
            kind = "yours"
        elif bwd.candidate:
            kind = "theirs"
        else:
            continue
        out.append(WrappedMatch(other, fwd, bwd, kind))
    out.sort(key=lambda m: (_ORDER[m.kind], -m.best, m.card.id))
    return out[:limit]
