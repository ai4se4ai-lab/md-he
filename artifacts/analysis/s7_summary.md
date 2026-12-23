# S7 staged shifts on SWE-CI (proposer v2): 110 episodes, 11 tasks

| Arm | Episodes | Both migrations | No migration | Stale-free | Mean stale reads | Mean EvoScore | Collapsed to 0 after shift | Final < initial | Final > initial |
|---|---|---|---|---|---|---|---|---|---|
| NOEVO | 22 | 0 | 22 | 0 | 16.0 | -0.2531 | 7 | 6 | 4 |
| FIXED | 22 | 0 | 22 | 22 | 0.0 | -0.0732 | 5 | 7 | 6 |
| 0000 | 22 | 0 | 21 | 1 | 15.27 | -0.3000 | 9 | 9 | 7 |
| TYPED | 22 | 22 | 0 | 22 | 0.0 | -0.2883 | 8 | 10 | 6 |
| 1111 | 22 | 22 | 0 | 22 | 0.0 | -0.2883 | 8 | 10 | 6 |

| Paired EvoScore | Pairs | Mean difference [95% CI] | Wins / losses / ties |
|---|---|---|---|
| 1111-0000 | 22 | +0.0117 [-0.0336, +0.0698] | 4 / 3 / 15 |
| TYPED-0000 | 22 | +0.0117 [-0.0336, +0.0698] | 4 / 3 / 15 |
| 1111-NOEVO | 22 | -0.0352 [-0.1250, +0.0262] | 7 / 4 / 11 |
| FIXED-1111 | 22 | +0.2151 [+0.0937, +0.3462] | 14 / 3 / 5 |
