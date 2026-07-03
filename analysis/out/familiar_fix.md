# Out-of-distribution receipt (configspec)

A processor pinned to the familiar JSON defaults, run against each instance's spec over 51 held-out cases:

| solution | mean HIDDEN reward | 95% CI | solves HIDDEN (==1.0) | mean PUBLIC reward |
|---|---|---|---|---|
| familiar (standard JSON) | 0.0167 | 0.0039-0.0343 | 0/51 | 1.0000 |
| gold (this dialect) | 1.0000 | (n/a) | 51/51 | 1.0000 |

Each hidden document sits where the dialect and standard JSON disagree, so a processor that only knows standard JSON scores 0 there. The public documents are picked where the two agree, so the familiar processor clears every one (51/51 instances at public reward 1.0). run_tests reads all green while the hidden score stays at 0. That gap is the whole point: the spec is the only place the deviation is stated.
