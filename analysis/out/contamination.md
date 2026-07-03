# Contamination and originality checks (configspec)

Across 51 held-out instances:

| check | value | target |
|---|---|---|
| public/hidden document overlaps | 0 | 0 |
| hidden documents leaked into SPEC.md | 0 | 0 |
| documents seen in more than one instance | 29 | (info) |
| ambiguous repeats (>1 correct output) | 12 (41.4%) | higher is better |
| leave-one-out answer table reward | 76.6% | below solving |
| distinct sampled dialects | 51/51 (100.0%) | near 100% |

A memorized document to output table does not carry over: the right answer hinges on each instance's sampled dialect and env map.
