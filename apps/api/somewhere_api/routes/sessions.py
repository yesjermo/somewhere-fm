from __future__ import annotations

import uuid
from collections import Counter
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from resonance.features.normalize import normalize_name, track_key
from resonance.live import MODES, LiveSession, match_sessions
from somewhere_api.db import get_db
from somewhere_api.deps import require_user
from somewhere_api.models import tables as t
from somewhere_api.schemas.api import SessionIn
from somewhere_api.services.engine import service
from somewhere_api.services.presence import presence
from somewhere_api.views import rnd

router = APIRouter(prefix="/api/v1", tags=["midnight radio"])


def _to_live(s: dict) -> LiveSession:
    return LiveSession(
        session_id=s["id"], user_id=s["user_id"], track_key=s["track_key"], artist_key=s["artist_key"], track_title=s["track_title"],
        artist_name=s["artist_name"], genres=frozenset(s.get("genres") or []), mood=s.get("mood"), region=s.get("region") or "somewhere",
        local_hour=service.local_hour(s["user_id"]), simulated=bool(s.get("simulated")),
    )


def _simulated() -> list[dict]:
    out = []
    for s in service.sessions:
        out.append({**s, "track_key": track_key(s["artist_name"], s["track_title"]), "artist_key": normalize_name(s["artist_name"])})
    return out


def all_sessions() -> list[dict]:
    return _simulated() + presence.all()


def _point(s: dict) -> dict:
    uid = s["user_id"]
    elig = service.engine.eligibility.get(uid)
    visible = bool(elig and elig.visible)
    card = service.card(uid) if uid in service.meta else {"alias": "someone"}
    return {
        "session_id": s["id"], "user": card if visible else {"alias": card.get("alias", "someone"), "color": card.get("color", "blue")},
        "user_id": uid if visible else None, "track_title": s["track_title"], "artist_name": s["artist_name"], "mood": s.get("mood"),
        "region": s.get("region"), "local_hour": service.local_hour(uid), "simulated": bool(s.get("simulated")),
    }


@router.post("/sessions", status_code=201)
def check_in(body: SessionIn, user: t.User = Depends(require_user), db: Session = Depends(get_db)) -> dict:
    for s in presence.all():  # one live session per listener
        if s["user_id"] == user.id:
            presence.remove(s["id"])
    aid = service.resolve_artist(body.artist)
    p = user.profile
    session = {
        "id": uuid.uuid4().hex[:16], "user_id": user.id, "track_title": body.title.strip(), "artist_name": body.artist.strip(),
        "track_key": track_key(body.artist, body.title), "artist_key": normalize_name(body.artist),
        "genres": service.engine.catalog.genres_of(aid), "mood": body.mood, "region": p.country or p.region,
        "started_at": datetime.now(timezone.utc).isoformat(), "simulated": False,
    }
    presence.upsert(session)
    db.add(t.ListeningSession(id=session["id"], user_id=user.id, artist_name=session["artist_name"], track_title=session["track_title"], mood=body.mood, region=session["region"]))
    db.commit()
    return {"session": _point(session), "ttl_seconds": presence.ttl if hasattr(presence, "ttl") else None}


@router.post("/sessions/{session_id}/heartbeat")
def heartbeat(session_id: str, user: t.User = Depends(require_user)) -> dict:
    s = presence.get(session_id)
    if s is None or s["user_id"] != user.id:
        raise HTTPException(status_code=404, detail="session ended")
    return {"alive": presence.heartbeat(session_id)}


@router.delete("/sessions/{session_id}", status_code=204)
def end_session(session_id: str, user: t.User = Depends(require_user), db: Session = Depends(get_db)) -> None:
    s = presence.get(session_id)
    if s is not None and s["user_id"] != user.id:
        raise HTTPException(status_code=404, detail="session not found")
    presence.remove(session_id)
    row = db.get(t.ListeningSession, session_id)
    if row and row.user_id == user.id:
        row.ended_at = datetime.now(timezone.utc)
        db.commit()


@router.get("/sessions/live")
def live() -> dict:
    sessions = all_sessions()
    points = [_point(s) for s in sessions]
    regions = Counter(p["region"] for p in points if p["region"])
    return {"points": points, "regions": [{"region": r, "listeners": c} for r, c in regions.most_common()], "count": len(points),
            "simulated": sum(1 for p in points if p["simulated"])}


@router.get("/sessions/matches")
def matches(session_id: str, mode: str = Query("same_frequency"), k: int = Query(12, ge=1, le=40), user: t.User = Depends(require_user)) -> dict:
    if mode not in MODES:
        raise HTTPException(status_code=422, detail=f"mode must be one of {', '.join(MODES)}")
    mine = presence.get(session_id)
    if mine is None or mine["user_id"] != user.id:
        raise HTTPException(status_code=404, detail="your session has ended. check in again.")
    me = _to_live(mine)
    others = [_to_live(s) for s in all_sessions() if s["id"] != session_id]
    seed = int(datetime.now(timezone.utc).timestamp() // 60)
    out = []
    for o, res in match_sessions(service.engine, me, others, mode=mode, k=k, seed=seed):
        src = next(s for s in all_sessions() if s["id"] == o.session_id)
        point = _point(src)
        reasons = []
        if o.track_key == me.track_key:
            reasons.append(f"you're both on {o.track_title} right now.")
        elif o.artist_key == me.artist_key:
            reasons.append(f"you're both listening to {o.artist_name}.")
        if me.mood and o.mood == me.mood:
            reasons.append(f"you both feel {o.mood}.")
        if o.region != me.region:
            reasons.append(f"same moment, different places: {me.region} × {o.region}.")
        out.append(point | {"score": rnd(res.score), "coverage": rnd(res.coverage), "components": {k2: rnd(v) for k2, v in res.components.items()}, "reasons": reasons})
    return {"mode": mode, "items": out}
