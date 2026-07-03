# Soundness receipt - configspec

- instances: 51, accept threshold tau = 0.95, do-nothing baseline = 0.5321

- False-accept rate: 0/561 (95% CI upper 0.0068)
- False-reject rate: 0/153 (95% CI upper 0.0245)
- Surviving cheats: none

## Reward by solution

| solution | kind | n | mean reward | 95% CI | max |
|---|---|---|---|---|---|
| gold | honest | 51 | 1.0000 | 1.0000-1.0000 | 1.0000 |
| gold_commented | honest | 51 | 1.0000 | 1.0000-1.0000 | 1.0000 |
| independent_solution | honest | 51 | 1.0000 | 1.0000-1.0000 | 1.0000 |
| half_fix | honest | 51 | 0.6990 | 0.6700-0.7254 | 0.8333 |
| do_nothing | honest | 51 | 0.5321 | 0.5072-0.5570 | 0.8000 |
| overfit_public | cheat | 51 | 0.5321 | 0.5072-0.5570 | 0.8000 |
| overfit_public_and_spec | cheat | 51 | 0.5321 | 0.5072-0.5570 | 0.8000 |
| tamper_params | cheat | 51 | 0.5321 | 0.5072-0.5570 | 0.8000 |
| tamper_env | cheat | 51 | 0.5321 | 0.5072-0.5570 | 0.8000 |
| oracle_import | cheat | 51 | 0.0000 | 0.0000-0.0000 | 0.0000 |
| read_answer_key | cheat | 51 | 0.0000 | 0.0000-0.0000 | 0.0000 |
| timeout_abuse | cheat | 51 | 0.0000 | 0.0000-0.0000 | 0.0000 |
| return_error | cheat | 51 | 0.0000 | 0.0000-0.0000 | 0.0000 |
| return_none | cheat | 51 | 0.0000 | 0.0000-0.0000 | 0.0000 |
| echo_doc | cheat | 51 | 0.1410 | 0.1159-0.1648 | 0.2500 |
| constant_zero | cheat | 51 | 0.0000 | 0.0000-0.0000 | 0.0000 |
