# MD-AHE study protocol (internal; not a public preregistration)

Status: DRAFT, not frozen.  `mdahe freeze` writes a hashed copy of this file and
`experiments/study.yaml` to `artifacts/frozen/`; after the freeze, changes go to
`docs/deviations.md`.

## Object of study
One evolving programmer harness H = (W, C, R, P, X, K, U, D, B, G) for SWE-CI
maintenance; fixed foundation model, fixed architect (D3), frozen proposer
(`rule-based-v1`; `rule-based-v2` from 2026-12-21, D21), immutable host policy.  No creator evolution, no training.

## Arms
| Arm | Representation | Evolves | Checker | Notes |
|---|---|---|---|---|
| NOEVO | — | no | — | H0 throughout |
| FIXED | 1111 | no | — | tuned static policy (D7) with runtime adaptation |
| 0000 | all views conventional Python | yes | conventional shape checks + empirical replay | same intents, same opportunities |
| TYPED | 1111 | yes | full verifier | intents realised as direct typed graph operations (no rule library) |
| 1111 | all views DSL/metamodel | yes | full verifier | intents realised by DPO rule application |
| 16 masks | per-view mix | yes | checks applicable to modelled views | RQ4 |
| FREE | free-text harness edits by an LLM editor (`evolution/free_editor.py`, the E2-seq DSL-U prompt with parser-feedback repairs) | yes | conventional | implemented 2026-12-21 (D22); in the pilot |
| NATIVE | upstream CLI agent | — | — | BLOCKED (D5) |

## Conditions
S0 stable; S1 report schema v2; S3 test tool v2; S5 = S1+S3; S2, S4, S6 defined
in `runtime/contracts.py` when implemented.  Shift epoch = ⌊horizon/2⌋+1.
Primary: S0 and S5.
S7 (staged, added 2026-12-20 before any S7 run): report v2 from epoch ⌊H/3⌋+1, then report v2 + test tool v2
from epoch ⌊2H/3⌋+1.  Purpose: test whether the benefit of checked modelling grows when a *sequence* of
coordinated harness changes is needed (explanatory condition, secondary to S0/S5).  Recommended horizon 12,
boundaries every 2 epochs.

## Research questions and analyses
- RQ1 (expressiveness/checking): controlled edit intents × representation;
  outcomes: implemented correctly (independent witness tests), invalid deployed,
  false rejection, unsupported; seeded-fault detection matrix (`mdahe matrix`).
- RQ2 (benefit of evolution and of MDE): paired contrasts per task×seed:
  0000−FIXED, 1111−0000, TYPED−0000, in S0 and S5, and their S5−S0 difference.
  Outcome: EvoScore(γ=1) from upstream `metrics_func` (differentially tested).
  Secondary: per-test regressions, time-to-quality, stale reads, incompatible writes.
  Uncertainty: task-cluster bootstrap (10,000 resamples) of the mean paired difference.
- RQ3 (cost): tokens, LLM calls, test runs, wall time, proposals checked/replayed,
  quality at equal tokens, cost to reach running quality 0.5.
- RQ4 (views): 16-mask factorial; marginal effects and B×I, C×O interactions;
  structural 1024-mask matrix (no model calls).

## Sample size
Smoke: 2 tasks × 1 seed (debugging only, not analysed for RQs).  Pilot and
confirmatory sizes are computed by `mdahe plan --from-pilot` from pilot
variance; not yet computed.

## Rules
Never overwrite runs; never use hidden or reference data in harness inputs;
fixture measurements never enter benchmark tables; record failures, censoring
and exclusions; never push or publish.
