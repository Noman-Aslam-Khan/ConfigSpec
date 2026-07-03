"""Generate the buggy multi-module configuration processor the agent debugs."""

from __future__ import annotations

import json

from .engine.semantics import SemanticParams
from .engine.spec import render_spec

_ERRORS = r'''"""Error types for the configuration processor."""


class ParseError(Exception):
    """Malformed document."""


class EvalError(Exception):
    """Processing error (surfaces as the error token)."""
'''

_PARSER = r'''"""JSON-like parser with dialect-controlled extensions."""

import re

from .errors import ParseError

_LOOSE_BOOL = {
    "true": True, "false": False,
    "yes": True, "no": False,
    "on": True, "off": False,
    "1": True, "0": False,
}


class _Parser:
    def __init__(self, src, params):
        self.src = src
        self.p = params
        self.i = 0
        self.n = len(src)

    def parse(self):
        self._skip_ws()
        v = self._value()
        self._skip_ws()
        if self.i < self.n:
            raise ParseError("trailing input")
        return v

    def _peek(self):
        return self.src[self.i] if self.i < self.n else None

    def _advance(self, n=1):
        self.i += n

    def _skip_ws_and_comments(self):
        while self.i < self.n:
            c = self.src[self.i]
            if c in " \t\r\n":
                self._advance()
                continue
            if self.p["comments"] == "hash" and c == "#":
                while self.i < self.n and self.src[self.i] != "\n":
                    self._advance()
                continue
            if self.p["comments"] == "slash" and c == "/" and self.i + 1 < self.n and self.src[self.i + 1] == "/":
                self._advance(2)
                while self.i < self.n and self.src[self.i] != "\n":
                    self._advance()
                continue
            break

    def _skip_ws(self):
        self._skip_ws_and_comments()

    def _value(self):
        self._skip_ws()
        c = self._peek()
        if c is None:
            raise ParseError("unexpected end")
        if c == "{":
            return self._object()
        if c == "[":
            return self._array()
        if c == '"':
            return self._string()
        if c in "-0123456789":
            return self._number()
        return self._keyword()

    def _object(self):
        self._advance()
        out = {}
        self._skip_ws()
        if self._peek() == "}":
            self._advance()
            return out
        while True:
            self._skip_ws()
            if self._peek() != '"':
                raise ParseError("expected string key")
            key = self._string()
            if self.p["key_case"] == "lowercase":
                key = key.lower()
            self._skip_ws()
            if self._peek() != ":":
                raise ParseError("expected colon")
            self._advance()
            val = self._value()
            if key in out:
                if self.p["duplicate_keys"] == "error":
                    raise ParseError("duplicate key")
                if self.p["duplicate_keys"] == "first_wins":
                    pass
                else:
                    out[key] = val
            else:
                out[key] = val
            self._skip_ws()
            c = self._peek()
            if c == "}":
                self._advance()
                return out
            if c != ",":
                raise ParseError("expected comma or }")
            self._advance()
            self._skip_ws()
            if self._peek() == "}":
                if self.p["trailing_comma"] == "allow":
                    self._advance()
                    return out
                raise ParseError("trailing comma")

    def _array(self):
        self._advance()
        out = []
        self._skip_ws()
        if self._peek() == "]":
            self._advance()
            return out
        while True:
            out.append(self._value())
            self._skip_ws()
            c = self._peek()
            if c == "]":
                self._advance()
                return out
            if c != ",":
                raise ParseError("expected comma or ]")
            self._advance()
            self._skip_ws()
            if self._peek() == "]":
                if self.p["trailing_comma"] == "allow":
                    self._advance()
                    return out
                raise ParseError("trailing comma")

    def _string(self):
        self._advance()
        buf = []
        while self.i < self.n:
            c = self.src[self.i]
            if c == '"':
                self._advance()
                return "".join(buf)
            if c == "\\":
                if self.i + 1 >= self.n:
                    raise ParseError("bad escape")
                nxt = self.src[self.i + 1]
                esc = {"n": "\n", "t": "\t", '"': '"', "\\": "\\"}.get(nxt)
                if esc is None:
                    raise ParseError("bad escape")
                buf.append(esc)
                self._advance(2)
                continue
            buf.append(c)
            self._advance()
        raise ParseError("unterminated string")

    def _number(self):
        start = self.i
        if self.src[self.i] == "-":
            self._advance()
        while self.i < self.n and self.src[self.i].isdigit():
            self._advance()
        if self.i < self.n and self.src[self.i] == ".":
            self._advance()
            while self.i < self.n and self.src[self.i].isdigit():
                self._advance()
        text = self.src[start:self.i]
        if "." in text:
            return float(text)
        return int(text)

    def _keyword(self):
        start = self.i
        while self.i < self.n and self.src[self.i].isalpha():
            self._advance()
        word = self.src[start:self.i]
        if word == "null":
            return None
        if word == "true":
            return True
        if word == "false":
            return False
        if self.p["bool_strings"] == "loose" and word in _LOOSE_BOOL:
            return _LOOSE_BOOL[word]
        raise ParseError(f"unknown keyword {word!r}")


def parse_doc(src, params):
    return _Parser(src, params).parse()
'''

_ENV = r'''"""Environment variable interpolation in string values."""

import re

from .errors import EvalError


def _resolve(name, env, params):
    if name in env:
        return env[name]
    if params["missing_env"] == "empty":
        return ""
    if params["missing_env"] == "keep_literal":
        return None
    raise EvalError("missing env")


def interp_str(s, env, params):
    if params["env_syntax"] == "dollar_brace":
        pat = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
    elif params["env_syntax"] == "dollar":
        pat = re.compile(r"\$([A-Za-z_][A-Za-z0-9_]*)")
    else:
        pat = re.compile(r"\{\{([A-Za-z_][A-Za-z0-9_]*)\}\}")
    out = []
    i = 0
    for m in pat.finditer(s):
        out.append(s[i:m.start()])
        val = _resolve(m.group(1), env, params)
        if val is None:
            out.append(m.group(0))
        else:
            out.append(val)
        i = m.end()
    out.append(s[i:])
    return "".join(out)


def interpolate(node, env, params):
    if isinstance(node, str):
        return interp_str(node, env, params)
    if isinstance(node, list):
        return [interpolate(x, env, params) for x in node]
    if isinstance(node, dict):
        return {k: interpolate(v, env, params) for k, v in node.items()}
    return node
'''

_MERGE = r'''"""Merge base and overlay values per dialect rules."""


def merge_val(base, overlay, params):
    if overlay is None:
        if params["null_merge"] == "skip":
            return base
        if params["null_merge"] == "delete_key":
            return None
        return None
    if isinstance(base, list) and isinstance(overlay, list):
        if params["array_merge"] == "replace":
            return overlay
        if params["array_merge"] == "append":
            return base + overlay
        out = list(base)
        for i, v in enumerate(overlay):
            if i < len(out):
                out[i] = merge_val(out[i], v, params)
            else:
                out.append(v)
        return out
    if isinstance(base, dict) and isinstance(overlay, dict):
        if params["deep_merge"] == "shallow":
            out = dict(base)
            for k, v in overlay.items():
                if v is None and params["null_merge"] == "delete_key":
                    out.pop(k, None)
                elif v is None and params["null_merge"] == "skip":
                    continue
                else:
                    out[k] = v
            return out
        out = dict(base)
        for k, v in overlay.items():
            if v is None and params["null_merge"] == "delete_key":
                out.pop(k, None)
            elif v is None and params["null_merge"] == "skip":
                continue
            elif k in out and isinstance(out[k], (dict, list)) and isinstance(v, (dict, list)):
                out[k] = merge_val(out[k], v, params)
            else:
                out[k] = v
        return out
    return overlay
'''

_COERCE = r'''"""Type coercion after parse and merge."""

_LOOSE_BOOL = {
    "true": True, "false": False,
    "yes": True, "no": False,
    "on": True, "off": False,
    "1": True, "0": False,
}


def coerce(node, params):
    if isinstance(node, str):
        if params["number_coerce"] == "loose":
            t = node.strip()
            if t.isdigit() or (t.startswith("-") and t[1:].isdigit()):
                return int(t)
        if params["bool_strings"] == "loose" and node.lower() in _LOOSE_BOOL:
            return _LOOSE_BOOL[node.lower()]
        return node
    if isinstance(node, list):
        return [coerce(x, params) for x in node]
    if isinstance(node, dict):
        return {k: coerce(v, params) for k, v in node.items()}
    return node
'''

_NORMALIZE = r'''"""Output normalization and serialization."""

import json


def normalize(node, params):
    if isinstance(node, str) and params["empty_string"] == "as_null" and node == "":
        return None
    if isinstance(node, list):
        return [normalize(x, params) for x in node]
    if isinstance(node, dict):
        out = {}
        for k, v in node.items():
            key = k.lower() if params["key_case"] == "lowercase" else k
            nv = normalize(v, params)
            if nv is None and params["null_merge"] == "delete_key":
                continue
            out[key] = nv
        return out
    return node


def serialize(node):
    return json.dumps(node, sort_keys=True, separators=(",", ":"))
'''

_INIT = r'''"""Configuration processor with per-instance shifted semantics. See SPEC.md."""

import json
import os

from .errors import ParseError, EvalError
from .parser import parse_doc
from .envinterp import interpolate
from .merge import merge_val
from .coerce import coerce
from .normalize import normalize, serialize

_MERGE = "++MERGE++"
_HERE = os.path.dirname(__file__)
with open(os.path.join(_HERE, "params.json")) as _f:
    PARAMS = json.load(_f)
with open(os.path.join(_HERE, "env.json")) as _f:
    ENV = json.load(_f)


def _split(doc):
    if _MERGE in doc:
        a, b = doc.split(_MERGE, 1)
        return a.strip(), b.strip()
    return doc.strip(), "{}"


def process(doc):
    try:
        base_t, over_t = _split(doc)
        base = parse_doc(base_t, PARAMS)
        overlay = parse_doc(over_t, PARAMS)
        base = interpolate(base, ENV, PARAMS)
        overlay = interpolate(overlay, ENV, PARAMS)
        merged = merge_val(base, overlay, PARAMS)
        merged = coerce(merged, PARAMS)
        merged = normalize(merged, PARAMS)
        if merged is None:
            return "null"
        return serialize(merged)
    except (ParseError, EvalError, TypeError, ValueError):
        return PARAMS["error_token"]
'''

_MODULES = {
    "cfg/errors.py": _ERRORS,
    "cfg/parser.py": _PARSER,
    "cfg/envinterp.py": _ENV,
    "cfg/merge.py": _MERGE,
    "cfg/coerce.py": _COERCE,
    "cfg/normalize.py": _NORMALIZE,
    "cfg/__init__.py": _INIT,
}

SOURCE_FILES = list(_MODULES.keys())

BUG_CATALOG = {
    "bool_strict_only": (
        "cfg/parser.py", "bool",
        '        if self.p["bool_strings"] == "loose" and word in _LOOSE_BOOL:',
        "        if False and word in _LOOSE_BOOL:",
        "loose boolean keywords are never accepted"),
    "null_merge_overwrite": (
        "cfg/merge.py", "null_merge",
        '        if params["null_merge"] == "skip":',
        "        if False:",
        "null overlay always overwrites instead of skipping"),
    "null_delete_ignored": (
        "cfg/merge.py", "null_merge",
        '        if params["null_merge"] == "delete_key":',
        "        if False:",
        "null never deletes keys on merge"),
    "number_no_coerce": (
        "cfg/coerce.py", "number",
        '        if params["number_coerce"] == "loose":',
        "        if False:",
        "digit strings are never coerced to numbers"),
    "key_case_sensitive_out": (
        "cfg/normalize.py", "key_case",
        '            key = k.lower() if params["key_case"] == "lowercase" else k',
        "            key = k",
        "output keys ignore lowercase folding rule"),
    "dup_last_always": (
        "cfg/parser.py", "dup_keys",
        '                if self.p["duplicate_keys"] == "first_wins":',
        "                if False:",
        "duplicate keys always keep the last value"),
    "array_replace_only": (
        "cfg/merge.py", "array_merge",
        '        if params["array_merge"] == "append":',
        "        if False:",
        "array merge always replaces instead of appending"),
    "array_no_index_merge": (
        "cfg/merge.py", "array_merge",
        "        out = list(base)",
        "        out = overlay",
        "array merge-by-index falls back to replace"),
    "env_dollar_brace_only": (
        "cfg/envinterp.py", "env",
        '    elif params["env_syntax"] == "dollar":',
        "    elif False:",
        "only ${VAR} interpolation works regardless of dialect"),
    "empty_string_kept": (
        "cfg/normalize.py", "empty_str",
        '    if isinstance(node, str) and params["empty_string"] == "as_null" and node == "":',
        "    if False and node == \"\":",
        "empty strings are never converted to null"),
    "comments_ignored": (
        "cfg/parser.py", "comments",
        '            if self.p["comments"] == "hash" and c == "#":',
        "            if False and c == \"#\":",
        "hash comments are never stripped"),
    "trailing_comma_reject_obj": (
        "cfg/parser.py", "trailing",
        '            if self._peek() == "}":\n                if self.p["trailing_comma"] == "allow":',
        '            if self._peek() == "}":\n                if False:',
        "trailing commas before } are always rejected"),
    "trailing_comma_reject_arr": (
        "cfg/parser.py", "trailing",
        '            if self._peek() == "]":\n                if self.p["trailing_comma"] == "allow":',
        '            if self._peek() == "]":\n                if False:',
        "trailing commas before ] are always rejected"),
    "deep_merge_shallow_only": (
        "cfg/merge.py", "deep_merge",
        '        if params["deep_merge"] == "shallow":',
        "        if True:",
        "object merge is always shallow"),
    "missing_env_error_always": (
        "cfg/envinterp.py", "missing_env",
        '    if params["missing_env"] == "empty":',
        "    if False:",
        "missing env vars always error instead of expanding empty"),
}


def bug_feature(bug: str) -> str:
    return BUG_CATALOG[bug][1]


def generate_project(params: SemanticParams, env: dict[str, str], bugs=()) -> dict:
    files = dict(_MODULES)
    for bug in bugs:
        module, _feat, find, replace, _desc = BUG_CATALOG[bug]
        src = files[module]
        if find not in src or src.count(find) != 1:
            raise RuntimeError(f"bug {bug}: find-string not unique in {module}")
        files[module] = src.replace(find, replace, 1)
    files["cfg/params.json"] = json.dumps(params.to_dict(), indent=2)
    files["cfg/env.json"] = json.dumps(env, indent=2)
    files["cfg/SPEC.md"] = render_spec(params, env)
    return files
