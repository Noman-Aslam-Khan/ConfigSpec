"""Generate config test documents targeted at semantic features."""

from __future__ import annotations

import random

from .semantics import FEATURES

_MERGE = "++MERGE++"

# Broad pool templates for non-discriminating public tests
_POOL_SINGLE = [
    '{"x":1}',
    '{"name":"alpha"}',
    '{"items":[1,2]}',
    '{"ok":true}',
    '{"n":null}',
    '{"a":1,"b":2}',
    '{"nested":{"k":3}}',
]

_POOL_MERGE = [
    '{"a":1}' + _MERGE + '{"b":2}',
    '{"x":[1]}' + _MERGE + '{"y":2}',
    '{"k":"v"}' + _MERGE + '{}',
]


def _feat_docs(feat: str, rng: random.Random) -> list[str]:
    """Documents designed to exercise one feature axis."""
    if feat == "bool":
        return [
            '{"flag":true}',
            '{"flag":false}',
            '{"a":true,"b":false}',
            '{"x":"yes"}',
            '{"y":"no"}',
            '{"z":"on"}',
            '{"w":"off"}',
            '{"b1":"1"}',
            '{"b0":"0"}',
        ]
    if feat == "null_merge":
        return [
            '{"a":1}' + _MERGE + '{"a":null}',
            '{"b":2}' + _MERGE + '{"c":null}',
            '{"k":"v"}' + _MERGE + '{"k":null,"m":3}',
        ]
    if feat == "number":
        return [
            '{"n":"42"}',
            '{"a":"0","b":"99"}',
            '{"count":"1234"}',
        ]
    if feat == "key_case":
        return [
            '{"Foo":1}',
            '{"BAR":2,"baz":3}',
            '{"MixedCase":true}',
        ]
    if feat == "dup_keys":
        return [
            '{"k":1,"k":2}',
            '{"x":true,"x":false}',
        ]
    if feat == "array_merge":
        return [
            '{"a":[1,2]}' + _MERGE + '{"a":[3]}',
            '{"a":[1]}' + _MERGE + '{"a":[2,3]}',
            '{"items":[1]}' + _MERGE + '{"items":[2]}',
        ]
    if feat == "env":
        return [
            '{"path":"${HOME}"}',
            '{"user":"${USER}"}',
            '{"a":"${HOME}/data"}',
        ]
    if feat == "empty_str":
        return [
            '{"s":""}',
            '{"a":"","b":1}',
            '{"x":"","y":"z"}',
            '{"only":""}',
        ]
    if feat == "comments":
        return [
            '# comment\n{"a":1}',
            '{"a":1} # trailing',
            '// note\n{"b":2}',
            '{"c":3} // end',
        ]
    if feat == "trailing":
        return [
            '{"a":1,}',
            '{"items":[1,2,]}',
            '{"x":true,}',
            '{"nested":{"k":1,},}',
        ]
    if feat == "deep_merge":
        return [
            '{"o":{"a":1}}' + _MERGE + '{"o":{"b":2}}',
            '{"x":{"y":1,"z":2}}' + _MERGE + '{"x":{"z":9}}',
        ]
    if feat == "missing_env":
        return [
            '{"z":"${MISSING_VAR_XYZ}"}',
            '{"a":"${NOT_SET_ABC}"}',
        ]
    return []


def feature_documents(feat: str, rng: random.Random, n: int) -> list[str]:
    base = _feat_docs(feat, rng)
    rng.shuffle(base)
    out = list(base)
    while len(out) < n:
        pool = _POOL_MERGE if feat in ("null_merge", "array_merge", "deep_merge") else _POOL_SINGLE
        out.append(rng.choice(pool))
    return out[:n]


def nondisc_pool(env: dict[str, str], rng: random.Random, n: int = 400) -> list[str]:
    """Ordinary documents filtered later by testgen."""
    out = list(_POOL_SINGLE) + list(_POOL_MERGE)
    keys = list(env.keys())[:6]
    for k in keys:
        out.append(f'{{"ref":"${{{k}}}"}}')
    while len(out) < n:
        if rng.random() < 0.3:
            a, b = rng.randint(1, 9), rng.randint(1, 9)
            out.append(f'{{"a":{a}}}' + _MERGE + f'{{"b":{b}}}')
        else:
            out.append(rng.choice(_POOL_SINGLE))
    rng.shuffle(out)
    return out[:n]


def sample_documents(seed: int, n: int = 12) -> list[str]:
    rng = random.Random(seed)
    docs = []
    for feat in FEATURES:
        docs.extend(feature_documents(feat, rng, 2))
    rng.shuffle(docs)
    return docs[:n]
