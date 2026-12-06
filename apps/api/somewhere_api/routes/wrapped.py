"""Find my wrapped twin: post what your twin card said, see who it could be, and who's looking for you."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from resonance.wrapped import Direction, WrappedCard as EngineCard, match_cards, normalize_card_half
from somewhere_api.db import get_db
from somewhere_api.deps import current_user, require_user, viewer_id
from somewhere_api.models import tables as t
from somewhere_api.schemas.api import WrappedCardIn
from somewhere_api.services.engine import service
from somewhere_api.services.wrapped import YEAR, sim_cards

router = APIRouter(prefix="/api/v1/wrapped", tags=["wrapped"])

MIN_CLUE_FIELDS = 2


def _clean(half: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in half.items() if v not in (None, "", [])}


def _payload(cid: str, uid: str, facts: dict, clues: dict, note: str | None, simulated: bool, posted: str, public: bool = True) -> dict:
    return {"id": cid, "user": service.card(uid), "facts": _clean(facts), "clues": _clean(clues), "note": note or None,
            "simulated": simulated, "posted": posted, "public": public, "year": YEAR}


def _db_payload(c: t.WrappedCard) -> dict:
    return _payload(c.id, c.user_id, c.facts, c.clues, c.note, False, c.updated_at.isoformat(), c.public)


def _visible_to(viewer: str, owner: str) -> bool:
    if owner == viewer or owner not in service.meta or service.engine.is_blocked(viewer, owner):
        return False
    elig = service.engine.eligibility.get(owner)
    return elig is None or elig.visible


def _pool(db: Session, viewer: str) -> list[tuple[EngineCard, dict]]:
    out: list[tuple[EngineCard, dict]] = []
    for c in db.scalars(select(t.WrappedCard).where(t.WrappedCard.year == YEAR, t.WrappedCard.public.is_(True)).order_by(t.WrappedCard.updated_at.desc())).all():
        if _visible_to(viewer, c.user_id):
            out.append((EngineCard(c.id, c.user_id, normalize_card_half(c.facts), normalize_card_half(c.clues)), _db_payload(c)))
    for s in sim_cards.all():
        if _visible_to(viewer, s.user_id):
            posted = "today" if s.posted_days_ago == 0 else f"{s.posted_days_ago}d"
            out.append((EngineCard(s.id, s.user_id, normalize_card_half(s.facts), normalize_card_half(s.clues)),
                        _payload(s.id, s.user_id, s.facts, s.clues, s.note, True, posted)))
    return out


def _mine(db: Session, viewer: str, user: t.User | None) -> tuple[dict | None, bool]:
    """(card payload, editable). Anonymous visitors see the demo listener's card, read-only."""
    if user is not None and user.id == viewer:
        c = db.scalar(select(t.WrappedCard).where(t.WrappedCard.user_id == user.id, t.WrappedCard.year == YEAR))
        return (_db_payload(c) if c else None), True
    s = sim_cards.by_user(viewer)
    return (_payload(s.id, s.user_id, s.facts, s.clues, s.note, True, "today") if s else None), False


def _suggested(uid: str) -> dict:
    m = service.meta.get(uid, {})
    p = service.engine.profiles.get(uid)
    artists = [service.engine.catalog.artist_name.get(a, a) for a in (p.favourites[:3] if p else [])]
    genre = max(p.genre, key=p.genre.get) if p and p.genre else None
    return _clean({"city": m.get("city"), "country": m.get("country"), "age": m.get("age"), "zodiac": m.get("zodiac"), "artists": artists, "genre": genre})


def _direction(d: Direction) -> dict:
    return {"score": round(d.score, 3), "candidate": d.candidate, "matched": list(d.matched), "mismatched": list(d.mismatched),
            "contradicted": d.contradicted, "shared_artists": list(d.shared_artists)}


@router.get("/me")
def get_mine(viewer: str = Depends(viewer_id), user: t.User | None = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    card, editable = _mine(db, viewer, user)
    return {"card": card, "editable": editable, "suggested": _suggested(viewer), "year": YEAR}


@router.put("/me")
def put_mine(body: WrappedCardIn, user: t.User = Depends(require_user), db: Session = Depends(get_db)) -> dict:
    if user.id not in service.meta:
        raise HTTPException(status_code=409, detail="finish onboarding first, so your twin has someone to write to")
    clues = body.clues.model_dump()
    if len(normalize_card_half(clues)) < MIN_CLUE_FIELDS:
        raise HTTPException(status_code=422, detail=f"add at least {MIN_CLUE_FIELDS} things your twin card said (city, age, sign, joined, artists…)")
    c = db.scalar(select(t.WrappedCard).where(t.WrappedCard.user_id == user.id, t.WrappedCard.year == YEAR))
    if c is None:
        c = t.WrappedCard(user_id=user.id, year=YEAR)
        db.add(c)
    c.facts, c.clues, c.note, c.public = body.facts.model_dump(), clues, (body.note or "").strip() or None, body.public
    db.commit()
    return {"card": _db_payload(c), "editable": True}


@router.delete("/me", status_code=204)
def delete_mine(user: t.User = Depends(require_user), db: Session = Depends(get_db)) -> None:
    db.execute(delete(t.WrappedCard).where(t.WrappedCard.user_id == user.id, t.WrappedCard.year == YEAR))
    db.commit()


@router.get("/matches")
def matches(limit: int = Query(20, ge=1, le=50), viewer: str = Depends(viewer_id), user: t.User | None = Depends(current_user),
            db: Session = Depends(get_db)) -> dict:
    card, _ = _mine(db, viewer, user)
    if card is None:
        return {"items": [], "has_card": False, "pool_size": 0, "simulated_in_pool": 0}
    mine = EngineCard(card["id"], viewer, normalize_card_half(card["facts"]), normalize_card_half(card["clues"]))
    pool = _pool(db, viewer)
    by_id = {e.id: p for e, p in pool}
    found = match_cards(mine, [e for e, _ in pool], limit=limit)
    items = [{"card": by_id[m.card.id], "kind": m.kind, "forward": _direction(m.forward), "backward": _direction(m.backward)} for m in found]
    return {"items": items, "has_card": True, "pool_size": len(pool), "simulated_in_pool": sum(1 for _, p in pool if p["simulated"])}


@router.get("/board")
def board(q: str = Query("", max_length=80), limit: int = Query(24, ge=1, le=60), offset: int = Query(0, ge=0),
          viewer: str = Depends(viewer_id), db: Session = Depends(get_db)) -> dict:
    needle = q.strip().casefold()
    rows = [p for _, p in _pool(db, viewer)]
    if needle:
        def text(p: dict) -> str:
            parts = [p["user"].get("alias") or "", p.get("note") or ""]
            for half in (p["facts"], p["clues"]):
                parts += [str(half.get(k) or "") for k in ("city", "country", "zodiac", "genre", "age")] + list(half.get("artists") or [])
            return " ".join(parts).casefold()
        rows = [p for p in rows if needle in text(p)]
    return {"items": rows[offset: offset + limit], "total": len(rows)}
