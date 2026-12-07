"""Sign in with Spotify, or connect Spotify to an existing profile.

POST /api/v1/spotify/start     -> {url} to send the browser to (18+ attestation needed for new accounts)
GET  /api/v1/spotify/callback  <- Spotify redirects here; we import taste and bounce to the web app
POST /api/v1/spotify/claim     -> {token, user} for a new sign-in, using the one-time code from the bounce
"""

from __future__ import annotations

import logging

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from somewhere_api.db import get_db
from somewhere_api.deps import current_user, hash_token, new_token
from somewhere_api.models import tables as t
from somewhere_api.routes.account import ensure_handle, me_payload
from somewhere_api.services import spotify
from somewhere_api.services.engine import service
from somewhere_api.settings import settings

router = APIRouter(prefix="/api/v1/spotify", tags=["spotify"])
log = logging.getLogger("somewhere.spotify")


class StartIn(BaseModel):
    adult_confirmed: bool = False


class ClaimIn(BaseModel):
    code: str


def _back(**params: str) -> RedirectResponse:
    q = "&".join(f"{k}={v}" for k, v in params.items())
    return RedirectResponse(f"{settings.web_url}/connect/spotify?{q}", status_code=303)


@router.get("/status")
def status(user: t.User | None = Depends(current_user)) -> dict:
    return {"configured": spotify.configured(), "connected": bool(user and (user.external_auth_id or "").startswith("spotify:"))}


@router.post("/start")
def start(body: StartIn, user: t.User | None = Depends(current_user)) -> dict:
    if not spotify.configured():
        raise HTTPException(status_code=503, detail="spotify sign-in isn't set up on this server yet")
    member = user if user is not None and user.auth_provider != "demo" else None
    if member is None and not body.adult_confirmed:
        raise HTTPException(status_code=403, detail="stranger discovery is for adults (18+) only")
    return {"url": spotify.start(member.id if member else None)}


@router.get("/callback")
def callback(code: str | None = None, state: str | None = None, error: str | None = None, db: Session = Depends(get_db)) -> RedirectResponse:
    pending = spotify.take_pending(state or "")
    if error or not code or pending is None:
        return _back(error="denied" if error else "expired")
    try:
        taste = spotify.fetch_taste(code, pending.verifier)
    except (httpx.HTTPError, KeyError, ValueError) as exc:
        log.warning("spotify import failed: %s", exc)
        return _back(error="spotify")

    ext = f"spotify:{taste.spotify_id}"
    raw = None
    if pending.user_id:
        user = db.get(t.User, pending.user_id)
        if user is None:
            return _back(error="expired")
        clash = db.scalar(select(t.User).where(t.User.external_auth_id == ext, t.User.id != user.id))
        if clash is not None:
            return _back(error="taken")
        user.external_auth_id = ext
    else:
        user = db.scalar(select(t.User).where(t.User.external_auth_id == ext))
        raw, hashed = new_token()
        if user is None:
            # new profiles start private; the web app sends them to settings to finish and opt in
            user = t.User(token_hash=hashed, auth_provider="spotify", external_auth_id=ext, is_adult=True)
            user.profile = t.Profile(alias="listener", discoverable=False, color="green")
            db.add(user)
            db.flush()
            db.add(t.Consent(user_id=user.id, kind="adult_attestation", granted=True))
        else:
            user.token_hash = hashed  # signing in on this device signs the old device out

    pref = db.get(t.UserPreference, user.id) or t.UserPreference(user_id=user.id, artists=[], tracks=[])
    pref.artists = list(dict.fromkeys([service.resolve_artist(a, db) for a in taste.artists] + list(pref.artists or [])))[:60]
    pref.tracks = list(dict.fromkeys([service.resolve_track(a, s, db) for a, s in taste.tracks] + list(pref.tracks or [])))[:40]
    pref = db.merge(pref)

    imp = t.Import(user_id=user.id, filename="spotify", format="spotify", status="committed", mapping={})
    db.add(imp)
    db.flush()
    seen = {(e.track_id, e.played_at.replace(tzinfo=None).isoformat()) for e in db.scalars(select(t.ListeningEvent).where(t.ListeningEvent.user_id == user.id))}
    added = 0
    offset = user.profile.tz_offset_min if user.profile else 0
    for artist, title, played, dur in taste.plays:
        tid = service.resolve_track(artist, title, db)
        key = (tid, played.replace(tzinfo=None).isoformat())
        if key in seen:
            continue
        seen.add(key)
        db.add(t.ListeningEvent(user_id=user.id, track_id=tid, artist_id=service.engine.catalog.track_artist[tid], played_at=played,
                                tz_offset_min=offset, duration_s=dur, import_id=imp.id))
        added += 1
    imp.stats = {"artists": len(taste.artists), "tracks": len(taste.tracks), "plays": len(taste.plays), "added": added}
    db.add(t.Consent(user_id=user.id, kind="import_processing", granted=True))
    db.commit()
    events = list(db.scalars(select(t.ListeningEvent).where(t.ListeningEvent.user_id == user.id)).all())
    service.register_member(user, pref, events)
    ensure_handle(user, db)

    if raw is None:
        return _back(connected="1")
    return _back(code=spotify.issue_code(raw))


@router.post("/claim")
def claim(body: ClaimIn, db: Session = Depends(get_db)) -> dict:
    raw = spotify.claim_code(body.code)
    user = db.scalar(select(t.User).where(t.User.token_hash == hash_token(raw))) if raw else None
    if user is None:
        raise HTTPException(status_code=410, detail="that sign-in link expired. try signing in with spotify again.")
    return {"token": raw, "user": me_payload(user, db), "new": user.profile.alias == "listener" and not user.profile.discoverable}
