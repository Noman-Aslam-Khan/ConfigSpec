"""Platform-agnostic HUD glue for configspec (no `hud` dependency)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from .instance import SOURCE_FILES, build_instance
from .sandbox import grade_groups, materialize

PROMPT = """\
The `cfg/` package implements a configuration processor specified in `cfg/SPEC.md`.
This dialect deviates from standard JSON / common config tools in several rules
(merge, coercion, comments, env interpolation, key handling, ...). The package
has several bugs across its modules. Fix the source so the tests pass.

Use the shell:
- `python run_tests.py` runs the public tests, grouped by feature.
- read `cfg/SPEC.md` for the EXACT intended semantics, and read the modules.
- edit the source to fix the ROOT CAUSE. Do not special-case specific documents
  in the test output - grading uses held-out documents under this same dialect.
- after each change, re-run `python run_tests.py`; watch for regressions.

You are done when all feature groups pass.
"""


def build(seed: int, difficulty: str) -> dict:
    s = seed
    for _ in range(400):
        inst = build_instance(s, difficulty)
        if inst is not None:
            return inst
        s += 1
    raise RuntimeError(f"no instance for difficulty={difficulty} near seed={seed}")


def run_tests_script(public_groups: dict) -> str:
    blob = json.dumps(public_groups)
    return (
        "import json, sys\n"
        "try:\n"
        "    import cfg\n"
        "except Exception as e:\n"
        "    print('IMPORT ERROR:', type(e).__name__, e); sys.exit(1)\n"
        f"PUBLIC = json.loads(r'''{blob}''')\n"
        "groups_pass = 0\n"
        "for feat, tests in PUBLIC.items():\n"
        "    npass = 0; fails = []\n"
        "    for doc, exp in tests:\n"
        "        try: got = cfg.process(doc)\n"
        "        except Exception as e: got = '<crash:%s>' % type(e).__name__\n"
        "        if got == exp: npass += 1\n"
        "        elif len(fails) < 3: fails.append((doc, got, exp))\n"
        "    ok = npass == len(tests); groups_pass += ok\n"
        "    print(('[PASS] ' if ok else '[FAIL] ') + f'{feat}: {npass}/{len(tests)}')\n"
        "    for doc, got, exp in fails:\n"
        "        print(f'    {doc[:60]!r} -> got {got!r} expected {exp!r}')\n"
        "print(f'{groups_pass}/{len(PUBLIC)} feature groups passing')\n"
    )


def seed_workspace(root: Path, instance: dict) -> None:
    root.mkdir(parents=True, exist_ok=True)
    for child in root.iterdir():
        if child.is_dir() and not child.is_symlink():
            shutil.rmtree(child)
        else:
            child.unlink()
    materialize(instance["buggy_files"], str(root))
    (root / "run_tests.py").write_text(run_tests_script(instance["groups_public"]))


def grade_workspace(root: Path, instance: dict) -> float:
    files = {}
    for rel in SOURCE_FILES:
        p = root / rel
        if p.is_file():
            files[rel] = p.read_text()
    files["cfg/params.json"] = json.dumps(instance["params"])
    files["cfg/env.json"] = json.dumps(instance["env"])
    return grade_groups(files, instance["groups_hidden"])["reward"]
