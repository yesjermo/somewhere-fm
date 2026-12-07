from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from somewhere_api.db import SessionLocal, init_db
from somewhere_api.middleware.core import install
from somewhere_api.routes import account, discovery, imports, people, sessions, social, spotify, wrapped, ws
from somewhere_api.services.engine import service
from somewhere_api.settings import settings

log = logging.getLogger("somewhere")


@asynccontextmanager
async def lifespan(_: FastAPI):
    t0 = time.perf_counter()
    init_db()
    service.load()
    with SessionLocal() as db:
        removed = account.cleanup_demo_users(db)
        registered = service.sync_from_db(db)
    log.warning("resonance ready: %d listeners (%d stored accounts, %d stale demos removed) in %.1fs",
                len(service.engine.profiles), registered, removed, time.perf_counter() - t0)
    yield


app = FastAPI(
    title="Somewhere.fm API",
    version="0.1.0",
    description="Resonance-powered music discovery. All listeners in demo mode are simulated.",
    lifespan=lifespan,
)
install(app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["content-type", "x-device-token", "x-request-id"],
    expose_headers=["x-request-id", "server-timing"],
)
for r in (account.router, discovery.router, people.router, sessions.router, social.router, imports.router, wrapped.router, spotify.router, ws.router):
    app.include_router(r)

if settings.web_upstream:  # single-container deploy: serve the web app through this process (registered last)
    from somewhere_api.webproxy import mount_web_proxy

    mount_web_proxy(app, settings.web_upstream)
