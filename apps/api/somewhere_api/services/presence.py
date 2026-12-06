"""Temporary presence for Midnight Radio. Sessions expire unless heartbeated.

MemoryPresence is the default for local development. RedisPresence is used when
REDIS_URL is set: each session is a key with a TTL, so expiry needs no sweeper.
"""

from __future__ import annotations

import json
import threading
import time
from typing import Protocol

from somewhere_api.settings import settings


class PresenceStore(Protocol):
    def upsert(self, session: dict) -> None: ...
    def heartbeat(self, session_id: str) -> bool: ...
    def remove(self, session_id: str) -> None: ...
    def get(self, session_id: str) -> dict | None: ...
    def all(self) -> list[dict]: ...


class MemoryPresence:
    def __init__(self, ttl: int):
        self.ttl = ttl
        self._data: dict[str, tuple[dict, float]] = {}
        self._lock = threading.Lock()

    def _sweep(self) -> None:
        now = time.monotonic()
        for k in [k for k, (_, exp) in self._data.items() if exp < now]:
            del self._data[k]

    def upsert(self, session: dict) -> None:
        with self._lock:
            self._data[session["id"]] = (session, time.monotonic() + self.ttl)

    def heartbeat(self, session_id: str) -> bool:
        with self._lock:
            self._sweep()
            if session_id not in self._data:
                return False
            s, _ = self._data[session_id]
            self._data[session_id] = (s, time.monotonic() + self.ttl)
            return True

    def remove(self, session_id: str) -> None:
        with self._lock:
            self._data.pop(session_id, None)

    def get(self, session_id: str) -> dict | None:
        with self._lock:
            self._sweep()
            v = self._data.get(session_id)
            return v[0] if v else None

    def all(self) -> list[dict]:
        with self._lock:
            self._sweep()
            return [s for s, _ in self._data.values()]


class RedisPresence:  # pragma: no cover - exercised only when REDIS_URL is configured
    def __init__(self, url: str, ttl: int):
        import redis

        self.r = redis.Redis.from_url(url, decode_responses=True)
        self.ttl = ttl

    def upsert(self, session: dict) -> None:
        self.r.set(f"presence:{session['id']}", json.dumps(session), ex=self.ttl)
        self.r.sadd("presence:index", session["id"])

    def heartbeat(self, session_id: str) -> bool:
        return bool(self.r.expire(f"presence:{session_id}", self.ttl))

    def remove(self, session_id: str) -> None:
        self.r.delete(f"presence:{session_id}")
        self.r.srem("presence:index", session_id)

    def get(self, session_id: str) -> dict | None:
        raw = self.r.get(f"presence:{session_id}")
        return json.loads(raw) if raw else None

    def all(self) -> list[dict]:
        out = []
        for sid in self.r.smembers("presence:index"):
            raw = self.r.get(f"presence:{sid}")
            if raw is None:
                self.r.srem("presence:index", sid)  # stale index entry
            else:
                out.append(json.loads(raw))
        return out


def make_presence() -> PresenceStore:
    if settings.redis_url:
        return RedisPresence(settings.redis_url, settings.session_ttl_seconds)
    return MemoryPresence(settings.session_ttl_seconds)


presence: PresenceStore = make_presence()
