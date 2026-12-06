from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from somewhere_api.db import get_db
from somewhere_api.deps import require_user
from somewhere_api.models import tables as t
from somewhere_api.schemas.api import BlockIn, FeedbackIn, PostcardIn, PostcardPatch, ReportIn
from somewhere_api.services.engine import service
from somewhere_api.settings import settings

router = APIRouter(prefix="/api/v1", tags=["social"])


def _card(uid: str) -> dict:
    try:
        return service.card(uid)
    except KeyError:
        return {"id": uid, "alias": "someone", "color": "blue", "kind": "gone"}


def _postcard(p: t.Postcard, me: str) -> dict:
    other = p.recipient_id if p.sender_id == me else p.sender_id
    return {
        "id": p.id, "direction": "sent" if p.sender_id == me else "received", "other": _card(other), "body": p.body, "artist_ref": p.artist_ref,
        "track_ref": p.track_ref, "link": p.link, "prompt": p.prompt, "stamp": p.stamp, "from_region": p.from_region, "to_region": p.to_region,
        "status": p.status, "simulated": p.simulated, "created_at": p.created_at.isoformat(),
    }


def _pair(a: str, b: str) -> tuple[str, str]:
    return (a, b) if a < b else (b, a)


@router.post("/postcards", status_code=201)
def send_postcard(body: PostcardIn, user: t.User = Depends(require_user), db: Session = Depends(get_db)) -> dict:
    me, them = user.id, body.recipient_id
    if them == me:
        raise HTTPException(status_code=400, detail="you can't send a postcard to yourself")
    if them not in service.meta or service.engine.is_blocked(me, them):
        raise HTTPException(status_code=404, detail="listener not found")
    received_from_them = db.scalar(select(func.count()).select_from(t.Postcard).where(t.Postcard.sender_id == them, t.Postcard.recipient_id == me)) or 0
    elig = service.engine.eligibility.get(them)
    if not received_from_them and not (elig and elig.visible):
        raise HTTPException(status_code=404, detail="listener not found")
    if not service.meta[them].get("accepts_postcards", True):
        raise HTTPException(status_code=403, detail="this listener isn't accepting postcards")
    status = "draft" if body.draft else "sent"
    if status == "sent":
        since = datetime.now(timezone.utc) - timedelta(days=1)
        sent_today = db.scalar(select(func.count()).select_from(t.Postcard).where(t.Postcard.sender_id == me, t.Postcard.status != "draft", t.Postcard.created_at >= since)) or 0
        if sent_today >= settings.postcard_daily_limit:
            raise HTTPException(status_code=429, detail=f"you can send {settings.postcard_daily_limit} postcards a day")
        a, b = _pair(me, them)
        conn = db.scalar(select(t.Connection).where(t.Connection.user_a == a, t.Connection.user_b == b))
        mutual = conn is not None and conn.status == "mutual"
        if not mutual and not received_from_them:
            pending = db.scalar(select(func.count()).select_from(t.Postcard).where(t.Postcard.sender_id == me, t.Postcard.recipient_id == them, t.Postcard.status == "sent")) or 0
            if pending >= 1:
                raise HTTPException(status_code=409, detail="wait for them to accept your first postcard before sending another")
    m = service.meta.get(me, {})
    pc = t.Postcard(sender_id=me, recipient_id=them, body=body.body.strip(), artist_ref=body.artist_ref, track_ref=body.track_ref, link=body.link,
                    prompt=body.prompt, stamp=body.stamp, from_region=m.get("city") or m.get("country"),
                    to_region=service.meta[them].get("city") or service.meta[them].get("country"), status=status)
    db.add(pc)
    db.commit()
    out = _postcard(pc, me)
    out["recipient_is_simulated"] = bool(service.meta[them].get("simulated"))
    return out


@router.get("/postcards")
def list_postcards(box: str = Query("inbox", pattern="^(inbox|sent|drafts)$"), user: t.User = Depends(require_user), db: Session = Depends(get_db)) -> dict:
    me = user.id
    blocked = {b.blocked_id for b in db.scalars(select(t.Block).where(t.Block.blocker_id == me)).all()}
    if box == "inbox":
        q = select(t.Postcard).where(t.Postcard.recipient_id == me, t.Postcard.status != "draft")
    elif box == "sent":
        q = select(t.Postcard).where(t.Postcard.sender_id == me, t.Postcard.status != "draft")
    else:
        q = select(t.Postcard).where(t.Postcard.sender_id == me, t.Postcard.status == "draft")
    rows = db.scalars(q.order_by(t.Postcard.created_at.desc()).limit(100)).all()
    return {"box": box, "items": [_postcard(p, me) for p in rows if (p.sender_id if box == "inbox" else p.recipient_id) not in blocked]}


@router.patch("/postcards/{postcard_id}")
def update_postcard(postcard_id: str, body: PostcardPatch, user: t.User = Depends(require_user), db: Session = Depends(get_db)) -> dict:
    p = db.get(t.Postcard, postcard_id)
    if p is None or user.id not in (p.sender_id, p.recipient_id):
        raise HTTPException(status_code=404, detail="postcard not found")
    if body.status in ("accepted", "declined"):
        if p.recipient_id != user.id:
            raise HTTPException(status_code=403, detail="only the recipient can accept or decline")
        p.status = body.status
        if body.status == "accepted":
            a, b = _pair(p.sender_id, p.recipient_id)
            conn = db.scalar(select(t.Connection).where(t.Connection.user_a == a, t.Connection.user_b == b))
            if conn is None:
                conn = t.Connection(user_a=a, user_b=b, status="mutual")
                db.add(conn)
            else:
                conn.status = "mutual"
            db.add(t.FeedbackEvent(user_id=user.id, target_id=p.sender_id, kind="accepted", context={"postcard": p.id}))
        else:
            db.add(t.FeedbackEvent(user_id=user.id, target_id=p.sender_id, kind="declined", context={"postcard": p.id}))
    elif body.status == "sent" or body.body is not None:
        if p.sender_id != user.id or p.status != "draft":
            raise HTTPException(status_code=400, detail="only your own drafts can be edited")
        if body.body is not None:
            p.body = body.body
        if body.status == "sent":
            p.status = "sent"
    db.commit()
    return _postcard(p, user.id)


@router.post("/connections/{target}/save", status_code=201)
def save_connection(target: str, user: t.User = Depends(require_user), db: Session = Depends(get_db)) -> dict:
    if target not in service.engine.profiles or target == user.id:
        raise HTTPException(status_code=404, detail="listener not found")
    a, b = _pair(user.id, target)
    conn = db.scalar(select(t.Connection).where(t.Connection.user_a == a, t.Connection.user_b == b))
    if conn is None:
        score = service.engine.score_parallel(user.id, target).score
        conn = t.Connection(user_a=a, user_b=b, status="saved", similarity_at_connect=score)
        db.add(conn)
        db.add(t.FeedbackEvent(user_id=user.id, target_id=target, kind="save"))
        db.commit()
    return {"status": conn.status}


@router.get("/archive")
def archive(user: t.User = Depends(require_user), db: Session = Depends(get_db)) -> dict:
    me = user.id
    conns = db.scalars(select(t.Connection).where(or_(t.Connection.user_a == me, t.Connection.user_b == me)).order_by(t.Connection.created_at.desc())).all()
    saved = []
    for c in conns:
        other = c.user_b if c.user_a == me else c.user_a
        if service.engine.is_blocked(me, other):
            continue
        saved.append({"user": _card(other), "status": c.status, "similarity_at_connect": c.similarity_at_connect, "created_at": c.created_at.isoformat()})
    daily = db.scalars(select(t.Recommendation).where(t.Recommendation.viewer_id == me, t.Recommendation.mode == "daily").order_by(t.Recommendation.created_at.desc()).limit(30)).all()
    return {"connections": saved, "daily_history": [{"user": _card(r.candidate_id), "date": r.shown_on, "similarity": round(r.similarity, 4)} for r in daily]}


@router.post("/feedback", status_code=201)
def feedback(body: FeedbackIn, user: t.User = Depends(require_user), db: Session = Depends(get_db)) -> dict:
    db.add(t.FeedbackEvent(user_id=user.id, target_id=body.target_id, kind=body.kind, value=body.value, context=body.context))
    db.commit()
    return {"ok": True}


@router.post("/block", status_code=201)
def block(body: BlockIn, user: t.User = Depends(require_user), db: Session = Depends(get_db)) -> dict:
    if body.target_id == user.id:
        raise HTTPException(status_code=400, detail="you can't block yourself")
    if db.get(t.Block, (user.id, body.target_id)) is None:
        db.add(t.Block(blocker_id=user.id, blocked_id=body.target_id))
        a, b = _pair(user.id, body.target_id)
        conn = db.scalar(select(t.Connection).where(and_(t.Connection.user_a == a, t.Connection.user_b == b)))
        if conn:
            conn.status = "ended"
        db.commit()
    service.engine.block(user.id, body.target_id)
    return {"blocked": body.target_id}


@router.post("/report", status_code=201)
def report(body: ReportIn, user: t.User = Depends(require_user), db: Session = Depends(get_db)) -> dict:
    r = t.Report(reporter_id=user.id, target_id=body.target_id, reason=body.reason, details=body.details, postcard_id=body.postcard_id)
    db.add(r)
    if db.get(t.Block, (user.id, body.target_id)) is None:  # reporting also hides them from you
        db.add(t.Block(blocker_id=user.id, blocked_id=body.target_id))
    db.commit()
    service.engine.block(user.id, body.target_id)
    return {"report_id": r.id, "status": r.status}
