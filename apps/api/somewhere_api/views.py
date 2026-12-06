"""Shared response builders so every route describes a match the same way."""

from __future__ import annotations

from resonance.engine import Recommendation
from somewhere_api.services.engine import service


def rnd(x: float | None, n: int = 4) -> float | None:
    return None if x is None else round(float(x), n)


def recommendation_payload(viewer: str, r: Recommendation, explain: bool = False) -> dict:
    out = {
        "user": service.card(r.user_id),
        "similarity": rnd(r.similarity),
        "mutual": rnd(r.mutual),
        "coverage": rnd(r.coverage),
        "low_confidence": r.low_confidence,
        "components": {k: rnd(v) for k, v in r.components.items()},
        "retrieved_by": list(r.retrieved_by),
    }
    if explain:
        ex = service.engine.explain(viewer, r.user_id)
        out["explanation"] = {"sentences": ex["sentences"], "shared_artist_count": ex["shared_artist_count"],
                              "favourite_overlap": ex["favourite_overlap"], "shared_artists": [s["name"] for s in ex["shared_artists"][:6]]}
    return out
