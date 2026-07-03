"""Seed-deterministic environment variable map for one instance."""

from __future__ import annotations

import random

_EXTRA = ["PATH", "HOST", "PORT", "APP_ENV", "DB_URL", "API_KEY", "REGION", "STAGE", "LOG_LEVEL", "WORKER_ID"]


def build_env(seed: int) -> dict[str, str]:
    rng = random.Random(f"env/{seed}")
    names = ["HOME", "USER"] + rng.sample(_EXTRA, rng.randint(3, 6))
    return {name: f"v_{seed % 10000}_{name.lower()}" for name in names}