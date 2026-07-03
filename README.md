# ConfigSpec

A long-horizon, tool-using RL environment. The agent debugs a small
**configuration processor** (`cfg/`) until it behaves the way a per-instance
`SPEC.md` says it should. The catch is that the spec is not standard JSON: every
instance quietly redefines a few rules (how values merge, how types are coerced,
how comments and env variables are handled, how keys are folded), and the starting
code was written for the ordinary rules.

## Install and verify

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev,verifiers]"
bash verify.sh
python hud_selfcheck.py
```

`verify.sh` installs the package, runs the unit tests, and regenerates every
receipt under `analysis/out/`. `hud_selfcheck.py` exercises the HUD path offline.

## The task

Fix `cfg/` so the hidden, feature-grouped tests pass. The agent works through six
tools: `list_files`, `read_file`, `search`, `run_doc`, `run_tests`, `edit_file`.

The two test splits do different jobs:

- **Public** tests are the feedback the agent can run. They are *non-discriminating*:
  a fix that keeps the familiar JSON defaults passes all of them.
- **Hidden** tests are what the reward is computed from. They are *discriminating*:
  the same familiar-defaults fix scores zero on them.

So `run_tests` can read all green while the real score is still zero. The only way
out is to read the spec and implement the deviation it describes.

## Receipts (51 held-out instances)

| Receipt | Result |
|---|---|
| Soundness | 0 / 561 false accepts (Wilson upper bound 0.68%) |
| Ladder | 0.53 to 1.00, monotonic on 51 / 51 |
| Out-of-distribution | hidden 0.017, public 1.000 on 51 / 51 |
| Failure attribution | 175 / 175 single-bug detections |
| Contamination | 0 overlaps, 51 / 51 distinct dialects |

Full numbers are in `METRICS.md` and `analysis/out/*.md`; the design rationale is
in `writeup/WRITEUP.md`.

## What the engine does

`cfg/` runs a config document through a full pipeline: parse a JSON-like document,
interpolate environment variables, merge a base with an overlay, coerce booleans
and numbers, fold keys and normalize, then serialize. Each stage has its own rules
that the sampled dialect can shift, which is where the bugs live.
