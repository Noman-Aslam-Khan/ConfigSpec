"""Render SPEC.md from SemanticParams."""

from __future__ import annotations

from .oracle import evaluate
from .semantics import SemanticParams, prior_params, sample_params

_RULES = {
    "bool_strings": {
        "strict": "Only `true` and `false` are boolean literals.",
        "loose": "Boolean literals include `true`, `false`, `yes`, `no`, `on`, `off`, `1`, `0`.",
    },
    "null_merge": {
        "overwrite": "When merging, `null` in the overlay overwrites the base value.",
        "skip": "When merging, `null` in the overlay leaves the base value unchanged.",
        "delete_key": "When merging, `null` in the overlay deletes the key from the result.",
    },
    "number_coerce": {
        "strict": "Strings stay strings; only JSON numeric literals are numbers.",
        "loose": "All-digit strings coerce to integers after parsing.",
    },
    "key_case": {
        "sensitive": "Object keys are case-sensitive.",
        "lowercase": "Object keys are folded to lowercase in the output.",
    },
    "duplicate_keys": {
        "error": "Duplicate keys in one object are a parse error.",
        "last_wins": "Duplicate keys: the last occurrence wins.",
        "first_wins": "Duplicate keys: the first occurrence wins.",
    },
    "array_merge": {
        "replace": "Array merge replaces the base array entirely.",
        "append": "Array merge appends overlay elements after base elements.",
        "merge_index": "Array merge merges element-by-index recursively.",
    },
    "env_syntax": {
        "dollar_brace": "Env interpolation uses `${NAME}` in strings.",
        "dollar": "Env interpolation uses `$NAME` in strings.",
        "mustache": "Env interpolation uses `{{NAME}}` in strings.",
    },
    "empty_string": {
        "keep": "Empty strings remain empty strings in output.",
        "as_null": "Empty strings become `null` in output.",
    },
    "comments": {
        "none": "Comments are not allowed.",
        "hash": "Line comments start with `#` and run to end of line.",
        "slash": "Line comments start with `//` and run to end of line.",
    },
    "trailing_comma": {
        "reject": "Trailing commas before `}` or `]` are a parse error.",
        "allow": "Trailing commas before `}` or `]` are allowed.",
    },
    "deep_merge": {
        "deep": "Object merge is recursive for nested objects.",
        "shallow": "Object merge replaces top-level keys only.",
    },
    "missing_env": {
        "error": "Missing env vars are an error.",
        "empty": "Missing env vars expand to empty string.",
        "keep_literal": "Missing env vars leave the interpolation token unchanged.",
    },
}


def _env_block(env: dict[str, str]) -> str:
    lines = ["| Variable | Value |", "|---|---|"]
    for k, v in sorted(env.items()):
        lines.append(f"| `{k}` | `{v}` |")
    return "\n".join(lines)


def render_spec(params: SemanticParams, env: dict[str, str]) -> str:
    p = prior_params()
    lines = [
        "# Configuration processor specification",
        "",
        "This instance defines how `cfg.process(doc)` parses, merges, interpolates,",
        "coerces, and serializes configuration documents.",
        "",
        "## Document format",
        "",
        "Each document is JSON-like text. Optional merge: put `++MERGE++` between a",
        "base document and an overlay document. If omitted, overlay is `{}`.",
        "",
        "Env vars for this instance:",
        "",
        _env_block(env),
        "",
        "## Rules",
        "",
    ]
    for field, opts in _RULES.items():
        val = getattr(params, field)
        lines.append(f"- **{field.replace('_', ' ')}**: {opts[val]}")
    lines.extend([
        "",
        "## Worked examples",
        "",
    ])
    rng_docs = [
        ('{"x":1}', "single object"),
        ('{"a":"${HOME}"}', "env interpolation"),
        ('{"a":1}++MERGE++{"b":2}', "merge"),
    ]
    for i, (doc, label) in enumerate(rng_docs, 1):
        out = evaluate(doc, params, env)
        lines.append(f"{i}. `{label}`: input `{doc}` → `{out}`")
    lines.append("")
    return "\n".join(lines)
