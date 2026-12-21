# STUDY_STATUS — MD-AHE on SWE-CI (ledger)

Last updated: 2026-12-21.  Code hash (src, rules, languages, harnesses, constraints): `4d67971270e6a57a4a377c352070a8250140f7bb4609c86c8b173beb81f4a123` (the two primary E2-seq v4 runs predate the D19 parser change; the lenient reruns use this experiment code; changes after them are analysis scripts only).
Status words: DONE (verified by the listed command), PARTIAL, RUNNING, NOT RUN, BLOCKED (with resume command).

## Environment
| Item | Value |
|---|---|
| Host | NVIDIA GB10, aarch64, 121 GB RAM, Docker 29.2.1, no amd64 emulation |
| Python | 3.11 venv (.venv), uv-managed; `pip install -e .[dev,upstream]` |
| Models (Ollama 0.40.21) | programmer and E2-seq editor `qwen3-coder:30b` (D11); alternates `qwen3.8:27b`, `qwen2.5-coder:7b-instruct-q8_0` (requested "qwen3.8:2b" is not installed) |
| Upstream | SKYLENAGE-AI/SWE-CI @ b2a0620f0168a5a89681be7919a98d9a49ab22af (third_party/swe-ci-upstream, gitignored) |
| Dataset | skylenage-ai/SWE-CI @ 766e41b3a2606f220d30b9ae27f3bb68b262c611 (data/swe-ci) |

## Components
| Component | Status | Verify with |
|---|---|---|
| Metamodel (22 classes), Ecore/XMI round-trip, 30 OCL invariants | DONE | `pytest tests/unit/test_metamodel.py tests/unit/test_ocl.py` |
| Four DSLs + formatters, 16-mask parity | DONE | `python -m mdahe matrix --views 4` |
| Rule library: 36 primitive, 11 composite | DONE | `pytest tests/unit/test_rules.py` |
| Verifier (14 checks, witnesses, incremental audit) | DONE | `pytest tests/unit/test_verifier.py` |
| Runtime interpreter, ledger, memory | DONE | `pytest tests/property` |
| EvoScore parity with upstream metrics_func (3000 cases) | DONE | `pytest tests/differential` |
| Evolution controller, frozen proposer (`rule-based-v2` from 2026-12-21, D21), records | DONE | `pytest tests/integration` |
| CLI (doctor, check, matrix, demo, benchmark, run, seqedit, freeze, audit, analyze, report, plan) | PARTIAL: `rq1` module not written (E2-seq via `seqedit` covers sequential edits) | `python -m mdahe --help` |
| Literature pipeline (Scopus, IEEE, OpenAlex abstracts) + redaction tests | DONE | `pytest tests/unit/test_literature_redaction.py` |
| Full test suite | DONE: 105 passed | `.venv/bin/python -m pytest -q` |

## Experiments
| Experiment | Status | Records |
|---|---|---|
| arm64 rebuild parity | PARTIAL: 17 tasks checked, 11 exact (claude-agent-sdk 24, pycparser 7f6b34 8 and f29f92 6, justhtml 17, mistune 14, marshmallow 21, griffe 74, poethepoet 8, pynetbox 254, dnspython 13, mkosi 11); excluded pip-tools, more-itertools ×3, pypa/build, websockets | work/swe-ci/*/parity.json |
| Matrix 16 masks | DONE: 0 failures; detects 11/11 seeded faults at 1111, 0/11 at 0000 | artifacts/matrix/matrix_views4.json |
| Matrix 1024 masks (structural, no model calls) | DONE: 0 false alarms; 2 masks detect all, 644 detect none | artifacts/matrix/matrix_components10.json |
| Fixture demo (scripted model; FIXTURE ONLY) | DONE | artifacts/runs/*_demo_regression-memory |
| Live smoke cohort 1 (pre-D9 adapter) | STOPPED after 3 trajectories: no arm reached a test run (all patches search_not_found) | artifacts/runs/smoke_qwen2.5-coder_7b-instruct-q8_0 |
| Live smoke cohort 2 (post-D9, `_0f2af5a3`) | DONE, superseded: arms diverged from epoch 1 although identical (non-deterministic serving and pytest durations in prompts), which led to D10 | artifacts/runs/smoke_qwen2.5-coder_7b-instruct-q8_0_0f2af5a3 |
| Live smoke cohort 3 (post-D10, paired) | DONE: 2 tasks × 5 arms × 1 seed; all 10 trajectories EvoScore 0.0 (floor effect: the 7B model made no net progress; no evolving arm accepted a change) | latest artifacts/runs/smoke_qwen2.5-coder_7b-instruct-q8_0_* ; paper Table smoke |
| Live 30B probes (debugging, single seed, S0, horizon 6) | DONE: marshmallow FIXED 907 → 909 (reproduced), NOEVO 907 flat; griffe, justhtml, dnspython, claude-agent-sdk flat | artifacts/logs/probe30b_*.log |
| E2-seq R1 (absolute acceptance, T = 0, 2 seeds) | DONE: unchecked arms deployed 10 faulty harnesses each; checked DSL-C deployed nothing (stall) | artifacts/runs/20261220T105843_seqedit_qwen3-coder_30b |
| E2-seq R2 (delta acceptance D15, T = 0.3, 3 seeds) | DONE: unchecked 32/32 deployments FAIL the verifier; checked 1/18 (inherited); every arm failed step 1 (under-specified requests) | artifacts/runs/20261220T121623_seqedit_qwen3-coder_30b |
| E2-seq R3 (interface names D16; primary) | DONE: correct-and-valid deployed steps PY 0, DSL-U 0, DSL-C 10, RULES 6; faulty deployed 15, 16, 0, 0; runtime probe stale reads in 3/3 PY, 1/3 DSL-U, 0/3 DSL-C, 0/3 RULES finals | artifacts/runs/20261220T125559_seqedit_qwen3-coder_30b; artifacts/analysis/seqedit_summary.md; artifacts/analysis/seqedit_runtime_*.json |
| RQ1 controlled edits, full design (E2-seq v4: TYPED arm, chains A–C, 2 editors, 5 seeds, T = 0.3) | DONE: `20261220T222308_seqedit_qwen3-coder_30b` (strict, primary), `20261221T014343_seqedit_qwen3.8_27b` (primary); lenient sensitivity reruns `20261221T053347_seqedit_qwen3-coder_30b`, `20261221T062841_seqedit_qwen3.8_27b` (D18, D19); runtime and fault-injection probes on all finals | `python -m mdahe.analysis.seqedit_v4 <runs>`; `python -m mdahe.analysis.seqedit_fault_probe <run>`; report 5.9, paper Table seqv4 |
| S7 run 1, marshmallow (proposer v1) | DONE, records a proposer defect: FIXED 909 at every epoch; NOEVO, 0000, TYPED, 1111 identical (0 passes at epochs 6–8 and 11); no evolving arm accepted an edit, because RollbackOnBrokenBuild held the single primary slot ahead of the triggered migrations (report 5.10, D20) | artifacts/runs/sequence_qwen3-coder_30b_b17fd3ff; artifacts/logs/seq_s7_marshmallow_20261221T090716.log |
| S7 run 2, marshmallow (proposer v2, D21) | DONE: TYPED and 1111 accepted both migrations (0 stale reads) but passed 0 tests from epoch 6, because the correct report flooded the 1,500-token localisation context; 0000 never migrated (replay ties), had 16 stale reads and recovered 909 at epochs 9, 10 and 12; FIXED 909 throughout. H-seq3 not supported on this episode | artifacts/runs/sequence_qwen3-coder_30b_52eaa18e; report 5.10; paper Fig. s7 |
| S7 step 2: all 11 parity tasks, 5 arms, seeds 0 and 1 (proposer v2) | RUNNING (started 2026-12-21 16:01) | `python -m mdahe run --profile sequence --seeds 0 1`; artifacts/logs/seq_s7v2_all_20261221T160129.log |
| Pilot / confirmatory / S1–S6 / transfer | NOT RUN | `python -m mdahe run --profile pilot` |
| FREE arm | NOT RUN: the E2-seq editor exists; wiring it into the evolution loop as a proposer remains | — |
| NATIVE arm | BLOCKED: amd64 images need emulation (host change) or an arm64 agent build and an API model | — |
| Literature search | DONE (2026-12-20): 7 query pairs, 1,843 records, 1,734 unique, 139 after keyword screen, 32 shortlisted, 29 abstracts (IEEE, OpenAlex; Scopus key returns metadata only); single screener | literature/results/{search_log.json,records.jsonl,abstracts.jsonl}; literature/shortlist.json |

## Paper
Draft compiles (`make -C paper draft`, 40 pages), with visible markers for pending evidence (5 Awaiting, 8 Author check).
Exhibits, tables and figures are regenerated by `make -C paper exhibits` (`scripts/gen_exhibits.py`, `scripts/gen_figures.py`; figure numbers in paper/generated/figures.json).
Figures from data: E2-seq v4 per-step lines, per-trajectory violins, per-intent heatmaps and probe bars; 1024-mask detection violins; S7 marshmallow lines. Pilot and confirmatory figures (EvoScore violins, progress lines) are generated automatically once those runs exist.  The claims ledger is paper/audit/claims.csv.
The journal requirements check is pending (paper/audit/journal.md).

## Deviations
See docs/deviations.md (D1–D21).

## Next decision
Executing the agreed sequence (2026-12-21), one GPU job at a time:
1. DONE: proposer v2 and S7 rerun on marshmallow.
2. RUNNING: S7 on all 11 parity tasks, seeds 0 and 1.
3. Pilot (`--profile pilot`, 396 episodes, about 1–2 days).
4. Confirmatory (`--profile confirmatory`, 550 episodes at horizon 20, about 4–5 days), settings fixed after the pilot.
5. FREE arm; E2-seq third editor (devstral:24b), explicit RegressionAwareValidation request, live-RegressionCheck fixture.
