"""Reference configuration processor (held-back oracle).

`evaluate(doc, params, env)` is ground truth for one test document. Documents may
contain a `++MERGE++` delimiter separating base and overlay JSON-like texts.
The pipeline: parse both parts, interpolate env vars, merge, coerce, normalize,
serialize to canonical JSON text.
"""

from __future__ import annotations

import json
import re

from .semantics import SemanticParams
from .syntax import ParseError, parse

_MERGE = "++MERGE++"
_LOOSE_BOOL = {
    "true": True, "false": False,
    "yes": True, "no": False,
    "on": True, "off": False,
    "1": True, "0": False,
}


def _parse_doc(doc: str, params: SemanticParams):
    if _MERGE in doc:
        base_t, over_t = doc.split(_MERGE, 1)
    else:
        base_t, over_t = doc, "{}"
    try:
        base = parse(base_t.strip(), params)
        overlay = parse(over_t.strip(), params)
    except ParseError:
        return params.error_token
    return base, overlay


def _resolve_env(name: str, env: dict[str, str], params: SemanticParams) -> str | None:
    if name in env:
        return env[name]
    if params.missing_env == "empty":
        return ""
    if params.missing_env == "keep_literal":
        return None
    return None  # error path


def _interp_str(s: str, env: dict[str, str], params: SemanticParams) -> str | None:
    if params.env_syntax == "dollar_brace":
        pat = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
    elif params.env_syntax == "dollar":
        pat = re.compile(r"\$([A-Za-z_][A-Za-z0-9_]*)")
    else:
        pat = re.compile(r"\{\{([A-Za-z_][A-Za-z0-9_]*)\}\}")

    out = []
    i = 0
    for m in pat.finditer(s):
        out.append(s[i:m.start()])
        val = _resolve_env(m.group(1), env, params)
        if val is None and params.missing_env == "error":
            return None
        if val is None:
            out.append(m.group(0))
        else:
            out.append(val)
        i = m.end()
    out.append(s[i:])
    return "".join(out)


def _interpolate(node, env: dict[str, str], params: SemanticParams):
    if isinstance(node, str):
        r = _interp_str(node, env, params)
        if r is None:
            raise ValueError("missing env")
        return r
    if isinstance(node, list):
        return [_interpolate(x, env, params) for x in node]
    if isinstance(node, dict):
        return {k: _interpolate(v, env, params) for k, v in node.items()}
    return node


def _coerce(node, params: SemanticParams):
    if isinstance(node, str):
        if params.number_coerce == "loose":
            t = node.strip()
            if t.isdigit() or (t.startswith("-") and t[1:].isdigit()):
                return int(t)
        if params.bool_strings == "loose" and node.lower() in _LOOSE_BOOL:
            return _LOOSE_BOOL[node.lower()]
        return node
    if isinstance(node, list):
        return [_coerce(x, params) for x in node]
    if isinstance(node, dict):
        return {k: _coerce(v, params) for k, v in node.items()}
    return node


def _merge_val(base, overlay, params: SemanticParams):
    if overlay is None:
        if params.null_merge == "skip":
            return base
        if params.null_merge == "delete_key":
            return None
        return None
    if isinstance(base, list) and isinstance(overlay, list):
        if params.array_merge == "replace":
            return overlay
        if params.array_merge == "append":
            return base + overlay
        out = list(base)
        for i, v in enumerate(overlay):
            if i < len(out):
                out[i] = _merge_val(out[i], v, params)
            else:
                out.append(v)
        return out
    if isinstance(base, dict) and isinstance(overlay, dict):
        if params.deep_merge == "shallow":
            out = dict(base)
            for k, v in overlay.items():
                if v is None and params.null_merge == "delete_key":
                    out.pop(k, None)
                elif v is None and params.null_merge == "skip":
                    continue
                else:
                    out[k] = v
            return out
        out = dict(base)
        for k, v in overlay.items():
            if v is None and params.null_merge == "delete_key":
                out.pop(k, None)
            elif v is None and params.null_merge == "skip":
                continue
            elif k in out and isinstance(out[k], (dict, list)) and isinstance(v, (dict, list)):
                out[k] = _merge_val(out[k], v, params)
            else:
                out[k] = v
        return out
    return overlay


def _normalize(node, params: SemanticParams):
    if isinstance(node, str) and params.empty_string == "as_null" and node == "":
        return None
    if isinstance(node, list):
        return [_normalize(x, params) for x in node]
    if isinstance(node, dict):
        out = {}
        for k, v in node.items():
            key = k.lower() if params.key_case == "lowercase" else k
            nv = _normalize(v, params)
            if nv is None and params.null_merge == "delete_key":
                continue
            out[key] = nv
        return out
    return node


def _serialize(node) -> str:
    return json.dumps(node, sort_keys=True, separators=(",", ":"))


def evaluate(doc: str, params: SemanticParams, env: dict[str, str]) -> str:
    parsed = _parse_doc(doc, params)
    if parsed == params.error_token:
        return params.error_token
    base, overlay = parsed
    try:
        base = _interpolate(base, env, params)
        overlay = _interpolate(overlay, env, params)
        merged = _merge_val(base, overlay, params)
        merged = _coerce(merged, params)
        merged = _normalize(merged, params)
        if merged is None:
            return "null"
        return _serialize(merged)
    except (ValueError, TypeError):
        return params.error_token
