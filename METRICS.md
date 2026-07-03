# ConfigSpec metrics

These are the canonical numbers for the environment. Regenerate them with
`bash verify.sh`, or `bash reproduce.sh` if a virtualenv is already set up.

## Held-out receipts (51 instances)

| Metric | Value |
|---|---:|
| Eval instances | 51 (17 per difficulty) |
| Gold and independent engine | 100% |
| Familiar-defaults fix, hidden split | 0.017; 0 / 51 solved |
| Familiar-defaults fix, public split | 1.000; 51 / 51 pass every public test |
| Do-nothing baseline | 0.53 |
| False accepts | 0 / 561 (Wilson upper 0.68%) |
| False rejects | 0 / 153 |
| Ladder | 0.53, 0.63, 0.74, 0.83, 1.00 |
| Failure attribution | 175 / 175 (100%) |
| Contamination overlaps | 0 |
| Distinct dialects | 51 / 51 |
| Leave-one-out answer table | 76.6% (generic literals partly transfer; see contamination.md) |

The accept threshold for the soundness cheats is 0.95.
