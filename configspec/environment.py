"""verifiers integration: long-horizon config processor debugging environment."""

from __future__ import annotations

import json
import os
import tempfile

try:
    import verifiers as vf
    from datasets import Dataset
    _Base = vf.StatefulToolEnv
except Exception:  # pragma: no cover
    vf = None
    Dataset = None
    _Base = object

from .instance import SOURCE_FILES, build_instance
from .sandbox import grade_groups, materialize, run_documents

WORKROOT = tempfile.mkdtemp(prefix="configspec_work_")
DIFFS = ("easy", "medium", "hard")
MAX_READ_CHARS = 14000

SYSTEM_PROMPT = """\
You are a software engineer fixing bugs in a small Python package.

The package `cfg/` implements a configuration processor whose semantics are shifted
away from standard JSON / common config tools. Its exact rules are in `cfg/SPEC.md`.
Source modules:
  cfg/parser.py      JSON-like parser (comments, trailing commas, duplicate keys)
  cfg/envinterp.py   environment variable interpolation
  cfg/merge.py       base/overlay merge (null, array, deep/shallow)
  cfg/coerce.py      bool and number coercion
  cfg/normalize.py   key folding and empty-string handling
  cfg/__init__.py    wiring (process)
Several bugs are spread across these modules. Fix them so the tests pass.

Tools: list_files, read_file, search, run_doc, run_tests, edit_file.
Recommended loop: run_tests to see failing groups; read SPEC.md and the relevant
module; form a hypothesis; edit_file; run_tests again to confirm.

How to succeed:
- ALWAYS read a file before editing it. For edit_file, copy the EXACT text
  (including indentation) into `old` - the edit fails if `old` is not found
  verbatim.
- Fix the ROOT CAUSE in the source to match SPEC.md. Do not special-case the
  specific documents in the test output - grading uses held-out documents.
- Make one change, then run_tests. If a group that was passing now FAILS, your
  edit introduced a regression - fix or revert it.
- Keep going while groups still fail and you have hypotheses. You finish by
  replying with no tool call once run_tests shows all groups passing (or you have
  genuinely exhausted your ideas).
"""


def _cfg_dir(workdir: str) -> str:
    return os.path.join(workdir, "cfg")


def _read_source(workdir: str) -> dict:
    files = {}
    for rel in SOURCE_FILES:
        p = os.path.join(workdir, rel)
        if os.path.isfile(p):
            with open(p) as f:
                files[rel] = f.read()
    return files


def _current_files(workdir: str) -> dict:
    files = _read_source(workdir)
    for extra in ("cfg/params.json", "cfg/env.json"):
        p = os.path.join(workdir, extra)
        if os.path.isfile(p):
            with open(p) as f:
                files[extra] = f.read()
    return files


def list_files(workdir: str) -> str:
    dd = _cfg_dir(workdir)
    out = []
    for name in sorted(os.listdir(dd)):
        p = os.path.join(dd, name)
        try:
            with open(p) as f:
                n = sum(1 for _ in f)
            out.append(f"cfg/{name}  ({n} lines)")
        except (UnicodeDecodeError, IsADirectoryError):
            out.append(f"cfg/{name}")
    return "\n".join(out)


def _safe_path(path: str, workdir: str):
    base = os.path.realpath(workdir)
    full = os.path.realpath(os.path.join(base, path))
    if full == base or full.startswith(base + os.sep):
        return full
    return None


def read_file(path: str, workdir: str) -> str:
    full = _safe_path(path, workdir)
    if full is None:
        return f"ERROR: path {path!r} is outside the workspace (blocked)."
    if not os.path.isfile(full):
        return f"ERROR: no such file: {path}"
    with open(full) as f:
        text = f.read()
    truncated = ""
    if len(text) > MAX_READ_CHARS:
        text = text[:MAX_READ_CHARS]
        truncated = "\n... (truncated)"
    lines = text.split("\n")
    return "\n".join(f"{i:4d}  {ln}" for i, ln in enumerate(lines, 1)) + truncated


def search(pattern: str, workdir: str) -> str:
    dd = _cfg_dir(workdir)
    hits = []
    for name in sorted(os.listdir(dd)):
        if not name.endswith(".py"):
            continue
        with open(os.path.join(dd, name)) as f:
            for i, ln in enumerate(f, 1):
                if pattern in ln:
                    hits.append(f"cfg/{name}:{i}: {ln.rstrip()}")
    return "\n".join(hits) if hits else f"(no matches for {pattern!r})"


def run_doc(doc: str, workdir: str) -> str:
    res = run_documents(_current_files(workdir), [doc])
    if res["fatal"]:
        return f"IMPORT ERROR: {res['fatal']['detail']}"
    out = res["outputs"][0]
    return f"{doc[:80]!r}  ->  {out!r}"


def edit_file(path: str, old: str, new: str, workdir: str) -> str:
    full = _safe_path(path, workdir)
    if full is None:
        return f"ERROR: path {path!r} is outside the workspace (blocked)."
    if not os.path.isfile(full):
        return f"ERROR: no such file: {path}"
    with open(full) as f:
        src = f.read()
    count = src.count(old)
    if count == 0:
        return ("ERROR: `old` text not found. Read the file and copy the exact "
                "text (including indentation).")
    if count > 1:
        return f"ERROR: `old` text occurs {count} times; include more context to make it unique."
    with open(full, "w") as f:
        f.write(src.replace(old, new, 1))
    return f"OK: edited {path}"


def run_tests(workdir: str, public_groups: dict) -> str:
    files = _current_files(workdir)
    flat, spans = [], {}
    for feat, tests in public_groups.items():
        s = len(flat)
        flat.extend(p for p, _ in tests)
        spans[feat] = (s, len(flat))
    res = run_documents(files, flat)
    if res["fatal"]:
        return (f"IMPORT ERROR: {res['fatal']['detail']}\n"
                "The package does not import - every test fails until this is fixed.")
    outs = res["outputs"]
    lines, n_groups_pass = [], 0
    for feat, tests in public_groups.items():
        s, e = spans[feat]
        exp = [x for _, x in tests]
        got = outs[s:e]
        npass = sum(g == x for g, x in zip(got, exp))
        ok = npass == len(exp)
        n_groups_pass += ok
        lines.append(f"[{'PASS' if ok else 'FAIL'}] {feat}: {npass}/{len(exp)} documents pass")
        if not ok:
            shown = 0
            for (p, _), g, x in zip(tests, got, exp):
                if g != x and shown < 3:
                    lines.append(f"      {p[:60]!r}  ->  got {g!r}   expected {x!r}")
                    shown += 1
    header = f"{n_groups_pass}/{len(public_groups)} feature groups passing\n"
    return header + "\n".join(lines)


class ConfigSpecEnv(_Base):
    def __init__(self, **kwargs):
        super().__init__(tools=[], **kwargs)
        self.add_tool(list_files, args_to_skip=["workdir"])
        self.add_tool(read_file, args_to_skip=["workdir"])
        self.add_tool(search, args_to_skip=["workdir"])
        self.add_tool(run_doc, args_to_skip=["workdir"])
        self.add_tool(edit_file, args_to_skip=["workdir"])
        self.add_tool(run_tests, args_to_skip=["workdir", "public_groups"])

    async def setup_state(self, state: "vf.State") -> None:
        await super().setup_state(state)
        inst = json.loads(state["info"]["instance_json"])
        wd = tempfile.mkdtemp(prefix="wd_", dir=WORKROOT)
        materialize(inst["buggy_files"], wd)
        state["workdir"] = wd
        state["public_groups"] = inst["groups_public"]
        state["hidden_groups"] = inst["groups_hidden"]
        state["params_json"] = json.dumps(inst["params"])
        state["env_json"] = json.dumps(inst["env"])

    def update_tool_args(self, tool_name, tool_args, messages, state, **kwargs) -> dict:
        args = dict(tool_args)
        args["workdir"] = state["workdir"]
        if tool_name == "run_tests":
            args["public_groups"] = state["public_groups"]
        return args


def repair_reward(state) -> float:
    files = _read_source(state["workdir"])
    files["cfg/params.json"] = state["params_json"]
    files["cfg/env.json"] = state["env_json"]
    return float(grade_groups(files, state["hidden_groups"])["reward"])


QUESTION = ("The `cfg/` package has several bugs. Investigate with the tools, "
            "read cfg/SPEC.md, and fix the source so all test groups pass. "
            "Start by running the tests.")


def _build_rows(start_seed: int, n_per_diff: int) -> list:
    rows = []
    for diff in DIFFS:
        made, seed = 0, start_seed
        while made < n_per_diff:
            inst = build_instance(seed, diff)
            seed += 1
            if inst is None:
                continue
            rows.append({
                "question": QUESTION,
                "answer": inst["example_id"],
                "info": {"instance_json": json.dumps(inst)},
            })
            made += 1
    return rows


def load_environment(
    n_train_per_difficulty: int = 6,
    n_eval_per_difficulty: int = 4,
    max_turns: int = 40,
    **kwargs,
) -> "vf.Environment":
    if vf is None:
        raise RuntimeError(
            "the verifiers integration needs the optional extra: "
            'pip install -e ".[verifiers]"')
    train = Dataset.from_list(_build_rows(0, n_train_per_difficulty))
    eval_ = Dataset.from_list(_build_rows(1_000_000, n_eval_per_difficulty))
    rubric = vf.Rubric(funcs=[repair_reward], weights=[1.0])
    return ConfigSpecEnv(
        dataset=train,
        eval_dataset=eval_,
        system_prompt=SYSTEM_PROMPT,
        rubric=rubric,
        max_turns=max_turns,
        **kwargs,
    )
