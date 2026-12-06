"""WebSockets. Clients authenticate with ?token=<device token>.

/ws/presence       heartbeat a live session; receive live listener counts
/ws/discovery      receive refreshed Midnight Radio matches for a session and mode
/ws/notifications  receive unread postcard counts
"""

from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import func, select

from resonance.live import MODES, match_sessions
from somewhere_api.db import SessionLocal
from somewhere_api.deps import hash_token
from somewhere_api.models import tables as t
from somewhere_api.routes.sessions import _point, _to_live, all_sessions
from somewhere_api.services.engine import service
from somewhere_api.services.presence import presence

router = APIRouter()


def _user_for(token: str | None) -> str | None:
    if not token:
        return None
    with SessionLocal() as db:
        u = db.scalar(select(t.User).where(t.User.token_hash == hash_token(token)))
        return u.id if u and u.status == "active" else None


@router.websocket("/ws/presence")
async def ws_presence(ws: WebSocket, token: str | None = None):
    uid = _user_for(token)
    await ws.accept()
    try:
        while True:
            try:
                msg = await asyncio.wait_for(ws.receive_text(), timeout=10)
                data = json.loads(msg)
                if data.get("type") == "heartbeat" and uid:
                    s = presence.get(data.get("session_id", ""))
                    alive = bool(s and s["user_id"] == uid and presence.heartbeat(s["id"]))
                    await ws.send_json({"type": "heartbeat", "alive": alive})
            except asyncio.TimeoutError:
                pass
            await ws.send_json({"type": "count", "listeners": len(all_sessions())})
    except WebSocketDisconnect:
        return


@router.websocket("/ws/discovery")
async def ws_discovery(ws: WebSocket, token: str | None = None, session_id: str = "", mode: str = "same_frequency"):
    uid = _user_for(token)
    await ws.accept()
    if not uid or mode not in MODES:
        await ws.send_json({"type": "error", "message": "sign in and pick a valid mode"})
        await ws.close(code=4401)
        return
    try:
        while True:
            mine = presence.get(session_id)
            if mine is None or mine["user_id"] != uid:
                await ws.send_json({"type": "ended"})
                await ws.close()
                return
            me = _to_live(mine)
            sessions = all_sessions()
            by_id = {s["id"]: s for s in sessions}
            others = [_to_live(s) for s in sessions if s["id"] != session_id]
            items = [_point(by_id[o.session_id]) | {"score": round(r.score, 4)} for o, r in match_sessions(service.engine, me, others, mode=mode, k=8)]
            await ws.send_json({"type": "matches", "mode": mode, "items": items})
            await asyncio.sleep(15)
    except WebSocketDisconnect:
        return


@router.websocket("/ws/notifications")
async def ws_notifications(ws: WebSocket, token: str | None = None):
    uid = _user_for(token)
    await ws.accept()
    if not uid:
        await ws.close(code=4401)
        return
    try:
        while True:
            with SessionLocal() as db:
                unread = db.scalar(select(func.count()).select_from(t.Postcard).where(t.Postcard.recipient_id == uid, t.Postcard.status == "sent")) or 0
            await ws.send_json({"type": "postcards", "unread": unread})
            await asyncio.sleep(20)
    except WebSocketDisconnect:
        return
