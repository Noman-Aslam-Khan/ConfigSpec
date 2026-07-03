"""Semantic parameter space for the shifted-config dialect.

Every task instance is a small configuration processor whose *surface syntax*
is fixed and familiar (JSON-like objects, arrays, strings, booleans, numbers,
env interpolation) but whose *processing semantics* are sampled from a seed.
The point is to break the model's JSON / dotenv / merge-tool priors.

`SemanticParams` drives both oracle.py (ground truth) and spec.py (SPEC.md).
"""

from __future__ import annotations

import random
from dataclasses import asdict, dataclass

DIFFICULTIES = ("easy", "medium", "hard")

BOOL_STRINGS = ("strict", "loose")
NULL_MERGE = ("overwrite", "skip", "delete_key")
NUMBER_COERCE = ("strict", "loose")
KEY_CASE = ("sensitive", "lowercase")
DUPLICATE_KEYS = ("error", "last_wins", "first_wins")
ARRAY_MERGE = ("replace", "append", "merge_index")
ENV_SYNTAX = ("dollar_brace", "dollar", "mustache")
EMPTY_STRING = ("keep", "as_null")
COMMENTS = ("none", "hash", "slash")
TRAILING_COMMA = ("reject", "allow")
DEEP_MERGE = ("deep", "shallow")
MISSING_ENV = ("error", "empty", "keep_literal")

_DEV_PROB = {"easy": 0.45, "medium": 0.62, "hard": 0.78}


@dataclass(frozen=True)
class SemanticParams:
    seed: int
    difficulty: str

    bool_strings: str
    null_merge: str
    number_coerce: str
    key_case: str
    duplicate_keys: str
    array_merge: str
    env_syntax: str
    empty_string: str
    comments: str
    trailing_comma: str
    deep_merge: str
    missing_env: str

    error_token: str = "error"

    def to_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def from_dict(d: dict) -> "SemanticParams":
        return SemanticParams(**dict(d))


_SAMPLED = {
    "bool_strings": BOOL_STRINGS,
    "null_merge": NULL_MERGE,
    "number_coerce": NUMBER_COERCE,
    "key_case": KEY_CASE,
    "duplicate_keys": DUPLICATE_KEYS,
    "array_merge": ARRAY_MERGE,
    "env_syntax": ENV_SYNTAX,
    "empty_string": EMPTY_STRING,
    "comments": COMMENTS,
    "trailing_comma": TRAILING_COMMA,
    "deep_merge": DEEP_MERGE,
    "missing_env": MISSING_ENV,
}


def prior_params() -> SemanticParams:
    """Familiar JSON-ish defaults a model assumes if it ignores the spec."""
    return SemanticParams(
        seed=-1, difficulty="prior",
        bool_strings="strict", null_merge="overwrite",
        number_coerce="strict", key_case="sensitive",
        duplicate_keys="error", array_merge="replace",
        env_syntax="dollar_brace", empty_string="keep",
        comments="none", trailing_comma="reject",
        deep_merge="deep", missing_env="error",
    )


_PRIOR = prior_params()


def sample_params(seed: int, difficulty: str = "medium") -> SemanticParams:
    rng = random.Random(seed)
    prob = _DEV_PROB.get(difficulty, 0.62)
    fields = {}
    for name, opts in _SAMPLED.items():
        prior_val = getattr(_PRIOR, name)
        if rng.random() < prob:
            alts = [o for o in opts if o != prior_val]
            fields[name] = rng.choice(alts) if alts else prior_val
        else:
            fields[name] = prior_val
    return SemanticParams(seed=seed, difficulty=difficulty, **fields)


def deviation_score(params: SemanticParams) -> int:
    return sum(
        1 for name in _SAMPLED
        if getattr(params, name) != getattr(_PRIOR, name)
    )


def flip_to_prior(params: SemanticParams, field: str) -> SemanticParams:
    d = params.to_dict()
    d[field] = getattr(_PRIOR, field)
    return SemanticParams.from_dict(d)


FEATURE_FIELD = {
    "bool": "bool_strings",
    "null_merge": "null_merge",
    "number": "number_coerce",
    "key_case": "key_case",
    "dup_keys": "duplicate_keys",
    "array_merge": "array_merge",
    "env": "env_syntax",
    "empty_str": "empty_string",
    "comments": "comments",
    "trailing": "trailing_comma",
    "deep_merge": "deep_merge",
    "missing_env": "missing_env",
}

FEATURES = list(FEATURE_FIELD.keys())
