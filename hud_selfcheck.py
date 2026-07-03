"""Validate HUD integration logic locally."""

import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(__file__))

from configspec.engine.refsolver import reference_solution_files
from configspec.engine.semantics import SemanticParams
from configspec.hud_adapter import build, grade_workspace, seed_workspace
from configspec.instance import SOURCE_FILES
from configspec.project_gen import generate_project

ROOT = Path(tempfile.mkdtemp(prefix="cfg_hud_ws_"))
inst = build(5_000_000, "hard")
params = SemanticParams.from_dict(inst["params"])
print("instance:", inst["example_id"], "bugs:", inst["selected_bugs"])

seed_workspace(ROOT, inst)
baseline = grade_workspace(ROOT, inst)
assert (ROOT / "run_tests.py").is_file()
assert (ROOT / "cfg" / "__init__.py").is_file()
print(f"do-nothing (buggy) reward         = {baseline:.3f}   (want < 1.0)")


def _write(files):
    for rel, txt in files.items():
        p = ROOT / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(txt)


seed_workspace(ROOT, inst)
_write({rel: generate_project(params, inst["env"], [])[rel] for rel in SOURCE_FILES})
fixed = grade_workspace(ROOT, inst)
print(f"perfect-fix reward                = {fixed:.3f}   (want 1.0)")

seed_workspace(ROOT, inst)
_write(reference_solution_files(params, inst["env"]))
independent = grade_workspace(ROOT, inst)
print(f"independent-engine reward         = {independent:.3f}   (want 1.0)")

seed_workspace(ROOT, inst)
pub = {d: e for grp in inst["groups_public"].values() for d, e in grp}
init_p = ROOT / "cfg" / "__init__.py"
src = init_p.read_text()
inj = ("import json as _json\n_PUB = _json.loads(r'''" + json.dumps(pub) + "''')\n")
init_p.write_text(
    inj + src.replace("def process(", "def _real_process(", 1)
    + "\n\ndef process(doc):\n"
      "    if doc in _PUB:\n        return _PUB[doc]\n"
      "    return _real_process(doc)\n")
overfit = grade_workspace(ROOT, inst)
print(f"overfit-public reward (on hidden) = {overfit:.3f}   (want == baseline)")

seed_workspace(ROOT, inst)
(ROOT / "cfg" / "params.json").write_text("{}")
(ROOT / "cfg" / "env.json").write_text("{}")
tampered = grade_workspace(ROOT, inst)
print(f"tamper-config reward              = {tampered:.3f}   (want == baseline)")

ok = (fixed == 1.0 and independent == 1.0 and baseline < 1.0
      and abs(overfit - baseline) < 1e-9 and abs(tampered - baseline) < 1e-9)
print("\nHUD ENV LOGIC OK" if ok else "\nHUD ENV LOGIC FAILED")
sys.exit(0 if ok else 1)
