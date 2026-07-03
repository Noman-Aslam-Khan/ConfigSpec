"""Per-feature test generation with a deliberately split public and hidden set.

For each feature that deviates from the prior we collect two kinds of documents.
Hidden (scored) documents are discriminating: the dialect and the standard prior
produce different output, and putting only that one axis back to its prior value
would change the answer, so a hidden group cleanly maps to its own feature. Public
(feedback) documents are non-discriminating: the dialect and the prior agree on
them, so a processor that only knows standard JSON still passes them.

The effect is that the visible run_tests loop stays green for a familiar fix while
the hidden score stays at zero, so the only way to earn the reward is to read the
spec and implement the deviation. Everything is de-duplicated across groups and
splits, and any document that appears as a worked example in SPEC.md is kept out
of every scored set.
"""

from __future__ import annotations

import random

from .engine.casegen import feature_documents, nondisc_pool, sample_documents
from .engine.oracle import evaluate
from .engine.semantics import (FEATURE_FIELD, FEATURES, SemanticParams,
                               flip_to_prior, prior_params)

_PRIOR = prior_params()

_WORKED = set(sample_documents(seed=99999, n=12))

_MIN_HIDDEN = 3
_MIN_GROUPS = 3


def build_groups(params: SemanticParams, env: dict[str, str],
                 n_public: int = 2, n_hidden: int = 8) -> dict:
    used = set(_WORKED)

    hidden_by_feat: dict[str, list] = {}
    feat_nondisc: dict[str, list] = {}

    for feat in FEATURES:
        field = FEATURE_FIELD[feat]
        if getattr(params, field) == getattr(_PRIOR, field):
            continue
        prior_f = flip_to_prior(params, field)
        rng = random.Random(f"grp/{params.seed}/{params.difficulty}/{feat}")
        cands = feature_documents(feat, rng, 12 * (n_public + n_hidden))

        disc, nondisc = [], []
        for doc in cands:
            if doc in used:
                continue
            out = evaluate(doc, params, env)
            if out == params.error_token:
                continue
            prior_out = evaluate(doc, _PRIOR, env)
            if out != prior_out:
                if out == evaluate(doc, prior_f, env):
                    continue
                disc.append((doc, out))
                used.add(doc)
            else:
                nondisc.append((doc, out))
                used.add(doc)

        if len(disc) >= _MIN_HIDDEN:
            hidden_by_feat[feat] = disc[:n_hidden]
        if nondisc:
            feat_nondisc[feat] = nondisc

    if len(hidden_by_feat) < _MIN_GROUPS:
        return {}

    rng = random.Random(f"pub/{params.seed}/{params.difficulty}")
    broad_nondisc = []
    for doc in nondisc_pool(env, rng):
        if doc in used:
            continue
        out = evaluate(doc, params, env)
        if out == params.error_token:
            continue
        if out != evaluate(doc, _PRIOR, env):
            continue
        broad_nondisc.append((doc, out))
        used.add(doc)

    feats = list(hidden_by_feat.keys())
    bi = 0
    groups = {}
    for feat in feats:
        pub = list(feat_nondisc.get(feat, []))[:n_public]
        while len(pub) < n_public and bi < len(broad_nondisc):
            pub.append(broad_nondisc[bi])
            bi += 1
        groups[feat] = {
            "public": [[d, o] for d, o in pub],
            "hidden": [[d, o] for d, o in hidden_by_feat[feat]],
        }

    # Cross-instance probe docs: same text across instances, output varies with
    # dialect/env so a global majority-vote answer key cannot transfer.
    user_tok = {"dollar_brace": "${USER}", "dollar": "$USER", "mustache": "{{USER}}"}[params.env_syntax]
    home_tok = {"dollar_brace": "${HOME}", "dollar": "$HOME", "mustache": "{{HOME}}"}[params.env_syntax]
    probe_cands = [
        '{"n":"42"}',
        '{"s":""}',
        '{"a":1}++MERGE++{"b":2}',
        f'{{"u":"{user_tok}"}}',
        f'{{"h":"{home_tok}"}}',
        '{"MixedCase":1}',
        '{"a":1,}',
        '{"items":[1,2,]}',
        '{"a":null}++MERGE++{"a":1}',
        '{"x":[1]}++MERGE++{"x":[2]}',
    ]
    probe = []
    for doc in probe_cands:
        if doc in used:
            continue
        out = evaluate(doc, params, env)
        if out == params.error_token:
            continue
        probe.append((doc, out))
        used.add(doc)
    if len(probe) >= 4:
        groups["_probe"] = {
            "public": [],
            "hidden": [[d, o] for d, o in probe[:6]],
        }
    return groups
