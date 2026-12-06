from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from somewhere_api.db import get_db
from somewhere_api.deps import require_user
from somewhere_api.models import tables as t
from somewhere_api.services.engine import service
from somewhere_api.services.imports import parse_import

router = APIRouter(prefix="/api/v1", tags=["imports"])
MAX_BYTES = 25 * 1024 * 1024


def _refresh(user: t.User, db: Session) -> None:
    pref = db.get(t.UserPreference, user.id)
    events = list(db.scalars(select(t.ListeningEvent).where(t.ListeningEvent.user_id == user.id)).all())
    service.register_member(user, pref, events)


@router.post("/imports", status_code=201)
async def create_import(
    file: UploadFile = File(...),
    commit: bool = Form(False),
    assume_offset_min: int | None = Form(None),
    user: t.User = Depends(require_user),
    db: Session = Depends(get_db),
) -> dict:
    if user.auth_provider == "demo":
        raise HTTPException(status_code=400, detail="imports need your own profile. the demo persona already has a synthetic history.")
    raw = await file.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="files up to 25 MB, please. split bigger exports.")
    offset = assume_offset_min if assume_offset_min is not None else user.profile.tz_offset_min
    try:
        result = parse_import(raw, file.filename or "upload", assume_offset_min=offset)
    except (ValueError, UnicodeDecodeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    stats = result.stats()
    preview = [{"artist": r.artist, "track": r.track, "played_at": r.played_at.isoformat(), "duration_s": r.duration_s} for r in result.rows[:12]]
    if not commit:
        return {"status": "previewed", "stats": stats, "preview": preview}
    imp = t.Import(user_id=user.id, filename=(file.filename or "upload")[:200], format=result.format, status="committed", mapping=result.mapping, stats=stats)
    db.add(imp)
    db.flush()
    existing = {(e.track_id, e.played_at.replace(tzinfo=None).isoformat()) for e in db.scalars(select(t.ListeningEvent).where(t.ListeningEvent.user_id == user.id)).all()}
    added = 0
    for r in result.rows:
        tid = service.resolve_track(r.artist, r.track, db)
        aid = service.engine.catalog.track_artist[tid]
        key = (tid, r.played_at.replace(tzinfo=None).isoformat())
        if key in existing:
            continue
        existing.add(key)
        db.add(t.ListeningEvent(user_id=user.id, track_id=tid, artist_id=aid, played_at=r.played_at, tz_offset_min=user.profile.tz_offset_min, duration_s=r.duration_s, import_id=imp.id))
        added += 1
    imp.stats = stats | {"added": added, "already_imported": len(result.rows) - added}
    db.add(t.Consent(user_id=user.id, kind="import_processing", granted=True))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="some records were already imported") from exc
    _refresh(user, db)
    return {"id": imp.id, "status": imp.status, "stats": imp.stats, "preview": preview}


@router.get("/imports")
def list_imports(user: t.User = Depends(require_user), db: Session = Depends(get_db)) -> dict:
    rows = db.scalars(select(t.Import).where(t.Import.user_id == user.id).order_by(t.Import.created_at.desc())).all()
    return {"items": [{"id": i.id, "filename": i.filename, "status": i.status, "stats": i.stats, "created_at": i.created_at.isoformat()} for i in rows]}


@router.get("/imports/{import_id}")
def get_import(import_id: str, user: t.User = Depends(require_user), db: Session = Depends(get_db)) -> dict:
    imp = db.get(t.Import, import_id)
    if imp is None or imp.user_id != user.id:
        raise HTTPException(status_code=404, detail="import not found")
    return {"id": imp.id, "filename": imp.filename, "status": imp.status, "mapping": imp.mapping, "stats": imp.stats, "created_at": imp.created_at.isoformat()}


@router.delete("/imports/{import_id}", status_code=204)
def delete_import(import_id: str, user: t.User = Depends(require_user), db: Session = Depends(get_db)) -> None:
    imp = db.get(t.Import, import_id)
    if imp is None or imp.user_id != user.id:
        raise HTTPException(status_code=404, detail="import not found")
    db.execute(delete(t.ListeningEvent).where(t.ListeningEvent.import_id == imp.id))
    db.delete(imp)
    db.commit()
    _refresh(user, db)
