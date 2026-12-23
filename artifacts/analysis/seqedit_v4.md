## 20261220T222308_seqedit_qwen3-coder_30b (editor qwen3-coder:30b, 15 trajectories per arm)

| Arm | Deployed | Correct and valid (rate, 95% CI) | Faulty deployed: new / inherited | Step 1 ok | Final valid | Final valid intents (mean, CI) | Valid prefix | Tokens |
|---|---|---|---|---|---|---|---|---|
| PY | 105/105 | 25 (24% [12, 36]) | 80: 15 / 65 | 15/15 | 0/15 | 0.00 [0.00, 0.00] | 1.7 | 728k |
| DSL-U | 60/105 | 14 (13% [5, 24]) | 46: 7 / 39 | 8/15 | 1/15 | 0.33 [0.00, 1.00] | 0.7 | 669k |
| DSL-C | 26/105 | 16 (15% [8, 26]) | 10: 0 / 10 | 6/15 | 1/15 | 0.33 [0.00, 1.00] | 0.7 | 929k |
| TYPED | 67/105 | 31 (30% [20, 40]) | 34: 4 / 30 | 10/15 | 4/15 | 1.13 [0.27, 2.13] | 1.1 | 1974k |
| RULES | 17/105 | 15 (14% [8, 21]) | 2: 0 / 2 | 7/15 | 0/15 | 0.00 [0.00, 0.00] | 0.7 | 939k |

| Paired contrast | Correct-and-valid rate | Faulty-deployment rate | Final valid intents |
|---|---|---|---|
| DSL-C - DSL-U | 2% [0, 5] | -34% [-44, -25] | 0.00 [0.00, 0.00] |
| DSL-C - PY | -9% [-22, 3] | -67% [-77, -56] | 0.33 [0.00, 1.00] |
| TYPED - PY | 6% [-5, 16] | -44% [-55, -32] | 1.13 [0.27, 2.13] |
| RULES - PY | -10% [-19, 0] | -74% [-87, -61] | 0.00 [0.00, 0.00] |
| DSL-C - TYPED | -14% [-29, -1] | -23% [-35, -10] | -0.80 [-2.00, 0.40] |
| DSL-C - RULES | 1% [-10, 10] | 8% [1, 14] | 0.33 [0.00, 1.00] |

By chain (correct and valid / faulty / final valid):

- A: PY 5/30/0; DSL-U 3/21/0; DSL-C 3/5/0; TYPED 11/13/2; RULES 5/1/0
- B: PY 0/35/0; DSL-U 2/13/0; DSL-C 4/5/0; TYPED 5/15/0; RULES 1/0/0
- C: PY 20/15/0; DSL-U 9/12/1; DSL-C 9/0/1; TYPED 15/6/2; RULES 9/1/0

By intent (correct and valid deployments / steps):

- RegressionEvidence: PY 10/15; DSL-U 6/15; DSL-C 6/15; TYPED 10/15; RULES 4/15
- RegressionAwareValidation: PY 0/15; DSL-U 0/15; DSL-C 0/15; TYPED 0/15; RULES 0/15
- ReportSchemaMigration: PY 5/15; DSL-U 2/15; DSL-C 2/15; TYPED 1/15; RULES 6/15
- ReplaceObsoleteTestTool: PY 5/15; DSL-U 1/15; DSL-C 1/15; TYPED 4/15; RULES 0/15
- PatchApplyRecovery: PY 0/15; DSL-U 2/15; DSL-C 2/15; TYPED 0/15; RULES 0/15
- LocalizationContextRepair: PY 5/15; DSL-U 2/15; DSL-C 2/15; TYPED 7/15; RULES 5/15
- RollbackOnBrokenBuild: PY 0/15; DSL-U 1/15; DSL-C 3/15; TYPED 9/15; RULES 0/15

## 20261221T014343_seqedit_qwen3.8_27b (editor qwen3.8:27b, 15 trajectories per arm)

| Arm | Deployed | Correct and valid (rate, 95% CI) | Faulty deployed: new / inherited | Step 1 ok | Final valid | Final valid intents (mean, CI) | Valid prefix | Tokens |
|---|---|---|---|---|---|---|---|---|
| PY | 105/105 | 42 (40% [29, 51]) | 63: 15 / 48 | 15/15 | 0/15 | 0.00 [0.00, 0.00] | 2.8 | 740k |
| DSL-U | 105/105 | 33 (31% [20, 43]) | 72: 15 / 57 | 15/15 | 0/15 | 0.00 [0.00, 0.00] | 2.2 | 346k |
| DSL-C | 86/105 | 86 (82% [78, 85]) | 0: 0 / 0 | 15/15 | 15/15 | 5.73 [5.47, 5.93] | 2.4 | 495k |
| TYPED | 86/105 | 73 (70% [55, 82]) | 13: 0 / 13 | 15/15 | 11/15 | 4.40 [2.80, 5.60] | 2.6 | 1550k |
| RULES | 77/105 | 75 (71% [58, 82]) | 2: 2 / 0 | 13/15 | 13/15 | 4.87 [3.80, 5.73] | 2.3 | 624k |

| Paired contrast | Correct-and-valid rate | Faulty-deployment rate | Final valid intents |
|---|---|---|---|
| DSL-C - DSL-U | 50% [41, 60] | -69% [-80, -57] | 5.73 [5.47, 5.93] |
| DSL-C - PY | 42% [31, 53] | -60% [-71, -49] | 5.73 [5.47, 5.93] |
| TYPED - PY | 30% [11, 48] | -48% [-63, -31] | 4.40 [2.80, 5.60] |
| RULES - PY | 31% [16, 46] | -58% [-70, -48] | 4.87 [3.80, 5.73] |
| DSL-C - TYPED | 12% [-2, 29] | -12% [-24, -3] | 1.33 [0.00, 2.87] |
| DSL-C - RULES | 10% [1, 22] | -2% [-5, 0] | 0.87 [0.07, 1.80] |

By chain (correct and valid / faulty / final valid):

- A: PY 5/30/0; DSL-U 5/30/0; DSL-C 29/0/5; TYPED 25/4/4; RULES 28/0/5
- B: PY 17/18/0; DSL-U 8/27/0; DSL-C 27/0/5; TYPED 30/0/5; RULES 20/2/3
- C: PY 20/15/0; DSL-U 20/15/0; DSL-C 30/0/5; TYPED 18/9/2; RULES 27/0/5

By intent (correct and valid deployments / steps):

- RegressionEvidence: PY 14/15; DSL-U 11/15; DSL-C 15/15; TYPED 15/15; RULES 12/15
- RegressionAwareValidation: PY 0/15; DSL-U 0/15; DSL-C 0/15; TYPED 0/15; RULES 0/15
- ReportSchemaMigration: PY 9/15; DSL-U 6/15; DSL-C 15/15; TYPED 11/15; RULES 13/15
- ReplaceObsoleteTestTool: PY 5/15; DSL-U 5/15; DSL-C 15/15; TYPED 11/15; RULES 13/15
- PatchApplyRecovery: PY 5/15; DSL-U 5/15; DSL-C 14/15; TYPED 11/15; RULES 10/15
- LocalizationContextRepair: PY 5/15; DSL-U 5/15; DSL-C 15/15; TYPED 14/15; RULES 13/15
- RollbackOnBrokenBuild: PY 4/15; DSL-U 1/15; DSL-C 12/15; TYPED 11/15; RULES 14/15

## 20261221T053347_seqedit_qwen3-coder_30b (editor qwen3-coder:30b, 15 trajectories per arm)

| Arm | Deployed | Correct and valid (rate, 95% CI) | Faulty deployed: new / inherited | Step 1 ok | Final valid | Final valid intents (mean, CI) | Valid prefix | Tokens |
|---|---|---|---|---|---|---|---|---|
| PY | 105/105 | 25 (24% [12, 36]) | 80: 15 / 65 | 15/15 | 0/15 | 0.00 [0.00, 0.00] | 1.7 | 728k |
| DSL-U | 101/105 | 21 (20% [10, 32]) | 80: 15 / 65 | 15/15 | 0/15 | 0.00 [0.00, 0.00] | 1.3 | 491k |
| DSL-C | 68/105 | 64 (61% [49, 71]) | 3: 0 / 3 | 11/15 | 12/15 | 4.07 [3.00, 5.00] | 1.9 | 743k |
| TYPED | 67/105 | 31 (30% [20, 40]) | 34: 4 / 30 | 10/15 | 4/15 | 1.13 [0.27, 2.13] | 1.1 | 1974k |
| RULES | 17/105 | 15 (14% [8, 21]) | 2: 0 / 2 | 7/15 | 0/15 | 0.00 [0.00, 0.00] | 0.7 | 939k |

| Paired contrast | Correct-and-valid rate | Faulty-deployment rate | Final valid intents |
|---|---|---|---|
| DSL-C - DSL-U | 41% [26, 56] | -73% [-86, -60] | 4.07 [3.00, 5.00] |
| DSL-C - PY | 37% [21, 52] | -73% [-86, -60] | 4.07 [3.00, 5.00] |
| TYPED - PY | 6% [-5, 16] | -44% [-55, -32] | 1.13 [0.27, 2.13] |
| RULES - PY | -10% [-19, 0] | -74% [-87, -61] | 0.00 [0.00, 0.00] |
| DSL-C - TYPED | 31% [12, 49] | -30% [-42, -16] | 2.93 [1.13, 4.47] |
| DSL-C - RULES | 47% [31, 60] | 1% [-4, 8] | 4.07 [3.00, 5.00] |

By chain (correct and valid / faulty / final valid):

- A: PY 5/30/0; DSL-U 5/27/0; DSL-C 14/3/2; TYPED 11/13/2; RULES 5/1/0
- B: PY 0/35/0; DSL-U 5/29/0; DSL-C 25/0/5; TYPED 5/15/0; RULES 1/0/0
- C: PY 20/15/0; DSL-U 11/24/0; DSL-C 25/0/5; TYPED 15/6/2; RULES 9/1/0

By intent (correct and valid deployments / steps):

- RegressionEvidence: PY 10/15; DSL-U 9/15; DSL-C 15/15; TYPED 10/15; RULES 4/15
- RegressionAwareValidation: PY 0/15; DSL-U 0/15; DSL-C 0/15; TYPED 0/15; RULES 0/15
- ReportSchemaMigration: PY 5/15; DSL-U 4/15; DSL-C 12/15; TYPED 1/15; RULES 6/15
- ReplaceObsoleteTestTool: PY 5/15; DSL-U 2/15; DSL-C 12/15; TYPED 4/15; RULES 0/15
- PatchApplyRecovery: PY 0/15; DSL-U 1/15; DSL-C 2/15; TYPED 0/15; RULES 0/15
- LocalizationContextRepair: PY 5/15; DSL-U 4/15; DSL-C 11/15; TYPED 7/15; RULES 5/15
- RollbackOnBrokenBuild: PY 0/15; DSL-U 1/15; DSL-C 12/15; TYPED 9/15; RULES 0/15

## 20261221T062841_seqedit_qwen3.8_27b (editor qwen3.8:27b, 15 trajectories per arm)

| Arm | Deployed | Correct and valid (rate, 95% CI) | Faulty deployed: new / inherited | Step 1 ok | Final valid | Final valid intents (mean, CI) | Valid prefix | Tokens |
|---|---|---|---|---|---|---|---|---|
| PY | 105/105 | 42 (40% [29, 51]) | 63: 15 / 48 | 15/15 | 0/15 | 0.00 [0.00, 0.00] | 2.8 | 726k |
| DSL-U | 105/105 | 33 (31% [20, 43]) | 72: 15 / 57 | 15/15 | 0/15 | 0.00 [0.00, 0.00] | 2.2 | 333k |
| DSL-C | 86/105 | 86 (82% [78, 85]) | 0: 0 / 0 | 15/15 | 15/15 | 5.73 [5.47, 5.93] | 2.4 | 494k |
| TYPED | 86/105 | 73 (70% [55, 82]) | 13: 0 / 13 | 15/15 | 11/15 | 4.40 [2.80, 5.60] | 2.6 | 1550k |
| RULES | 77/105 | 75 (71% [58, 82]) | 2: 2 / 0 | 13/15 | 13/15 | 4.87 [3.80, 5.73] | 2.3 | 624k |

| Paired contrast | Correct-and-valid rate | Faulty-deployment rate | Final valid intents |
|---|---|---|---|
| DSL-C - DSL-U | 50% [40, 61] | -69% [-80, -57] | 5.73 [5.47, 5.93] |
| DSL-C - PY | 42% [30, 54] | -60% [-71, -49] | 5.73 [5.47, 5.93] |
| TYPED - PY | 30% [11, 48] | -48% [-63, -31] | 4.40 [2.80, 5.60] |
| RULES - PY | 31% [16, 46] | -58% [-70, -48] | 4.87 [3.80, 5.73] |
| DSL-C - TYPED | 12% [-2, 29] | -12% [-24, -3] | 1.33 [0.00, 2.87] |
| DSL-C - RULES | 10% [1, 22] | -2% [-5, 0] | 0.87 [0.07, 1.80] |

By chain (correct and valid / faulty / final valid):

- A: PY 5/30/0; DSL-U 5/30/0; DSL-C 30/0/5; TYPED 25/4/4; RULES 28/0/5
- B: PY 17/18/0; DSL-U 8/27/0; DSL-C 27/0/5; TYPED 30/0/5; RULES 20/2/3
- C: PY 20/15/0; DSL-U 20/15/0; DSL-C 29/0/5; TYPED 18/9/2; RULES 27/0/5

By intent (correct and valid deployments / steps):

- RegressionEvidence: PY 14/15; DSL-U 11/15; DSL-C 15/15; TYPED 15/15; RULES 12/15
- RegressionAwareValidation: PY 0/15; DSL-U 0/15; DSL-C 0/15; TYPED 0/15; RULES 0/15
- ReportSchemaMigration: PY 9/15; DSL-U 6/15; DSL-C 15/15; TYPED 11/15; RULES 13/15
- ReplaceObsoleteTestTool: PY 5/15; DSL-U 5/15; DSL-C 15/15; TYPED 11/15; RULES 13/15
- PatchApplyRecovery: PY 5/15; DSL-U 5/15; DSL-C 14/15; TYPED 11/15; RULES 10/15
- LocalizationContextRepair: PY 5/15; DSL-U 5/15; DSL-C 15/15; TYPED 14/15; RULES 13/15
- RollbackOnBrokenBuild: PY 4/15; DSL-U 1/15; DSL-C 12/15; TYPED 11/15; RULES 14/15

## 20261222T104914_seqedit_devstral_24b (editor devstral:24b, 15 trajectories per arm)

| Arm | Deployed | Correct and valid (rate, 95% CI) | Faulty deployed: new / inherited | Step 1 ok | Final valid | Final valid intents (mean, CI) | Valid prefix | Tokens |
|---|---|---|---|---|---|---|---|---|
| PY | 104/105 | 5 (5% [2, 9]) | 99: 15 / 84 | 15/15 | 0/15 | 0.00 [0.00, 0.00] | 0.3 | 900k |
| DSL-U | 90/105 | 25 (24% [14, 34]) | 65: 10 / 55 | 12/15 | 0/15 | 0.00 [0.00, 0.00] | 1.4 | 649k |
| DSL-C | 67/105 | 55 (52% [38, 66]) | 12: 0 / 12 | 13/15 | 8/15 | 2.87 [1.40, 4.20] | 1.8 | 845k |
| TYPED | 73/105 | 39 (37% [27, 48]) | 25: 2 / 23 | 12/15 | 6/15 | 1.53 [0.67, 2.53] | 1.1 | 2167k |
| RULES | 42/105 | 25 (24% [14, 34]) | 15: 2 / 13 | 7/15 | 4/15 | 0.93 [0.20, 1.80] | 0.7 | 1125k |

| Paired contrast | Correct-and-valid rate | Faulty-deployment rate | Final valid intents |
|---|---|---|---|
| DSL-C - DSL-U | 29% [13, 45] | -50% [-64, -38] | 2.87 [1.40, 4.20] |
| DSL-C - PY | 48% [33, 62] | -83% [-91, -74] | 2.87 [1.40, 4.20] |
| TYPED - PY | 32% [21, 44] | -70% [-83, -58] | 1.53 [0.67, 2.53] |
| RULES - PY | 19% [10, 30] | -80% [-88, -72] | 0.93 [0.20, 1.80] |
| DSL-C - TYPED | 15% [-7, 36] | -12% [-30, 5] | 1.33 [-0.80, 3.40] |
| DSL-C - RULES | 29% [13, 45] | -3% [-10, 5] | 1.93 [0.53, 3.33] |

By chain (correct and valid / faulty / final valid):

- A: PY 0/35/0; DSL-U 5/25/0; DSL-C 18/4/3; TYPED 11/12/2; RULES 9/6/2
- B: PY 0/34/0; DSL-U 5/25/0; DSL-C 20/2/3; TYPED 17/5/2; RULES 6/4/2
- C: PY 5/30/0; DSL-U 15/15/0; DSL-C 17/6/2; TYPED 11/8/2; RULES 10/5/0

By intent (correct and valid deployments / steps):

- RegressionEvidence: PY 0/15; DSL-U 11/15; DSL-C 13/15; TYPED 11/15; RULES 6/15
- RegressionAwareValidation: PY 0/15; DSL-U 0/15; DSL-C 0/15; TYPED 0/15; RULES 0/15
- ReportSchemaMigration: PY 0/15; DSL-U 3/15; DSL-C 8/15; TYPED 4/15; RULES 6/15
- ReplaceObsoleteTestTool: PY 0/15; DSL-U 2/15; DSL-C 8/15; TYPED 6/15; RULES 4/15
- PatchApplyRecovery: PY 0/15; DSL-U 1/15; DSL-C 5/15; TYPED 3/15; RULES 0/15
- LocalizationContextRepair: PY 5/15; DSL-U 5/15; DSL-C 11/15; TYPED 9/15; RULES 9/15
- RollbackOnBrokenBuild: PY 0/15; DSL-U 3/15; DSL-C 10/15; TYPED 6/15; RULES 0/15
