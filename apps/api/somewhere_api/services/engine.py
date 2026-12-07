"""Process-wide Resonance engine plus the public metadata the API may show.

Synthetic listeners come from datasets/synthetic (read-only, labelled simulated).
Real and demo accounts come from the database and are re-registered on startup.
"""

from __future__ import annotations

import dataclasses
import threading
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from resonance import synthetic
from resonance.engine import Eligibility, Resonance
from resonance.features.normalize import normalize_name, slug, track_key
from resonance.features.profile import (
    ExplicitPrefs,
    ListenEvent,
    build_profile_from_events,
    build_profile_from_favourites,
)
from somewhere_api.models import tables as t
from somewhere_api.settings import settings

PUBLIC_FIELDS = ("alias", "age", "city", "country", "region", "university", "color", "simulated", "demo", "bio", "illustration")


class EngineService:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.loaded = False

    # ------------------------------------------------------------------ load
    def load(self) -> None:
        with self.lock:
            world = synthetic.ensure(settings.data_dir)
            self.world = world
            engine, self.events_by = synthetic.to_engine(world)
            self.engine: Resonance = engine
            self.now = datetime.fromisoformat(world.truth["reference_now"])
            self.meta: dict[str, dict] = {}
            for u in world.users:
                self.meta[u["id"]] = {
                    "id": u["id"], "alias": u.get("alias"), "age": u.get("age"), "city": u.get("city"), "country": u.get("country"),
                    "region": u.get("region"), "university": u.get("university"), "color": u.get("color", "blue"),
                    "tz_offset_min": u.get("tz_offset_min", 0), "simulated": True, "demo": bool(u.get("demo")),
                    "accepts_postcards": u.get("accepts_postcards", True), "bio": None, "illustration": None, "kind": "synthetic",
                }
            self.artist_by_norm = {normalize_name(a["name"]): a["id"] for a in world.artists}
            self.artist_display = {a["id"]: a["name"] for a in world.artists}
            self.track_by_key = {track_key(self.artist_display[x["artist_id"]], x["title"]): x["id"] for x in world.tracks}
            self.sessions = world.sessions
            self.loaded = True

    def sync_from_db(self, db: Session) -> int:
        """Register every stored account with the engine. Returns how many were registered."""
        n = 0
        for u in db.scalars(select(t.User).where(t.User.status == "active")).all():
            if u.profile is None:
                continue
            if u.auth_provider == "demo":
                self.register_demo_clone(u.id, u.profile)
            else:
                pref = db.get(t.UserPreference, u.id)
                events = list(db.scalars(select(t.ListeningEvent).where(t.ListeningEvent.user_id == u.id)).all())
                self.register_member(u, pref, events, rebuild=False)
            n += 1
        for b in db.scalars(select(t.Block)).all():
            self.engine.block(b.blocker_id, b.blocked_id)
        with self.lock:
            self.engine.rebuild()
        return n

    # --------------------------------------------------------------- catalog
    def resolve_artist(self, name: str, db: Session | None = None) -> str:
        norm = normalize_name(name)
        if not norm:
            raise ValueError("empty artist name")
        with self.lock:
            aid = self.artist_by_norm.get(norm)
            if aid is None:
                aid = "x-" + slug(name)[:90]
                self.artist_by_norm[norm] = aid
                self.artist_display[aid] = name.strip()
                self.engine.catalog.artist_name[aid] = name.strip()
                self.engine.catalog.artist_genres.setdefault(aid, [])
        if db is not None and db.get(t.Artist, aid) is None:
            # mirror catalog artists into the table the first time a stored row references them
            db.add(t.Artist(id=aid, name=self.artist_display.get(aid, name.strip()), normalized_name=norm, source="user" if aid.startswith("x-") else "catalog"))
            db.flush()
        return aid

    def resolve_track(self, artist: str, title: str, db: Session | None = None) -> str:
        key = track_key(artist, title)
        aid = self.resolve_artist(artist, db)
        with self.lock:
            tid = self.track_by_key.get(key)
            if tid is None:
                tid = ("x-" + slug(artist) + "--" + slug(title))[:150]
                self.track_by_key[key] = tid
                self.engine.catalog.track_title[tid] = title.strip()
                self.engine.catalog.track_artist[tid] = aid
        if db is not None and db.get(t.Track, tid) is None:
            db.add(t.Track(id=tid, artist_id=aid, title=self.engine.catalog.track_title.get(tid, title.strip()), track_key=key))
            db.flush()
        return tid

    def search_artists(self, q: str, limit: int = 8) -> list[dict]:
        norm = normalize_name(q)
        if not norm:
            return []
        starts, contains = [], []
        for n, aid in self.artist_by_norm.items():
            if n.startswith(norm):
                starts.append((len(n), n, aid))
            elif norm in n:
                contains.append((len(n), n, aid))
        rows = sorted(starts)[:limit] + sorted(contains)[: max(0, limit - len(starts))]
        return [{"id": aid, "name": self.artist_display.get(aid, n), "genres": self.engine.catalog.genres_of(aid)} for _, n, aid in rows[:limit]]

    # ---------------------------------------------------------- registration
    @staticmethod
    def prefs_from(pref: t.UserPreference | None) -> ExplicitPrefs | None:
        if pref is None:
            return None
        return ExplicitPrefs(frozenset(pref.looking_for or []), frozenset(pref.languages or []), frozenset(pref.listen_times or []), pref.listener_type)

    def _meta_from_profile(self, uid: str, p: t.Profile, kind: str) -> dict:
        return {
            "id": uid, "alias": p.alias, "handle": p.handle, "age": p.age if p.show_age else None, "city": p.city, "country": p.country, "region": p.region,
            "university": p.university, "color": p.color, "tz_offset_min": p.tz_offset_min, "simulated": False, "demo": kind == "demo",
            "accepts_postcards": p.accepts_postcards, "bio": p.bio, "illustration": p.illustration, "kind": kind,
            "university_visibility": (p.visibility or {}).get("university", "matches"),
        }

    def register_member(self, user: t.User, pref: t.UserPreference | None, events: list[t.ListeningEvent], rebuild: bool = True) -> None:
        p = user.profile
        prefs = self.prefs_from(pref)
        elig = Eligibility(
            discoverable=bool(p.discoverable), adult=bool(user.is_adult), consented=bool(p.discoverable),
            accepts_postcards=bool(p.accepts_postcards), communities=frozenset([p.university] if p.university else []),
        )
        if events:
            evs = [ListenEvent(user.id, e.track_id, e.artist_id, e.played_at if e.played_at.tzinfo else e.played_at.replace(tzinfo=timezone.utc), e.tz_offset_min) for e in events]
            profile = build_profile_from_events(user.id, evs, self.engine.catalog, datetime.now(timezone.utc), self.engine.config.half_life_days, prefs)
            with self.lock:
                self.events_by[user.id] = evs
        else:
            profile = build_profile_from_favourites(user.id, pref.artists if pref else [], pref.tracks if pref else [], self.engine.catalog, prefs)
        with self.lock:
            self.meta[user.id] = self._meta_from_profile(user.id, p, "member")
            self.engine.add_profile(profile, elig)
            if rebuild:
                self.engine.rebuild()

    def register_demo_clone(self, uid: str, p: t.Profile) -> None:
        """A per-visitor copy of the demo persona: same listening data, never discoverable."""
        with self.lock:
            base = self.engine.profiles[settings.demo_viewer]
            self.engine.add_profile(dataclasses.replace(base, user_id=uid), Eligibility(discoverable=False, consented=False))
            meta = dict(self.meta[settings.demo_viewer])
            meta.update({"id": uid, "kind": "demo", "simulated": False, "demo": True, "alias": p.alias, "color": p.color})
            self.meta[uid] = meta
            self.events_by[uid] = self.events_by.get(settings.demo_viewer, [])

    def unregister(self, uid: str) -> None:
        with self.lock:
            self.engine.remove_user(uid)
            self.meta.pop(uid, None)
            self.events_by.pop(uid, None)
            self.engine.rebuild()

    # ---------------------------------------------------------------- views
    def card(self, uid: str) -> dict:
        m = self.meta.get(uid)
        if m is None:
            raise KeyError(uid)
        # simulated listeners have no stored handle; their id doubles as one
        return {k: m.get(k) for k in ("id", *PUBLIC_FIELDS)} | {"kind": m.get("kind"), "handle": m.get("handle") or uid}

    def visible_ids(self) -> list[str]:
        e = self.engine
        return sorted(u for u, el in e.eligibility.items() if el.visible and u in self.meta)

    def uid_for_handle(self, handle: str) -> str | None:
        h = handle.lower()
        if h in self.meta and not self.meta[h].get("handle"):
            return h
        # shortcut: linear scan over ~1k listeners; keep a handle index once there are many real accounts
        return next((uid for uid, m in self.meta.items() if m.get("handle") == h), None)

    def local_hour(self, uid: str, at: datetime | None = None) -> int:
        at = at or datetime.now(timezone.utc)
        off = self.meta.get(uid, {}).get("tz_offset_min", 0)
        return int(((at.hour * 60 + at.minute + off) // 60) % 24)


service = EngineService()
