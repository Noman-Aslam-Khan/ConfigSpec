"""HUD environment for configspec.

Runs the configspec long-horizon debugging task on HUD (hud.ai). The agent gets a
sandboxed shell over a workspace containing a buggy `cfg/` package (a small
shifted-semantics config engine) plus a public `run_tests.py` for feedback. The
reward is the SAME sound grader the verifiers env uses: the fraction of HIDDEN
feature groups passing, computed in the env process (never written to the
workspace) against the agent's final source - so memorizing the public tests,
editing them, or claiming success all score the do-nothing baseline.

Local check (no cloud):  python hud_selfcheck.py
Run locally on HUD:      hud eval tasks.py claude-haiku-4-5 --gateway
Deploy to HUD:           hud deploy   (uses Dockerfile.hud) - see README.md
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

from hud.environment import Environment

from configspec.hud_adapter import PROMPT, build, grade_workspace, seed_workspace

# A fresh workspace per process keeps concurrent local rollouts from sharing a
# directory. On the deployed image one rollout runs per container, so a fixed
# path (CONFIGSPEC_WORKSPACE=/app/workspace) is set in Dockerfile.hud.
_ws = os.environ.get("CONFIGSPEC_WORKSPACE")
ROOT = Path(_ws).resolve() if _ws else Path(tempfile.mkdtemp(prefix="configspec-ws-"))

env = Environment(name="configspec", version="0.1.0")
env.workspace(ROOT, track_files=True)


@env.template(id="repair", description="Debug a buggy config-dialect engine so its tests pass.")
async def repair(seed: int = 0, difficulty: str = "medium"):
    instance = build(seed, difficulty)
    seed_workspace(ROOT, instance)
    _answer = yield PROMPT
    # reward is read from ground truth (the workspace files), not from `_answer`
    yield grade_workspace(ROOT, instance)


if __name__ == "__main__":
    env.run()
