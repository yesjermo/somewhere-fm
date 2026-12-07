"""Spotify sign-in: Authorization Code with PKCE, then a one-time read of the listener's taste.

We ask for two read scopes (top items, recently played), import what they return, and throw the
access token away. Nothing is stored that could call Spotify again, and no audio is touched.
"""

from __future__ import annotations

import base64
import hashlib
import secrets
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from urllib.parse import urlencode

import httpx

from somewhere_api.settings import settings

AUTHORIZE_URL = "https://accounts.spotify.com/authorize"
TOKEN_URL = "https://accounts.spotify.com/api/token"
API = "https://api.spotify.com/v1"
SCOPES = "user-top-read user-read-recently-played"
STATE_TTL = 600  # seconds a sign-in may take
CODE_TTL = 120  # seconds the web app has to claim its token

# tests swap this for an httpx.MockTransport
transport: httpx.BaseTransport | None = None


def configured() -> bool:
    return bool(settings.spotify_client_id)


@dataclass
class Pending:
    verifier: str
    user_id: str | None
    created: float = field(default_factory=time.time)


# shortcut: in-memory, so sign-in needs a single API process; move to Redis/DB before scaling out.
_lock = threading.Lock()
_pending: dict[str, Pending] = {}
_codes: dict[str, tuple[str, float]] = {}


def _sweep(now: float) -> None:
    for k in [k for k, p in _pending.items() if now - p.created > STATE_TTL]:
        _pending.pop(k, None)
    for k in [k for k, (_, at) in _codes.items() if now - at > CODE_TTL]:
        _codes.pop(k, None)


def start(user_id: str | None) -> str:
    """Return the Spotify authorize URL for a new sign-in."""
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = secrets.token_urlsafe(24)
    with _lock:
        _sweep(time.time())
        _pending[state] = Pending(verifier, user_id)
    q = {
        "client_id": settings.spotify_client_id, "response_type": "code", "redirect_uri": settings.spotify_redirect_uri,
        "code_challenge_method": "S256", "code_challenge": challenge, "state": state, "scope": SCOPES,
    }
    return f"{AUTHORIZE_URL}?{urlencode(q)}"


def take_pending(state: str) -> Pending | None:
    with _lock:
        _sweep(time.time())
        return _pending.pop(state, None)


def issue_code(raw_token: str) -> str:
    code = secrets.token_urlsafe(24)
    with _lock:
        _codes[code] = (raw_token, time.time())
    return code


def claim_code(code: str) -> str | None:
    with _lock:
        _sweep(time.time())
        hit = _codes.pop(code, None)
    return hit[0] if hit else None


@dataclass
class Taste:
    spotify_id: str
    artists: list[str]
    tracks: list[tuple[str, str]]  # (artist, title)
    plays: list[tuple[str, str, datetime, int | None]]  # (artist, title, played_at, duration_s)


def fetch_taste(code: str, verifier: str) -> Taste:
    """Exchange the code, read top artists/tracks and recent plays, and drop the token."""
    with httpx.Client(timeout=15, transport=transport) as http:
        form = {"grant_type": "authorization_code", "code": code, "redirect_uri": settings.spotify_redirect_uri,
                "client_id": settings.spotify_client_id, "code_verifier": verifier}
        auth = (settings.spotify_client_id, settings.spotify_client_secret) if settings.spotify_client_secret else None
        tok = http.post(TOKEN_URL, data=form, auth=auth)
        tok.raise_for_status()
        h = {"Authorization": f"Bearer {tok.json()['access_token']}"}

        def get(path: str) -> dict:
            r = http.get(f"{API}{path}", headers=h)
            r.raise_for_status()
            return r.json()

        me = get("/me")
        artists: list[str] = []
        for rng in ("long_term", "medium_term", "short_term"):
            artists += [a["name"] for a in get(f"/me/top/artists?time_range={rng}&limit=20").get("items", []) if a.get("name")]
        tracks = [(t["artists"][0]["name"], t["name"]) for t in get("/me/top/tracks?time_range=medium_term&limit=20").get("items", [])
                  if t.get("name") and t.get("artists")]
        plays = []
        for item in get("/me/player/recently-played?limit=50").get("items", []):
            t = item.get("track") or {}
            if not t.get("name") or not t.get("artists"):
                continue
            played = datetime.fromisoformat(item["played_at"].replace("Z", "+00:00"))
            dur = t.get("duration_ms")
            plays.append((t["artists"][0]["name"], t["name"], played, round(dur / 1000) if dur else None))
    return Taste(spotify_id=me["id"], artists=list(dict.fromkeys(artists))[:40], tracks=list(dict.fromkeys(tracks))[:20], plays=plays)
