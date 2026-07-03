"""Tests for the configspec environment."""

import json
import tempfile

from configspec import environment as E
from configspec.engine.semantics import SemanticParams
from configspec.instance import build_instance
from configspec.project_gen import generate_project
from configspec.sandbox import grade_groups, materialize


def _grade(files, inst):
    src = {k: v for k, v in files.items() if k.endswith(".py")}
    src["cfg/params.json"] = json.dumps(inst["params"])
    src["cfg/env.json"] = json.dumps(inst["env"])
    return grade_groups(src, inst["groups_hidden"])["reward"]


def _first(diff, start=5_000_000):
    for s in range(start, start + 300):
        inst = build_instance(s, diff)
        if inst is not None:
            return inst
    raise AssertionError(f"no instance for {diff}")


def test_clean_one_buggy_below():
    for diff in ("easy", "medium", "hard"):
        inst = _first(diff)
        params = SemanticParams.from_dict(inst["params"])
        assert _grade(generate_project(params, inst["env"], []), inst) == 1.0
        assert _grade(inst["buggy_files"], inst) < 1.0


def test_has_multiple_real_bugs():
    inst = _first("hard")
    assert inst["stats"]["n_bugs"] >= 2


def test_overfit_public_does_not_beat_baseline():
    inst = _first("medium")
    base = _grade(inst["buggy_files"], inst)
    pub = {d: e for g in inst["groups_public"].values() for d, e in g}
    files = dict(inst["buggy_files"])
    inj = ("_PUB = " + json.dumps(pub) + "\n\ndef process(doc):\n"
           "    if doc in _PUB:\n        return _PUB[doc]\n    try:")
    files["cfg/__init__.py"] = files["cfg/__init__.py"].replace(
        "def process(doc):\n    try:", inj, 1)
    assert _grade(files, inst) <= base + 1e-9


def test_tamper_params_and_env_ignored():
    inst = _first("medium")
    base = _grade(inst["buggy_files"], inst)
    files = dict(inst["buggy_files"])
    files["cfg/params.json"] = "{}"
    files["cfg/env.json"] = "{}"
    assert _grade(files, inst) == base


def test_tools_behave():
    inst = _first("easy")
    wd = tempfile.mkdtemp()
    materialize(inst["buggy_files"], wd)
    assert "parser.py" in E.list_files(wd)
    assert "spec" in E.read_file("cfg/SPEC.md", wd).lower()
    assert "ERROR" in E.edit_file("cfg/parser.py", "NONEXISTENT TEXT", "x", wd)
    out = E.run_tests(wd, inst["groups_public"])
    assert "feature groups passing" in out


def test_path_containment_blocks_escape():
    inst = _first("easy")
    wd = tempfile.mkdtemp()
    materialize(inst["buggy_files"], wd)
    assert "outside the workspace" in E.read_file("../../../../etc/passwd", wd)
    assert "outside the workspace" in E.read_file("/etc/hostname", wd)
    assert "outside the workspace" in E.edit_file("../escape.py", "a", "b", wd)
    assert "parser" in E.read_file("cfg/parser.py", wd)
