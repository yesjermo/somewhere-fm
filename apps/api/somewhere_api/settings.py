from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
# Render (and similar hosts) tell the app its public address; use it for redirects when set
PUBLIC_URL = (os.getenv("PUBLIC_URL") or os.getenv("RENDER_EXTERNAL_URL") or "").rstrip("/")


def _list(value: str) -> list[str]:
    return [v.strip() for v in value.split(",") if v.strip()]


@dataclass(frozen=True)
class Settings:
    database_url: str = os.getenv("DATABASE_URL", f"sqlite:///{ROOT / 'apps' / 'api' / 'somewhere.db'}")
    redis_url: str | None = os.getenv("REDIS_URL") or None
    data_dir: Path = Path(os.getenv("SYNTHETIC_DATA_DIR", str(ROOT / "datasets" / "synthetic" / "out")))
    cors_origins: list[str] = field(default_factory=lambda: _list(os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")))
    session_ttl_seconds: int = int(os.getenv("SESSION_TTL_SECONDS", "180"))
    rate_limit_per_minute: int = int(os.getenv("RATE_LIMIT_PER_MINUTE", "240"))
    postcard_daily_limit: int = int(os.getenv("POSTCARD_DAILY_LIMIT", "10"))
    demo_viewer: str = "demo-you"
    environment: str = os.getenv("ENVIRONMENT", "development")
    # Spotify sign-in (Authorization Code + PKCE). Off unless a client id is set.
    spotify_client_id: str | None = os.getenv("SPOTIFY_CLIENT_ID") or None
    spotify_client_secret: str | None = os.getenv("SPOTIFY_CLIENT_SECRET") or None
    # Spotify only accepts http redirects on loopback IPs, hence 127.0.0.1 rather than localhost.
    spotify_redirect_uri: str = os.getenv("SPOTIFY_REDIRECT_URI", f"{PUBLIC_URL}/api/v1/spotify/callback" if PUBLIC_URL else "http://127.0.0.1:8000/api/v1/spotify/callback")
    # where the browser goes after Spotify (the web app's origin)
    web_url: str = os.getenv("WEB_URL", PUBLIC_URL or "http://localhost:3000").rstrip("/")
    # set in the single-container deploy: the API proxies non-API requests to the Next.js server here
    web_upstream: str | None = os.getenv("WEB_UPSTREAM") or None


settings = Settings()
