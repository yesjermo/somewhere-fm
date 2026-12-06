"""Generate the deterministic synthetic demo world into datasets/synthetic/out/."""

from __future__ import annotations

import argparse
import time
from pathlib import Path

from resonance import synthetic

ROOT = Path(__file__).resolve().parents[1]

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", default=str(ROOT / "datasets" / "synthetic" / "out"))
    p.add_argument("--users", type=int, default=1000)
    p.add_argument("--seed", type=int, default=20261201)
    a = p.parse_args()
    t = time.perf_counter()
    world = synthetic.generate(n_users=a.users, seed=a.seed)
    synthetic.save(world, Path(a.out))
    print(f"users={len(world.users)} artists={len(world.artists)} tracks={len(world.tracks)} "
          f"events={len(world.events)} sessions={len(world.sessions)} in {time.perf_counter() - t:.1f}s -> {a.out}")
