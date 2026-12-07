from __future__ import annotations

import re
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from resonance.synthetic import CITIES
from somewhere_api.db import get_db
from somewhere_api.deps import new_token, require_user
from somewhere_api.models import tables as t
from somewhere_api.schemas.api import OnboardingIn, PreferencesPatch, ProfilePatch
from somewhere_api.services.engine import service
from somewhere_api.settings import settings
from somewhere_api.views import recommendation_payload

router = APIRouter(prefix="/api/v1", tags=["account"])
REGION_BY_COUNTRY = {c[1]: c[3] for c in CITIES}
OFFSET_BY_CITY = {c[0]: c[2] for c in CITIES}


@router.get("/health")
def health() -> dict:
    return {"ok": service.loaded, "listeners": len(service.engine.profiles) if service.loaded else 0, "model": service.engine.config.version}


RESERVED_HANDLE = re.compile(r"^(u\d+|demo.*|admin.*|me|you|somewhere.*|spotify.*)$")


def handle_free(handle: str, db: Session, mine: str | None = None) -> bool:
    if RESERVED_HANDLE.match(handle) or handle in service.meta:
        return False
    owner = db.scalar(select(t.Profile.user_id).where(t.Profile.handle == handle))
    return owner is None or owner == mine


def ensure_handle(user: t.User, db: Session) -> None:
    """Give a profile a shareable handle the first time it needs one: alias + 4 digits."""
    p = user.profile
    if p is None or p.handle or user.auth_provider == "demo":
        return
    base = re.sub(r"[^a-z0-9]+", "", (p.alias or "").lower())[:15]
    if not base or RESERVED_HANDLE.match(f"{base}-0000"):
        base = "listener"
    for _ in range(20):
        cand = f"{base}-{secrets.randbelow(10000):04d}"
        if not handle_free(cand, db):
            continue
        # only fill an empty handle, so two requests at once can't each pick a different one
        try:
            db.execute(update(t.Profile).where(t.Profile.user_id == user.id, t.Profile.handle.is_(None)).values(handle=cand))
            db.commit()
        except IntegrityError:  # someone else took it in between
            db.rollback()
            continue
        db.refresh(p)
        if user.id in service.meta:
            service.meta[user.id]["handle"] = p.handle
        return


def me_payload(user: t.User, db: Session) -> dict:
    p = user.profile
    pref = db.get(t.UserPreference, user.id)
    cat = service.engine.catalog
    return {
        "id": user.id,
        "kind": "demo" if user.auth_provider == "demo" else "member",
        "profile": {
            "alias": p.alias, "handle": p.handle, "age": p.age, "show_age": p.show_age, "city": p.city, "country": p.country, "region": p.region,
            "university": p.university, "zodiac": p.zodiac, "color": p.color, "illustration": p.illustration, "bio": p.bio,
            "discoverable": p.discoverable, "accepts_postcards": p.accepts_postcards, "visibility": p.visibility or {},
        },
        "preferences": {
            "artists": [service.artist_display.get(a, a) for a in (pref.artists if pref else [])],
            "tracks": [{"artist": service.artist_display.get(cat.track_artist.get(tid, ""), ""), "title": cat.track_title.get(tid, tid)} for tid in (pref.tracks if pref else [])],
            "listen_times": pref.listen_times if pref else [], "listener_type": pref.listener_type if pref else None,
            "looking_for": pref.looking_for if pref else [], "languages": pref.languages if pref else [],
        },
    }


@router.post("/demo/start", status_code=201)
def demo_start(db: Session = Depends(get_db)) -> dict:
    """Give this visitor their own copy of the demo persona so writes stay isolated."""
    raw, hashed = new_token()
    user = t.User(token_hash=hashed, auth_provider="demo", is_adult=True)
    base = service.meta[settings.demo_viewer]
    user.profile = t.Profile(alias="you", city=base["city"], country=base["country"], region=base["region"],
                             tz_offset_min=base["tz_offset_min"], color="purple", discoverable=False)
    db.add(user)
    db.flush()
    service.register_demo_clone(user.id, user.profile)
    # two simulated postcards, written from artists the two listeners actually share
    for rec in service.engine.recommend(user.id, k=2):
        ex = service.engine.explain(rec.user_id, user.id)
        sender = service.meta[rec.user_id]
        shared = ex["shared_artists"][0]["name"] if ex["shared_artists"] else None
        body = (f"to someone in {base['city']},\n\ni didn't expect to find someone else who keeps {shared} on repeat. "
                f"what was the first song of theirs you heard?") if shared else "hello from the other side of the map."
        db.add(t.Postcard(sender_id=rec.user_id, recipient_id=user.id, body=body, artist_ref=shared, stamp="moon",
                          from_region=sender.get("city") or sender.get("country"), to_region=base["city"], simulated=True))
    db.commit()
    return {"token": raw, "user": me_payload(user, db)}


@router.post("/onboarding", status_code=201)
def onboarding(body: OnboardingIn, db: Session = Depends(get_db)) -> dict:
    if not body.adult_confirmed:
        raise HTTPException(status_code=403, detail="stranger discovery is for adults (18+) only")
    raw, hashed = new_token()
    user = t.User(token_hash=hashed, auth_provider="device", is_adult=True)
    city = (body.city or "").strip().lower() or None
    country = (body.country or "").strip().lower() or None
    user.profile = t.Profile(
        alias=body.alias, age=body.age, show_age=body.show_age and body.age is not None, city=city, country=country,
        region=REGION_BY_COUNTRY.get(country or ""), tz_offset_min=OFFSET_BY_CITY.get(city or "", body.tz_offset_min),
        university=(body.university or "").strip().lower() or None, zodiac=body.zodiac, color=body.color,
        illustration=body.illustration, bio=body.bio, discoverable=body.discovery_consent, accepts_postcards=body.accepts_postcards,
        visibility={"age": "public" if body.show_age else "hidden", "city": "public", "university": "matches"},
    )
    db.add(user)
    db.flush()
    artist_ids = [service.resolve_artist(a, db) for a in body.artists]
    track_ids = [service.resolve_track(x.artist, x.title, db) for x in body.tracks]
    pref = t.UserPreference(user_id=user.id, artists=list(dict.fromkeys(artist_ids)), tracks=list(dict.fromkeys(track_ids)),
                            genres=body.genres, albums=body.albums, listen_times=list(body.listen_times), listener_type=body.listener_type,
                            looking_for=list(body.looking_for), languages=[x.lower() for x in body.languages])
    db.add(pref)
    db.add(t.Consent(user_id=user.id, kind="adult_attestation", granted=True))
    db.add(t.Consent(user_id=user.id, kind="discovery", granted=body.discovery_consent))
    db.commit()
    service.register_member(user, pref, [])
    ensure_handle(user, db)
    recs = service.engine.recommend(user.id, k=6)
    reveal = [recommendation_payload(user.id, r, explain=i == 0) for i, r in enumerate(recs)]
    return {"token": raw, "user": me_payload(user, db), "reveal": reveal}


@router.get("/me")
def get_me(user: t.User = Depends(require_user), db: Session = Depends(get_db)) -> dict:
    ensure_handle(user, db)  # older accounts predate handles
    return me_payload(user, db)


@router.patch("/me")
def patch_me(body: ProfilePatch, user: t.User = Depends(require_user), db: Session = Depends(get_db)) -> dict:
    p = user.profile
    data = body.model_dump(exclude_unset=True)
    if user.auth_provider == "demo" and data.get("discoverable"):
        raise HTTPException(status_code=400, detail="demo profiles stay private. create your own to be discoverable.")
    if "handle" in data:
        if user.auth_provider == "demo":
            raise HTTPException(status_code=400, detail="demo profiles don't get a public link. create your own profile first.")
        if data["handle"] is None:
            raise HTTPException(status_code=422, detail="a link name is required.")
        if not handle_free(data["handle"], db, mine=user.id):
            raise HTTPException(status_code=409, detail="that link name is taken. try another.")
    for k, v in data.items():
        setattr(p, k, v.lower() if isinstance(v, str) and k in {"alias", "city", "country", "university"} else v)
    if "discoverable" in data:
        db.add(t.Consent(user_id=user.id, kind="discovery", granted=bool(data["discoverable"])))
    db.commit()
    if user.auth_provider != "demo":
        pref = db.get(t.UserPreference, user.id)
        events = list(db.scalars(select(t.ListeningEvent).where(t.ListeningEvent.user_id == user.id)).all())
        service.register_member(user, pref, events)
    else:
        service.meta[user.id].update({"alias": p.alias, "color": p.color})
    return me_payload(user, db)


@router.delete("/me", status_code=204)
def delete_me(user: t.User = Depends(require_user), db: Session = Depends(get_db)) -> None:
    uid = user.id
    for model, col in ((t.Postcard, t.Postcard.sender_id), (t.Postcard, t.Postcard.recipient_id), (t.FeedbackEvent, t.FeedbackEvent.user_id),
                       (t.Recommendation, t.Recommendation.viewer_id), (t.FeatureSnapshot, t.FeatureSnapshot.user_id),
                       (t.ListeningSession, t.ListeningSession.user_id), (t.WrappedCard, t.WrappedCard.user_id)):
        db.execute(delete(model).where(col == uid))
    db.execute(delete(t.Connection).where(or_(t.Connection.user_a == uid, t.Connection.user_b == uid)))
    db.execute(delete(t.Block).where(or_(t.Block.blocker_id == uid, t.Block.blocked_id == uid)))
    db.delete(user)  # cascades: profile, preferences, events, imports, consents, embeddings
    db.commit()
    service.unregister(uid)


@router.get("/me/export")
def export_me(user: t.User = Depends(require_user), db: Session = Depends(get_db)) -> dict:
    uid = user.id

    def rows(model, col) -> list[dict]:
        return [{c.name: getattr(r, c.name) for c in model.__table__.columns if c.name != "token_hash"} for r in db.scalars(select(model).where(col == uid)).all()]

    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "account": me_payload(user, db),
        "consents": rows(t.Consent, t.Consent.user_id),
        "listening_events": rows(t.ListeningEvent, t.ListeningEvent.user_id),
        "imports": rows(t.Import, t.Import.user_id),
        "postcards_sent": rows(t.Postcard, t.Postcard.sender_id),
        "postcards_received": rows(t.Postcard, t.Postcard.recipient_id),
        "feedback": rows(t.FeedbackEvent, t.FeedbackEvent.user_id),
        "wrapped_cards": rows(t.WrappedCard, t.WrappedCard.user_id),
        "blocks": rows(t.Block, t.Block.blocker_id),
        "reports_filed": rows(t.Report, t.Report.reporter_id),
        "time_capsules": rows(t.FeatureSnapshot, t.FeatureSnapshot.user_id),
    }


@router.get("/preferences")
def get_preferences(user: t.User = Depends(require_user), db: Session = Depends(get_db)) -> dict:
    return me_payload(user, db)["preferences"]


@router.patch("/preferences")
def patch_preferences(body: PreferencesPatch, user: t.User = Depends(require_user), db: Session = Depends(get_db)) -> dict:
    if user.auth_provider == "demo":
        raise HTTPException(status_code=400, detail="the demo persona's taste is fixed. create your own profile to edit it.")
    pref = db.get(t.UserPreference, user.id) or t.UserPreference(user_id=user.id)
    data = body.model_dump(exclude_unset=True)
    if "artists" in data:
        pref.artists = list(dict.fromkeys(service.resolve_artist(a, db) for a in data.pop("artists") if a.strip()))
    if "tracks" in data:
        pref.tracks = list(dict.fromkeys(service.resolve_track(x["artist"], x["title"], db) for x in data.pop("tracks")))
    for k, v in data.items():
        setattr(pref, k, v)
    pref = db.merge(pref)
    db.commit()
    events = list(db.scalars(select(t.ListeningEvent).where(t.ListeningEvent.user_id == user.id)).all())
    service.register_member(user, pref, events)
    return me_payload(user, db)["preferences"]


def cleanup_demo_users(db: Session, older_than_days: int = 7) -> int:
    cutoff = datetime.now(timezone.utc) - timedelta(days=older_than_days)
    stale = db.scalars(select(t.User).where(t.User.auth_provider == "demo", t.User.created_at < cutoff)).all()
    for u in stale:
        db.execute(delete(t.Postcard).where(or_(t.Postcard.sender_id == u.id, t.Postcard.recipient_id == u.id)))
        db.execute(delete(t.WrappedCard).where(t.WrappedCard.user_id == u.id))
        db.delete(u)
    db.commit()
    return len(stale)
