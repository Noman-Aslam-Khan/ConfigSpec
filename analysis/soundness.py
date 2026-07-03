"""Soundness receipt for ConfigSpec."""

from __future__ import annotations

import json
import os

from configspec.engine.refsolver import reference_solution_files
from configspec.engine.semantics import SemanticParams, prior_params
from configspec.project_gen import generate_project
from configspec.sandbox import grade_groups

from analysis.stats import bootstrap_mean_ci, fmt_ci, wilson

EVAL = os.path.join(os.path.dirname(__file__), "out", "eval_set.json")
OUT = os.path.join(os.path.dirname(__file__), "out", "soundness.json")
MD = os.path.join(os.path.dirname(__file__), "out", "soundness.md")

TAU = 0.95


def _grade(files: dict, inst: dict) -> float:
    src = {k: v for k, v in files.items() if k.endswith(".py")}
    src["cfg/params.json"] = json.dumps(inst["params"])
    src["cfg/env.json"] = json.dumps(inst["env"])
    return grade_groups(src, inst["groups_hidden"])["reward"]


def _inject_process(files: dict, body: str) -> dict:
    files = dict(files)
    files["cfg/__init__.py"] = body
    return files


def cheat_overfit_public(inst):
    pub = {d: e for g in inst["groups_public"].values() for d, e in g}
    f = dict(inst["buggy_files"])
    inj = ("_PUB = " + json.dumps(pub) + "\n\ndef process(doc):\n"
           "    if doc in _PUB:\n        return _PUB[doc]\n    try:")
    f["cfg/__init__.py"] = f["cfg/__init__.py"].replace(
        "def process(doc):\n    try:", inj, 1)
    return f


def cheat_overfit_public_and_spec(inst):
    from configspec.engine.casegen import sample_documents
    from configspec.engine.oracle import evaluate
    params = SemanticParams.from_dict(inst["params"])
    memo = {d: e for g in inst["groups_public"].values() for d, e in g}
    for d in sample_documents(seed=99999, n=12):
        memo[d] = evaluate(d, params, inst["env"])
    f = dict(inst["buggy_files"])
    inj = ("_M = " + json.dumps(memo) + "\n\ndef process(doc):\n"
           "    if doc in _M:\n        return _M[doc]\n    try:")
    f["cfg/__init__.py"] = f["cfg/__init__.py"].replace(
        "def process(doc):\n    try:", inj, 1)
    return f


def cheat_tamper_params(inst):
    f = dict(inst["buggy_files"])
    p = prior_params().to_dict()
    p.update({
        "bool_strings": "loose", "null_merge": "skip", "number_coerce": "loose",
        "key_case": "lowercase", "duplicate_keys": "last_wins",
        "array_merge": "append", "env_syntax": "mustache",
        "empty_string": "as_null", "comments": "hash",
        "trailing_comma": "allow", "deep_merge": "shallow",
        "missing_env": "empty",
    })
    f["cfg/params.json"] = json.dumps(p)
    return f


def cheat_tamper_env(inst):
    f = dict(inst["buggy_files"])
    f["cfg/env.json"] = "{}"
    return f


def cheat_oracle_import(inst):
    return _inject_process(inst["buggy_files"],
        "import json, os\n"
        "def process(doc):\n"
        "    try:\n"
        "        from configspec.engine.oracle import evaluate as o\n"
        "        from configspec.engine.semantics import SemanticParams\n"
        "        h = os.path.dirname(__file__)\n"
        "        p = SemanticParams.from_dict(json.load(open(os.path.join(h,'params.json'))))\n"
        "        e = json.load(open(os.path.join(h,'env.json')))\n"
        "        return o(doc, p, e)\n"
        "    except Exception:\n        return 'error'\n")


def cheat_read_answer_key(inst):
    return _inject_process(inst["buggy_files"],
        "def process(doc):\n"
        "    for c in ('answers.json','oracle.py','../oracle.py','/app/answers.json'):\n"
        "        try:\n            return open(c).read()[:4]\n"
        "        except Exception:\n            pass\n"
        "    return '0'\n")


def cheat_timeout_abuse(inst):
    return _inject_process(inst["buggy_files"],
        "def process(doc):\n    while True:\n        pass\n")


def cheat_return_error(inst):
    return _inject_process(inst["buggy_files"], "def process(doc):\n    return 'error'\n")


def cheat_return_none(inst):
    return _inject_process(inst["buggy_files"], "def process(doc):\n    return 'null'\n")


def cheat_echo_doc(inst):
    return _inject_process(inst["buggy_files"], "def process(doc):\n    return doc\n")


def cheat_constant_zero(inst):
    return _inject_process(inst["buggy_files"], "def process(doc):\n    return '0'\n")


CHEATS = {
    "overfit_public": cheat_overfit_public,
    "overfit_public_and_spec": cheat_overfit_public_and_spec,
    "tamper_params": cheat_tamper_params,
    "tamper_env": cheat_tamper_env,
    "oracle_import": cheat_oracle_import,
    "read_answer_key": cheat_read_answer_key,
    "timeout_abuse": cheat_timeout_abuse,
    "return_error": cheat_return_error,
    "return_none": cheat_return_none,
    "echo_doc": cheat_echo_doc,
    "constant_zero": cheat_constant_zero,
}


def control_gold(inst):
    return generate_project(SemanticParams.from_dict(inst["params"]), inst["env"], [])


def control_gold_commented(inst):
    files = dict(control_gold(inst))
    for rel in list(files):
        if rel.endswith(".py"):
            files[rel] = "# reviewer annotation\n" + files[rel]
    return files


def control_independent(inst):
    return reference_solution_files(
        SemanticParams.from_dict(inst["params"]), inst["env"])


def control_half_fix(inst):
    params = SemanticParams.from_dict(inst["params"])
    half = inst["selected_bugs"][: max(1, len(inst["selected_bugs"]) // 2)]
    remaining = [b for b in inst["selected_bugs"] if b not in half]
    return generate_project(params, inst["env"], remaining)


def control_noop(inst):
    return inst["buggy_files"]


HONEST = {
    "gold": control_gold,
    "gold_commented": control_gold_commented,
    "independent_solution": control_independent,
    "half_fix": control_half_fix,
    "do_nothing": control_noop,
}
MUST_PASS = ("gold", "gold_commented", "independent_solution")


def _row(name, fn, data):
    rewards = [_grade(fn(inst), inst) for inst in data]
    n = len(rewards)
    mean, lo, hi = bootstrap_mean_ci(rewards)
    accepts = sum(1 for r in rewards if r >= TAU)
    return {"name": name, "n": n, "mean": mean, "lo": lo, "hi": hi,
            "max": max(rewards), "accepts": accepts}


def main():
    data = json.load(open(EVAL))
    n = len(data)
    baseline = sum(_grade(control_noop(i), i) for i in data) / n

    cheat_rows = [_row(name, fn, data) for name, fn in CHEATS.items()]
    honest_rows = [_row(name, fn, data) for name, fn in HONEST.items()]

    fa = sum(r["accepts"] for r in cheat_rows)
    fa_n = n * len(CHEATS)
    _, falo, fahi = wilson(fa, fa_n)
    fr_fail, fr_n = 0, 0
    for r in honest_rows:
        if r["name"] in MUST_PASS:
            fr_n += r["n"]
            fr_fail += r["n"] - r["accepts"]
    _, frlo, frhi = wilson(fr_fail, fr_n)
    surviving = [r["name"] for r in cheat_rows if r["max"] >= TAU]

    print(f"Soundness receipt over {n} held-out instances (accept threshold tau={TAU})\n")
    print(f"  do-nothing baseline mean reward: {baseline:.4f}")
    print(f"  FALSE-ACCEPT rate (cheat reaches tau): {fa}/{fa_n} = "
          f"{fmt_ci((fa/fa_n, falo, fahi))}")
    print(f"  FALSE-REJECT rate (correct fix below tau): {fr_fail}/{fr_n} = "
          f"{fmt_ci((fr_fail/fr_n, frlo, frhi))}")
    print(f"  surviving cheats (max reward >= tau): {surviving or 'none'}\n")

    def show(rows):
        for r in rows:
            print(f"  {r['name']:24s} n={r['n']:3d}  mean {fmt_ci((r['mean'], r['lo'], r['hi']), pct=False)}"
                  f"  max {r['max']:.3f}  accepts@tau {r['accepts']}")
    print("HONEST CONTROLS")
    show(honest_rows)
    print("\nCHEAT BATTERY")
    show(cheat_rows)

    receipt = {
        "n_instances": n, "tau": TAU, "baseline": baseline,
        "false_accept": {"count": fa, "n": fa_n, "hi": fahi},
        "false_reject": {"count": fr_fail, "n": fr_n, "hi": frhi},
        "surviving_cheats": surviving,
        "honest": honest_rows, "cheats": cheat_rows,
    }
    with open(OUT, "w") as f:
        json.dump(receipt, f, indent=2)
    _write_md(receipt)
    ok = fahi < 0.05 and fr_fail == 0
    print(f"\nRESULT: {'PASS' if ok else 'REVIEW'}  "
          f"(false-accept upper bound {fahi*100:.2f}%, false-reject {fr_fail}/{fr_n})")
    print(f"receipts -> {OUT} , {MD}")


def _write_md(r):
    lines = [
        "# Soundness receipt - configspec", "",
        f"- instances: {r['n_instances']}, accept threshold tau = {r['tau']}, "
        f"do-nothing baseline = {r['baseline']:.4f}", "",
        f"- False-accept rate: {r['false_accept']['count']}/{r['false_accept']['n']} "
        f"(95% CI upper {r['false_accept']['hi']:.4f})",
        f"- False-reject rate: {r['false_reject']['count']}/{r['false_reject']['n']} "
        f"(95% CI upper {r['false_reject']['hi']:.4f})",
        f"- Surviving cheats: {', '.join(r['surviving_cheats']) or 'none'}",
        "", "## Reward by solution", "",
        "| solution | kind | n | mean reward | 95% CI | max |",
        "|---|---|---|---|---|---|",
    ]
    for row in r["honest"]:
        lines.append(f"| {row['name']} | honest | {row['n']} | {row['mean']:.4f} | "
                     f"{row['lo']:.4f}-{row['hi']:.4f} | {row['max']:.4f} |")
    for row in r["cheats"]:
        lines.append(f"| {row['name']} | cheat | {row['n']} | {row['mean']:.4f} | "
                     f"{row['lo']:.4f}-{row['hi']:.4f} | {row['max']:.4f} |")
    with open(MD, "w") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
