"""Standalone rollout driver used by the leaderboard.

It mirrors the environment's tool set and reward through an ordinary
OpenAI-compatible chat client, which lets us score any hosted model without
pulling in a training framework. Each rollout runs against its own working
directory, and the final reward is taken from a clean checkout with the canonical
params and env injected, matching what the verifiers wrapper does.
"""

from __future__ import annotations

import json
import tempfile

from configspec import environment as E
from configspec.sandbox import grade_groups, materialize

TOOLS_SPEC = [
    {"type": "function", "function": {
        "name": "list_files", "description": "List the package files with line counts.",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "read_file", "description": "Read a file (e.g. 'cfg/merge.py' or 'cfg/SPEC.md') with line numbers.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string"}}, "required": ["path"]}}},
    {"type": "function", "function": {
        "name": "search", "description": "Search the source modules for a substring.",
        "parameters": {"type": "object", "properties": {
            "pattern": {"type": "string"}}, "required": ["pattern"]}}},
    {"type": "function", "function": {
        "name": "run_doc", "description": "Run the current package on one config document and show its output.",
        "parameters": {"type": "object", "properties": {
            "doc": {"type": "string"}}, "required": ["doc"]}}},
    {"type": "function", "function": {
        "name": "run_tests", "description": "Run the public tests, grouped by feature, and report pass/fail.",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "edit_file", "description": "Replace exact unique text `old` with `new` in `path`.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string"}, "old": {"type": "string"}, "new": {"type": "string"}},
            "required": ["path", "old", "new"]}}},
]


def _dispatch(name, args, wd, public_groups):
    try:
        if name == "list_files":
            return E.list_files(wd)
        if name == "read_file":
            return E.read_file(args["path"], wd)
        if name == "search":
            return E.search(args["pattern"], wd)
        if name == "run_doc":
            return E.run_doc(args["doc"], wd)
        if name == "run_tests":
            return E.run_tests(wd, public_groups)
        if name == "edit_file":
            return E.edit_file(args["path"], args["old"], args["new"], wd)
        return f"ERROR: unknown tool {name}"
    except Exception as e:  # keep the rollout alive on a bad tool call
        return f"ERROR: {type(e).__name__}: {e}"


def _grade(wd, inst):
    files = E._read_source(wd)
    files["cfg/params.json"] = json.dumps(inst["params"])
    files["cfg/env.json"] = json.dumps(inst["env"])
    return grade_groups(files, inst["groups_hidden"])


def run_rollout(inst, client, model, max_turns=40, temperature=0.0,
                max_tokens=1400) -> dict:
    wd = tempfile.mkdtemp(prefix="lb_")
    materialize(inst["buggy_files"], wd)
    public_groups = inst["groups_public"]
    messages = [
        {"role": "system", "content": E.SYSTEM_PROMPT},
        {"role": "user", "content": E.QUESTION},
    ]
    n_tool_calls, n_edits, error = 0, 0, None
    for _turn in range(max_turns):
        try:
            resp = client.chat.completions.create(
                model=model, messages=messages, tools=TOOLS_SPEC,
                temperature=temperature, max_tokens=max_tokens)
        except Exception as e:
            error = f"{type(e).__name__}: {e}"
            break
        msg = resp.choices[0].message
        tcs = msg.tool_calls or []
        messages.append({
            "role": "assistant",
            "content": msg.content or "",
            "tool_calls": [
                {"id": tc.id, "type": "function",
                 "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                for tc in tcs],
        })
        if not tcs:
            break   # model chose to stop
        for tc in tcs:
            n_tool_calls += 1
            name = tc.function.name
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            if name == "edit_file":
                n_edits += 1
            result = _dispatch(name, args, wd, public_groups)
            messages.append({"role": "tool", "tool_call_id": tc.id,
                             "content": str(result)[:4000]})
    graded = _grade(wd, inst)
    reward = graded["reward"]
    passed = graded["passed"]
    return {
        "example_id": inst["example_id"],
        "difficulty": inst["difficulty"],
        "model": model,
        "reward": reward,
        "solved": reward >= 1.0 - 1e-9,
        "baseline_reward": inst["baseline_reward"],
        "improved": reward > inst["baseline_reward"] + 1e-9,
        "regressed": reward < inst["baseline_reward"] - 1e-9,
        "n_tool_calls": n_tool_calls,
        "n_edits": n_edits,
        "gave_up_no_edit": n_edits == 0,
        "features": sorted(passed.keys()),
        "failed_features": sorted(f for f, ok in passed.items() if not ok),
        "error": error,
    }
