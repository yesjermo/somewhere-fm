"""Authentication and viewer resolution.

Development auth is a random device token (sent as ``X-Device-Token``), stored only as a
SHA-256 hash. Production replaces this with Supabase Auth JWT verification in
``current_user``; the rest of the API only depends on the returned ``User``.
"""

from __future__ import annotations

import hashlib
import secrets

from fastapi import Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from somewhere_api.db import get_db
from somewhere_api.models import tables as t
from somewhere_api.services.engine import service
from somewhere_api.settings import settings


def new_token() -> tuple[str, str]:
    raw = secrets.token_urlsafe(32)
    return raw, hash_token(raw)


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def current_user(x_device_token: str | None = Header(default=None), db: Session = Depends(get_db)) -> t.User | None:
    if not x_device_token:
        return None
    user = db.scalar(select(t.User).where(t.User.token_hash == hash_token(x_device_token)))
    if user is None or user.status != "active":
        return None
    return user


def require_user(user: t.User | None = Depends(current_user)) -> t.User:
    if user is None:
        raise HTTPException(status_code=401, detail="sign in or start the demo to do this")
    return user


def viewer_id(user: t.User | None = Depends(current_user)) -> str:
    """Who recommendations are computed for. Anonymous visitors see the read-only demo persona."""
    if user is not None and user.id in service.engine.profiles:
        return user.id
    return settings.demo_viewer


def assert_visible_target(viewer: str, target: str) -> None:
    """Object-level authorisation for looking at another listener."""
    if target not in service.engine.profiles or target not in service.meta:
        raise HTTPException(status_code=404, detail="listener not found")
    if target == viewer:
        raise HTTPException(status_code=400, detail="that's you")
    if service.engine.is_blocked(viewer, target):
        raise HTTPException(status_code=404, detail="listener not found")
    elig = service.engine.eligibility.get(target)
    if elig is None or not elig.visible:
        raise HTTPException(status_code=404, detail="listener not found")
