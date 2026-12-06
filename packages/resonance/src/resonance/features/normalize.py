"""Metadata normalisation so "Wave to Earth" and "wave to earth " are one artist."""

from __future__ import annotations

import re
import unicodedata

_FEAT = re.compile(r"\s*[\(\[]\s*(feat\.?|ft\.?|with)\b[^\)\]]*[\)\]]", re.IGNORECASE)
_SUFFIX = re.compile(r"\s+-\s+(remaster(ed)?|live|radio edit|mono|stereo)\b.*$", re.IGNORECASE)
_PUNCT = re.compile(r"[^\w\s']", re.UNICODE)
_SPACE = re.compile(r"\s+")


def normalize_name(value: str) -> str:
    s = unicodedata.normalize("NFKC", value or "").casefold()
    s = _FEAT.sub("", s)
    s = _SUFFIX.sub("", s)
    s = _PUNCT.sub(" ", s)
    return _SPACE.sub(" ", s).strip()


def track_key(artist: str, title: str) -> str:
    return f"{normalize_name(artist)}::{normalize_name(title)}"


def slug(value: str) -> str:
    return normalize_name(value).replace(" ", "-") or "unknown"
