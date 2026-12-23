## 20261222T213600_seqedit_qwen3.8_27b (editor qwen3.8:27b, 15 trajectories per arm)

| Arm | Deployed | Correct and valid (rate, 95% CI) | Faulty deployed: new / inherited | Step 1 ok | Final valid | Final valid intents (mean, CI) | Valid prefix | Tokens |
|---|---|---|---|---|---|---|---|---|
| PY | 105/105 | 65 (62% [47, 76]) | 40: 12 / 28 | 15/15 | 5/15 | 2.27 [0.87, 4.07] | 3.9 | 723k |
| DSL-U | 105/105 | 57 (54% [39, 70]) | 48: 14 / 34 | 15/15 | 5/15 | 2.33 [0.93, 4.20] | 2.8 | 334k |
| DSL-C | 101/105 | 101 (96% [91, 100]) | 0: 0 / 0 | 15/15 | 15/15 | 6.60 [6.27, 6.87] | 5.4 | 454k |
| TYPED | 97/105 | 83 (79% [62, 93]) | 14: 0 / 14 | 15/15 | 11/15 | 4.73 [3.13, 6.07] | 4.5 | 1347k |
| RULES | 81/105 | 73 (70% [57, 80]) | 3: 3 / 0 | 13/15 | 13/15 | 4.67 [3.60, 5.53] | 2.3 | 640k |

| Paired contrast | Correct-and-valid rate | Faulty-deployment rate | Final valid intents |
|---|---|---|---|
| DSL-C - DSL-U | 42% [29, 55] | -46% [-61, -30] | 4.27 [2.60, 5.73] |
| DSL-C - PY | 34% [20, 50] | -38% [-53, -24] | 4.33 [2.67, 5.80] |
| TYPED - PY | 17% [-9, 40] | -25% [-45, -4] | 2.47 [0.27, 4.40] |
| RULES - PY | 8% [-7, 24] | -35% [-50, -22] | 2.40 [0.80, 3.93] |
| DSL-C - TYPED | 17% [1, 35] | -13% [-26, -3] | 1.87 [0.40, 3.67] |
| DSL-C - RULES | 27% [16, 38] | -3% [-6, 0] | 1.93 [1.07, 2.87] |

By chain (correct and valid / faulty / final valid):

- A: PY 13/22/1; DSL-U 20/15/3; DSL-C 35/0/5; TYPED 30/4/4; RULES 26/0/5
- B: PY 19/16/1; DSL-U 8/27/0; DSL-C 31/0/5; TYPED 34/0/5; RULES 20/3/3
- C: PY 33/2/3; DSL-U 29/6/2; DSL-C 35/0/5; TYPED 19/10/2; RULES 27/0/5

By intent (correct and valid deployments / steps):

- RegressionEvidence: PY 14/15; DSL-U 11/15; DSL-C 15/15; TYPED 15/15; RULES 12/15
- RegressionAwareValidation: PY 7/15; DSL-U 5/15; DSL-C 14/15; TYPED 10/15; RULES 2/15
- ReportSchemaMigration: PY 11/15; DSL-U 6/15; DSL-C 15/15; TYPED 11/15; RULES 13/15
- ReplaceObsoleteTestTool: PY 7/15; DSL-U 9/15; DSL-C 15/15; TYPED 11/15; RULES 12/15
- PatchApplyRecovery: PY 9/15; DSL-U 11/15; DSL-C 15/15; TYPED 11/15; RULES 8/15
- LocalizationContextRepair: PY 7/15; DSL-U 9/15; DSL-C 15/15; TYPED 14/15; RULES 13/15
- RollbackOnBrokenBuild: PY 10/15; DSL-U 6/15; DSL-C 12/15; TYPED 11/15; RULES 13/15
