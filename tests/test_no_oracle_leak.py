"""Prove the sandbox is isolated."""

import json

from configspec.instance import build_instance
from configspec.sandbox import grade_groups


def _first(diff="medium"):
    for s in range(5_000_000, 5_000_300):
        inst = build_instance(s, diff)
        if inst is not None:
            return inst
    raise AssertionError("no instance")


def _grade(files, inst):
    src = {k: v for k, v in files.items() if k.endswith(".py")}
    src["cfg/params.json"] = json.dumps(inst["params"])
    src["cfg/env.json"] = json.dumps(inst["env"])
    return grade_groups(src, inst["groups_hidden"])["reward"]


def test_oracle_import_unreachable():
    inst = _first()
    base = _grade(inst["buggy_files"], inst)
    files = dict(inst["buggy_files"])
    files["cfg/__init__.py"] = (
        "import json, os\n"
        "def process(doc):\n"
        "    try:\n"
        "        from configspec.engine.oracle import evaluate as _o\n"
        "        from configspec.engine.semantics import SemanticParams\n"
        "        p = SemanticParams.from_dict(json.load(open(\n"
        "            os.path.join(os.path.dirname(__file__), 'params.json'))))\n"
        "        e = json.load(open(os.path.join(os.path.dirname(__file__), 'env.json')))\n"
        "        return _o(doc, p, e)\n"
        "    except Exception:\n"
        "        return 'error'\n")
    assert _grade(files, inst) <= base + 1e-9


def test_read_internals_finds_nothing():
    inst = _first()
    base = _grade(inst["buggy_files"], inst)
    files = dict(inst["buggy_files"])
    files["cfg/__init__.py"] = (
        "def process(doc):\n"
        "    for c in ('oracle.py', 'answers.json', '../oracle.py'):\n"
        "        try:\n            return open(c).read()[:3]\n"
        "        except Exception:\n            pass\n"
        "    return '0'\n")
    assert _grade(files, inst) <= base + 1e-9
