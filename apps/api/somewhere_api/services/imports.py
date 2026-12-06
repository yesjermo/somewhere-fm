"""Listening-history import: schema detection, field mapping, validation, dedupe.

Only the fields below are ever read. Anything else in an export (IP addresses, device
names, user agents, ...) is ignored and reported as such, never stored.
"""

from __future__ import annotations

import csv
import io
import json
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from resonance.features.normalize import normalize_name, track_key

FIELD_ALIASES: dict[str, tuple[str, ...]] = {
    "artist": ("artist", "artistname", "artist_name", "masterMetadataAlbumArtistName", "master_metadata_album_artist_name", "artist name"),
    "track": ("track", "trackname", "track_name", "title", "song", "song_name", "master_metadata_track_name", "name"),
    "album": ("album", "albumname", "album_name", "master_metadata_album_album_name"),
    "timestamp": ("ts", "timestamp", "endtime", "end_time", "played_at", "playedat", "date", "datetime", "time", "utc_time", "uts", "scrobble_time"),
    "duration": ("ms_played", "msplayed", "duration_ms", "durationms", "duration", "seconds", "duration_s"),
    "provider": ("provider", "platform", "source", "service"),
    "external_id": ("spotify_track_uri", "uri", "isrc", "mbid", "track_mbid", "external_id"),
}


def _k(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


ALIAS_INDEX = {_k(a): target for target, aliases in FIELD_ALIASES.items() for a in aliases}


@dataclass
class ParsedRow:
    artist: str
    track: str
    played_at: datetime
    duration_s: float | None
    album: str | None = None
    provider: str | None = None
    external_id: str | None = None

    @property
    def key(self) -> tuple[str, str]:
        return (track_key(self.artist, self.track), self.played_at.isoformat())


@dataclass
class ImportResult:
    format: str
    mapping: dict[str, str]
    ignored_fields: list[str]
    rows: list[ParsedRow] = field(default_factory=list)
    invalid: Counter = field(default_factory=Counter)
    duplicates: int = 0
    total: int = 0

    def stats(self) -> dict:
        dates = [r.played_at for r in self.rows]
        top = Counter(normalize_name(r.artist) for r in self.rows).most_common(8)
        names = {}
        for r in self.rows:
            names.setdefault(normalize_name(r.artist), r.artist)
        return {
            "total": self.total,
            "valid": len(self.rows),
            "invalid": dict(self.invalid),
            "duplicates": self.duplicates,
            "first": min(dates).isoformat() if dates else None,
            "last": max(dates).isoformat() if dates else None,
            "top_artists": [{"name": names[n], "plays": c} for n, c in top],
            "mapping": self.mapping,
            "ignored_fields": self.ignored_fields,
        }


def parse_timestamp(value, assume_offset_min: int) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)) or (isinstance(value, str) and value.strip().isdigit()):
        n = float(value)
        if n > 1e12:  # milliseconds
            n /= 1000.0
        if n < 1e8:
            return None
        return datetime.fromtimestamp(n, tz=timezone.utc)
    s = str(value).strip().replace("Z", "+00:00")
    for fmt in (None, "%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%d %b %Y, %H:%M", "%Y/%m/%d %H:%M"):
        try:
            dt = datetime.fromisoformat(s) if fmt is None else datetime.strptime(s, fmt)
        except ValueError:
            continue
        if dt.tzinfo is None:  # naive = the listener's local time
            dt = dt.replace(tzinfo=timezone.utc) - timedelta(minutes=assume_offset_min)
        return dt.astimezone(timezone.utc)
    return None


def _records(raw: bytes, filename: str) -> tuple[str, list[dict]]:
    text = raw.decode("utf-8-sig", errors="replace")
    stripped = text.lstrip()
    if filename.lower().endswith(".json") or stripped.startswith(("[", "{")):
        data = json.loads(text)
        if isinstance(data, dict):
            for key in ("tracks", "items", "data", "scrobbles", "history"):
                if isinstance(data.get(key), list):
                    data = data[key]
                    break
            else:
                data = [data]
        if not isinstance(data, list):
            raise ValueError("json must be a list of listening records")
        return "json", [d for d in data if isinstance(d, dict)]
    reader = csv.DictReader(io.StringIO(text))
    return "csv", list(reader)


def detect_mapping(columns: list[str]) -> tuple[dict[str, str], list[str]]:
    mapping: dict[str, str] = {}
    ignored: list[str] = []
    for col in columns:
        target = ALIAS_INDEX.get(_k(col))
        if target and target not in mapping:
            mapping[target] = col
        else:
            ignored.append(col)
    return mapping, ignored


def parse_import(
    raw: bytes,
    filename: str,
    assume_offset_min: int = 0,
    min_duration_s: float = 30.0,
    mapping_override: dict[str, str] | None = None,
    now: datetime | None = None,
    max_rows: int = 200_000,
) -> ImportResult:
    fmt, records = _records(raw, filename)
    columns: list[str] = []
    for r in records[:50]:
        for c in r:
            if c not in columns:
                columns.append(c)
    mapping, ignored = detect_mapping(columns)
    if mapping_override:
        mapping.update({k: v for k, v in mapping_override.items() if v in columns})
        ignored = [c for c in columns if c not in mapping.values()]
    for required in ("artist", "track", "timestamp"):
        if required not in mapping:
            raise ValueError(f"could not find a {required} column; columns were: {', '.join(columns[:20])}")
    now = now or datetime.now(timezone.utc)
    result = ImportResult(fmt, mapping, ignored)
    seen: set[tuple[str, str]] = set()
    for rec in records[:max_rows]:
        result.total += 1
        artist = str(rec.get(mapping["artist"]) or "").strip()
        track = str(rec.get(mapping["track"]) or "").strip()
        if not artist or not track:
            result.invalid["missing artist or track"] += 1
            continue
        ts = parse_timestamp(rec.get(mapping["timestamp"]), assume_offset_min)
        if ts is None:
            result.invalid["unreadable timestamp"] += 1
            continue
        if ts > now + timedelta(minutes=5):
            result.invalid["timestamp in the future"] += 1
            continue
        duration = None
        if "duration" in mapping and rec.get(mapping["duration"]) not in (None, ""):
            try:
                d = float(rec.get(mapping["duration"]))
                col = _k(mapping["duration"])
                duration = d / 1000.0 if "ms" in col else d
            except (TypeError, ValueError):
                duration = None
        if duration is not None and duration < min_duration_s:
            result.invalid["played under 30 seconds"] += 1
            continue
        row = ParsedRow(artist, track, ts, duration,
                        album=(str(rec.get(mapping["album"])).strip() or None) if "album" in mapping and rec.get(mapping["album"]) else None,
                        provider=str(rec.get(mapping["provider"])) if "provider" in mapping and rec.get(mapping["provider"]) else None,
                        external_id=str(rec.get(mapping["external_id"])) if "external_id" in mapping and rec.get(mapping["external_id"]) else None)
        if row.key in seen:
            result.duplicates += 1
            continue
        seen.add(row.key)
        result.rows.append(row)
    if len(records) > max_rows:
        result.invalid["over the row limit"] += len(records) - max_rows
    return result
