from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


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


settings = Settings()
