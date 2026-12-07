"""Shareable profile pages and "who's near you".

GET /api/v1/u/{handle}    a public profile: card, top artists and genres, how you compare, and their closest listener
GET /api/v1/nearby        ranked listeners in your city, in other cities, or anywhere by taste
Only discoverable, unblocked listeners are ever returned; your own page is always visible to you.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from somewhere_api.deps import assert_visible_target, current_user, viewer_id
from somewhere_api.models import tables as t
from somewhere_api.services.engine import service
from somewhere_api.views import recommendation_payload, rnd

router = APIRouter(prefix="/api/v1", tags=["people"])


def _top_artists(uid: str, n: int = 8) -> list[str]:
    prof = service.engine.profiles[uid]
    ids = prof.favourites[:n] or sorted(prof.artist, key=lambda a: -prof.artist[a])[:n]
    return [service.artist_display.get(a, a) for a in ids]


@router.get("/u/{handle}")
def profile_page(handle: str, user: t.User | None = Depends(current_user), viewer: str = Depends(viewer_id)) -> dict:
    uid = service.uid_for_handle(handle)
    if uid is None or uid not in service.engine.profiles:
        raise HTTPException(status_code=404, detail="listener not found")
    is_self = user is not None and user.id == uid
    if not is_self:
        if uid == viewer:  # anonymous visitors browse as the demo persona; its page isn't public
            raise HTTPException(status_code=404, detail="listener not found")
        assert_visible_target(viewer, uid)
    eng = service.engine
    prof = eng.profiles[uid]
    card = service.card(uid)
    # a member's university is shown on their public page only if they chose "public"; simulated listeners have no setting
    if not is_self and service.meta[uid].get("university_visibility", "public") != "public":
        card["university"] = None
    out: dict = {
        "user": card,
        "self": is_self,
        "private": is_self and not user.profile.discoverable,
        "top_artists": _top_artists(uid),
        "top_genres": sorted(prof.genre, key=lambda g: -prof.genre[g])[:4],
        "accepts_postcards": bool(service.meta[uid].get("accepts_postcards", True)),
        "you": None,
        "twin": None,
    }
    if user is not None and not is_self and viewer in eng.profiles:
        res = eng.score_parallel(viewer, uid)
        ex = eng.explain(viewer, uid, res)
        out["you"] = {"similarity": rnd(res.score), "low_confidence": res.low_confidence, "sentences": ex["sentences"][:4],
                      "shared_artists": [s["name"] for s in ex["shared_artists"][:6]]}
    # their closest listener, never someone the viewer blocked or the viewer themself
    for r in eng.recommend(uid, k=4, exclude=[viewer]):
        if not eng.is_blocked(viewer, r.user_id):
            out["twin"] = {"user": service.card(r.user_id), "similarity": rnd(r.similarity)}
            break
    return out


@router.get("/nearby")
def nearby(scope: str = Query("city", pattern="^(city|elsewhere|taste)$"), k: int = Query(12, ge=1, le=30), viewer: str = Depends(viewer_id)) -> dict:
    eng = service.engine
    city = service.meta.get(viewer, {}).get("city")
    if scope == "city":
        local = [u for u in service.visible_ids() if u != viewer and city and service.meta[u].get("city") == city]
        recs = eng.recommend(viewer, k=k, only=local) if local else []
    else:
        # rank by taste first, then keep other cities; scoring every listener directly is too slow for a small host
        recs = eng.recommend(viewer, k=k if scope == "taste" else k * 4)
        if scope == "elsewhere":
            recs = [r for r in recs if service.meta[r.user_id].get("city") and service.meta[r.user_id].get("city") != city][:k]
    return {"scope": scope, "city": city, "items": [recommendation_payload(viewer, r, explain=True) for r in recs]}
