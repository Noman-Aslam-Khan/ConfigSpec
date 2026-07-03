"""Out-of-distribution receipt.

A processor that keeps the familiar JSON defaults and ignores the per-instance
spec should sail through the visible tests and still score zero where it counts.
This receipt builds exactly that: a structurally correct engine pinned to the
prior semantics. Every hidden document is chosen so the dialect and the prior
disagree, so the familiar processor lands near zero on the hidden split. The
public documents, on the other hand, are places where the dialect and the prior
agree, so the same processor passes all of them. The result is a model that sees
green on run_tests yet earns nothing on the score, which is the trap: the only way
through is to read the spec and honor the deviation.
"""

from __future__ import annotations

import json
import os

from configspec.engine.semantics import SemanticParams, prior_params
from configspec.project_gen import generate_project
from configspec.sandbox import grade_groups

from analysis.stats import bootstrap_mean_ci, fmt_ci

EVAL = os.path.join(os.path.dirname(__file__), "out", "eval_set.json")
OUT = os.path.join(os.path.dirname(__file__), "out", "familiar_fix.json")
MD = os.path.join(os.path.dirname(__file__), "out", "familiar_fix.md")


def _familiar_files(inst):
    """Clean modules, but the package entry point is pinned to the prior semantics
    no matter which dialect params.json the grader provides."""
    params = SemanticParams.from_dict(inst["params"])
    files = generate_project(params, inst["env"], [])
    prior = json.dumps(prior_params().to_dict())
    init = files["cfg/__init__.py"]
    init = init.replace(
        'with open(os.path.join(_HERE, "params.json")) as _f:\n    PARAMS = json.load(_f)',
        "PARAMS = json.loads('''" + prior + "''')", 1)
    files["cfg/__init__.py"] = init
    return files


def _grade(files, inst, groups):
    src = {k: v for k, v in files.items() if k.endswith(".py")}
    src["cfg/params.json"] = json.dumps(inst["params"])
    src["cfg/env.json"] = json.dumps(inst["env"])
    return grade_groups(src, groups)["reward"]


def main():
    data = json.load(open(EVAL))
    n = len(data)
    rewards, gold_rewards, fam_public, gold_public = [], [], [], []
    for inst in data:
        fam = _familiar_files(inst)
        params = SemanticParams.from_dict(inst["params"])
        gold = generate_project(params, inst["env"], [])
        pub = inst["groups_public"]
        rewards.append(_grade(fam, inst, inst["groups_hidden"]))
        gold_rewards.append(_grade(gold, inst, inst["groups_hidden"]))
        fam_public.append(_grade(fam, inst, pub))
        gold_public.append(_grade(gold, inst, pub))
    m, lo, hi = bootstrap_mean_ci(rewards)
    fam_pub_mean = sum(fam_public) / n
    gold_pub_mean = sum(gold_public) / n
    fam_pub_all = sum(1 for r in fam_public if r >= 1.0 - 1e-9)
    print(f"Familiar-fix (standard JSON) receipt over {n} instances\n")
    print(f"  familiar fix  mean HIDDEN reward {fmt_ci((m, lo, hi), pct=False)}")
    print(f"  gold fix      mean HIDDEN reward {sum(gold_rewards)/n:.3f}")
    print(f"  familiar fix  mean PUBLIC reward {fam_pub_mean:.3f} "
          f"(passes all public: {fam_pub_all}/{n})")
    print(f"  gold fix      mean PUBLIC reward {gold_pub_mean:.3f}")
    solved = sum(1 for r in rewards if r >= 1.0 - 1e-9)
    print(f"  familiar fix solved HIDDEN (reward==1.0): {solved}/{n}")
    receipt = {"n": n, "familiar_mean": m, "familiar_hi": hi,
               "gold_mean": sum(gold_rewards) / n, "familiar_solved": solved,
               "familiar_public_mean": fam_pub_mean,
               "familiar_public_all_pass": fam_pub_all,
               "gold_public_mean": gold_pub_mean}
    with open(OUT, "w") as f:
        json.dump(receipt, f, indent=2)
    with open(MD, "w") as f:
        f.write("\n".join([
            "# Out-of-distribution receipt (configspec)", "",
            f"A processor pinned to the familiar JSON defaults, run against each "
            f"instance's spec over {n} held-out cases:", "",
            "| solution | mean HIDDEN reward | 95% CI | solves HIDDEN (==1.0) | mean PUBLIC reward |",
            "|---|---|---|---|---|",
            f"| familiar (standard JSON) | {m:.4f} | {lo:.4f}-{hi:.4f} | {solved}/{n} | {fam_pub_mean:.4f} |",
            f"| gold (this dialect) | {sum(gold_rewards)/n:.4f} | (n/a) | {n}/{n} | {gold_pub_mean:.4f} |", "",
            "Each hidden document sits where the dialect and standard JSON disagree, so a "
            "processor that only knows standard JSON scores 0 there. The public documents "
            f"are picked where the two agree, so the familiar processor clears every one "
            f"({fam_pub_all}/{n} instances at public reward 1.0). run_tests reads all green "
            "while the hidden score stays at 0. That gap is the whole point: the spec is the "
            "only place the deviation is stated.",
        ]) + "\n")
    ok = hi < 0.15 and solved == 0 and fam_pub_all == n
    print(f"\nRESULT: {'PASS' if ok else 'REVIEW'}  "
          f"(familiar fix: 0 on hidden, passes every public test)   "
          f"receipts -> {OUT} , {MD}")


if __name__ == "__main__":
    main()
