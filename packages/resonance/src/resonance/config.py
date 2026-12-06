from __future__ import annotations

import json
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "weights.v1.json"


@dataclass(frozen=True)
class ResonanceConfig:
    version: str
    parallel: dict[str, float]
    midnight: dict[str, float]
    half_life_days: dict[str, float]
    min_population: int
    idf_cap: float | None
    dtw_window: int
    dtw_min_months: int
    candidate_pool: int
    graph_pool: int
    mmr_lambda: float
    min_coverage: float

    @classmethod
    def load(cls, path: str | Path | None = None) -> "ResonanceConfig":
        raw = json.loads(Path(path or DEFAULT_CONFIG_PATH).read_text())
        return cls(
            version=raw["version"],
            parallel=dict(raw["parallel"]),
            midnight=dict(raw["midnight"]),
            half_life_days={k: float(v) for k, v in raw["half_life_days"].items()},
            min_population=int(raw["rarity"]["min_population"]),
            idf_cap=raw["rarity"].get("idf_cap"),
            dtw_window=int(raw["dtw"]["window"]),
            dtw_min_months=int(raw["dtw"]["min_months"]),
            candidate_pool=int(raw["retrieval"]["candidate_pool"]),
            graph_pool=int(raw["retrieval"]["graph_pool"]),
            mmr_lambda=float(raw["mmr_lambda"]),
            min_coverage=float(raw["min_coverage"]),
        )

    def with_overrides(self, **kwargs: Any) -> "ResonanceConfig":
        return replace(self, **{k: v for k, v in kwargs.items() if v is not None})
