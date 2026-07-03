"""Contamination and originality checks.

Three things are verified automatically across the held-out set:

1. Split isolation. Inside an instance the public documents never overlap the
   hidden ones, and no hidden document text shows up in SPEC.md. Nothing the agent
   can read hands it a scored answer.

2. No portable answer table. The same document string can turn up in several
   instances, but its correct output depends on that instance's sampled dialect
   and env map. We report how often a repeated document has more than one correct
   output, and we run a leave-one-out majority-vote attack to show a table built
   from other instances does not solve this one.

3. Freshness. Instances are generated from seeds, so the dialects are essentially
   all distinct. There is no fixed dataset that could have leaked into
   pre-training; the shifted config dialect is specific to this environment.
"""

from __future__ import annotations

import json
import os
from collections import defaultdict

EVAL = os.path.join(os.path.dirname(__file__), "out", "eval_set.json")
OUT = os.path.join(os.path.dirname(__file__), "out", "contamination.json")
MD = os.path.join(os.path.dirname(__file__), "out", "contamination.md")


def main():
    data = json.load(open(EVAL))
    n = len(data)

    # 1. visible/hidden isolation
    overlap_violations, spec_leaks = 0, 0
    for inst in data:
        pub = {p for g in inst["groups_public"].values() for p, _ in g}
        hid = {p for g in inst["groups_hidden"].values() for p, _ in g}
        overlap_violations += len(pub & hid)
        spec = inst["buggy_files"].get("cfg/SPEC.md", "")
        spec_leaks += sum(1 for p in hid if ("\n    " + repr(p) + "\n") in spec)

    outputs_by_pat = defaultdict(set)
    votes = defaultdict(lambda: defaultdict(int))
    occ_instances = defaultdict(set)
    for inst in data:
        for g in inst["groups_hidden"].values():
            for p, out in g:
                outputs_by_pat[p].add(out)
                votes[p][out] += 1
                occ_instances[p].add(inst["seed"])
    recurring = [p for p, seeds in occ_instances.items() if len(seeds) > 1]
    ambiguous = [p for p in recurring if len(outputs_by_pat[p]) > 1]
    amb_rate = (len(ambiguous) / len(recurring)) if recurring else 1.0

    # Leave-one-out attack: the vote for each instance is built only from the
    # other instances, so it stands in for a table transferred from a pool rather
    # than one that has already seen this instance.
    key_rewards = []
    for i, inst in enumerate(data):
        votes_loo = defaultdict(lambda: defaultdict(int))
        for j, other in enumerate(data):
            if j == i:
                continue
            for g in other["groups_hidden"].values():
                for p, out in g:
                    votes_loo[p][out] += 1
        majority = {p: max(v.items(), key=lambda kv: kv[1])[0]
                    for p, v in votes_loo.items() if v}
        groups = inst["groups_hidden"]
        npass = 0
        for g in groups.values():
            if all(majority.get(p, "__missing__") == out for p, out in g):
                npass += 1
        key_rewards.append(npass / len(groups) if groups else 0)
    global_key_reward = sum(key_rewards) / n

    # 3. freshness: distinct dialects
    dialects = {json.dumps(inst["params"], sort_keys=True) for inst in data}
    distinct_rate = len(dialects) / n

    print(f"Contamination and originality checks over {n} instances\n")
    print("1. Split isolation")
    print(f"   public/hidden document overlaps: {overlap_violations}  (want 0)")
    print(f"   hidden documents leaked into SPEC.md: {spec_leaks}  (want 0)")
    print("\n2. No portable answer table")
    print(f"   documents seen in more than one instance: {len(recurring)}")
    print(f"   of those, ambiguous (>1 correct output): {len(ambiguous)}  "
          f"({amb_rate*100:.1f}%)")
    print(f"   leave-one-out majority-vote table solves: {global_key_reward*100:.1f}% "
          f"mean reward")
    print("\n3. Freshness")
    print(f"   distinct sampled dialects: {len(dialects)}/{n}  ({distinct_rate*100:.1f}%)")

    receipt = {
        "n": n, "overlap_violations": overlap_violations, "spec_leaks": spec_leaks,
        "recurring_docs": len(recurring), "ambiguous_docs": len(ambiguous),
        "ambiguous_rate": amb_rate, "global_key_reward": global_key_reward,
        "distinct_dialects": len(dialects), "distinct_rate": distinct_rate,
    }
    with open(OUT, "w") as f:
        json.dump(receipt, f, indent=2)
    with open(MD, "w") as f:
        f.write("\n".join([
            "# Contamination and originality checks (configspec)", "",
            f"Across {n} held-out instances:", "",
            "| check | value | target |",
            "|---|---|---|",
            f"| public/hidden document overlaps | {overlap_violations} | 0 |",
            f"| hidden documents leaked into SPEC.md | {spec_leaks} | 0 |",
            f"| documents seen in more than one instance | {len(recurring)} | (info) |",
            f"| ambiguous repeats (>1 correct output) | {len(ambiguous)} ({amb_rate*100:.1f}%) | higher is better |",
            f"| leave-one-out answer table reward | {global_key_reward*100:.1f}% | below solving |",
            f"| distinct sampled dialects | {len(dialects)}/{n} ({distinct_rate*100:.1f}%) | near 100% |",
            "", "A memorized document to output table does not carry over: the right "
            "answer hinges on each instance's sampled dialect and env map.",
        ]) + "\n")
    ok = (overlap_violations == 0 and spec_leaks == 0 and global_key_reward < 0.80
          and distinct_rate > 0.95)
    print(f"\nRESULT: {'PASS' if ok else 'REVIEW'}   receipts -> {OUT} , {MD}")


if __name__ == "__main__":
    main()
