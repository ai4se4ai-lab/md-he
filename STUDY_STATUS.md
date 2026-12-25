# STUDY_STATUS — MD-AHE on SWE-CI (ledger)

Last updated: 2026-12-22.  Code hash (src, rules, languages, harnesses, constraints): `4d67971270e6a57a4a377c352070a8250140f7bb4609c86c8b173beb81f4a123` (the two primary E2-seq v4 runs predate the D19 parser change; the lenient reruns use this experiment code; changes after them are analysis scripts only).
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
| Full test suite | DONE: 111 passed | `.venv/bin/python -m pytest -q` |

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
| RQ1 controlled edits, full design (E2-seq v4: TYPED arm, chains A–C, 3 editors, 5 seeds, T = 0.3) | DONE: third editor `20261222T104914_seqedit_devstral_24b` (lenient, D23); `20261220T222308_seqedit_qwen3-coder_30b` (strict, primary), `20261221T014343_seqedit_qwen3.8_27b` (primary); lenient sensitivity reruns `20261221T053347_seqedit_qwen3-coder_30b`, `20261221T062841_seqedit_qwen3.8_27b` (D18, D19); runtime and fault-injection probes on all finals | `python -m mdahe.analysis.seqedit_v4 <runs>`; `python -m mdahe.analysis.seqedit_fault_probe <run>`; report 5.9, paper Table seqv4 |
| S7 run 1, marshmallow (proposer v1) | DONE, records a proposer defect: FIXED 909 at every epoch; NOEVO, 0000, TYPED, 1111 identical (0 passes at epochs 6–8 and 11); no evolving arm accepted an edit, because RollbackOnBrokenBuild held the single primary slot ahead of the triggered migrations (report 5.10, D20) | artifacts/runs/sequence_qwen3-coder_30b_b17fd3ff; artifacts/logs/seq_s7_marshmallow_20261221T090716.log |
| S7 run 2, marshmallow (proposer v2, D21) | DONE: TYPED and 1111 accepted both migrations (0 stale reads) but passed 0 tests from epoch 6, because the correct report flooded the 1,500-token localisation context; 0000 never migrated (replay ties), had 16 stale reads and recovered 909 at epochs 9, 10 and 12; FIXED 909 throughout. H-seq3 not supported on this episode | artifacts/runs/sequence_qwen3-coder_30b_52eaa18e; report 5.10; paper Fig. s7 |
| S7 step 2: all 11 parity tasks, 5 arms, seeds 0 and 1 (proposer v2) | DONE (110 episodes): 1111/TYPED both migrations 22/22, stale-free; 0000 migrated 1/22; EvoScore 1111−0000 +0.012 [−0.034, +0.070]; FIXED−1111 +0.215 [+0.094, +0.346]; H-seq3 not supported | artifacts/runs/sequence_qwen3-coder_30b_3cfc9ee7 (73 episodes copied from _8448dee5, see PROVENANCE.txt); artifacts/analysis/s7_summary.md; paper Figs. s7, s7tasks |
| Pilot (10 arms incl. FREE, S0 and S5, 2 seeds, horizon 8, 11 tasks) | COMPLETE 2026-12-25: 440/440 episodes (two machine interruptions, resumed with `--resume`; retry dirs excluded). Analysis: `python -m mdahe.analysis.pilot_report` → artifacts/analysis/pilot_summary.{json,md}; paper Tables pilot_arms, pilot_contrasts, Fig. swe_pilot | `python -m mdahe.analysis.pilot_report` |
| Confirmatory / S1–S6 / transfer | NOT RUN: confirmatory settings are fixed after the pilot | `python -m mdahe run --profile confirmatory` |
| FREE arm | IMPLEMENTED (D22): `evolution/free_editor.py`, free-text DSL edits with parser-feedback repairs, no verifier; fixture trajectory runs end to end; in the pilot arm list | `pytest tests/unit/test_free_editor.py` |
| E2-seq follow-ups (D23) | (a) DONE: devstral:24b v4 run (525 steps, lenient): DSL-C 55 correct and valid vs PY 5 (+48 [+33, +62] points), final valid DSL-C 8/15, TYPED 6, RULES 4, PY and DSL-U 0; checked arms added no diagnostic of their own; runtime, fault and live-regression probes done. (b) DONE (525 steps): qwen3.8:27b with explicit RAV request: RAV correct and valid DSL-C 14/15, TYPED 10, PY 7, DSL-U 5, RULES 2 (all 0/15 with the original request); DSL-C 101 correct and valid, 15/15 final valid. Analysis: artifacts/analysis/seqedit_v4_rav_explicit.md. Probes DONE (fixture): finals detecting the live regression PY 15, DSL-U 15, DSL-C 14, TYPED 10, RULES 7 of 15 (oracle 9/9 epochs); deadlocking under injected faults PY 7, DSL-U 2, checked 0; detecting without deadlock PY 8, DSL-U 13, DSL-C 14, TYPED 10, RULES 7; plain-probe defects TYPED 4, RULES 2 (artifacts/analysis/seqedit_{runtime,faults,regression}_20261222T213600_seqedit_qwen3.8_27b.json). Paper: Table seqrav and results paragraph; report 5.9 item 10. (c) DONE: live-regression probe on all four v4 runs: 27 unchecked finals detect, 26 of them deadlock under injected faults; no checked final has a regression check | artifacts/runs/20261222T104914_seqedit_devstral_24b; artifacts/runs/20261222T213600_seqedit_qwen3.8_27b; artifacts/analysis/seqedit_{v4,runtime_*,faults_*,regression_*}; report 5.9 items 8–9 | experiments/queue_20261221.sh; artifacts/logs/queue_20261221.log; `python -m mdahe.analysis.seqedit_fault_probe <run> --regression` |
| NATIVE arm | BLOCKED: amd64 images need emulation (host change) or an arm64 agent build and an API model | — |
| Literature search | DONE (2026-12-20): 7 query pairs, 1,843 records, 1,734 unique, 139 after keyword screen, 32 shortlisted, 29 abstracts (IEEE, OpenAlex; Scopus key returns metadata only); single screener | literature/results/{search_log.json,records.jsonl,abstracts.jsonl}; literature/shortlist.json |

## Pilot finding to resolve before the confirmatory run (2026-12-24)
S5 changes the report schema and the test tool in one contract. The SWE-CI controller accepts a candidate only if it passes the arm's verifier outright (absolute acceptance; `controller.py` `check()` requires `rep.ok`), unlike E2-seq's delta acceptance (D15). Each migration alone fixes one of the two diagnostics, so arms whose mask checks both views (1111, TYPED and the other masks except 0100) reject ReportSchemaMigration with 'tool TestRunner: adapter pytest_json_v1 is not offered' and never reach ReplaceObsoleteTestTool: they stall on an invalid incumbent with stale reads. Mask 0100 does not check the tool, accepts the report migration (incumbent_invalid gives it utility -1) and then rejects the tool replacement on a replay tie. Example: artifacts/runs/pilot_qwen3-coder_30b_1c8a2f2e/S5/emilstenstrom__justhtml__8dfb31__3d5c90/{1111,0100,0000}_s1/events.jsonl. Options (user decision): delta acceptance in the controller, as in E2-seq; or a coupled migration composite. Either changes the code hash, so it means a new run directory.


### Pilot results and corrections (2026-12-25, full 440 episodes)
- S0: all six masks and TYPED are identical (same five accepted edits: ExposeTestSpecification on poethepoet x2 and pycparser-2 s1, LocalizationContextRepair on pynetbox x2). 1111-0000 = 0. FIXED-1111 +0.239 [+0.110, +0.401]. FREE-0000 -0.041.
- S5: 1111, TYPED and 0010 reject the migrations statically (88 each); 0000, 1000, 0001 reject them on replay ties; 0100 accepts ReportSchemaMigration in 22/22; nobody replaces the test tool.
- CORRECTION of the 2026-12-24 note: 0100's losses (justhtml s1 303->200, pycparser-2 s1) are NOT attributable to the migration. The same justhtml drop happens in S0 under 1111 with no edit; once harnesses differ, requests differ and trajectories diverge by sampling.
- CORRECTION: rollback is proposed (1111: 19 of 132 boundaries) but never accepted (15 replay ties, 4 lower). The fix is the replay/tie-break, not the proposer.
- NOEVO's first programmer request differs from all other arms' (request hash at epoch 1), so NOEVO is not cache-paired; most of 1111-NOEVO comes from pairs without accepted edits. Cause not identified yet.
- Sample size: 1111-0000 has no variance; margin 0.10 needs 29 pairs (1111-NOEVO) or 60 (FIXED-1111).
- Paper: all `\awaiting` markers filled (design sample size, RQ2, RQ3, RQ4, discussion). Remaining markers are `\authorcheck` items that need author input.

## Paper
Draft compiles (`make -C paper draft`, 44 pages), with visible markers for pending evidence (5 Awaiting, 8 Author check).
Exhibits, tables and figures are regenerated by `make -C paper exhibits` (`scripts/gen_exhibits.py`, `scripts/gen_figures.py`; figure numbers in paper/generated/figures.json).
Figures from data: E2-seq v4 per-step lines, per-trajectory violins, per-intent heatmaps and probe bars; 1024-mask detection violins; S7 marshmallow lines. Pilot and confirmatory figures (EvoScore violins, progress lines) are generated automatically once those runs exist.  The claims ledger is paper/audit/claims.csv.
The journal requirements check is pending (paper/audit/journal.md).

## Deviations
See docs/deviations.md (D1–D23).

## Next decision
Executing the agreed sequence (2026-12-21), one GPU job at a time:
1. DONE: proposer v2 and S7 rerun on marshmallow.
2. DONE: S7 on all 11 parity tasks, seeds 0 and 1.
3. Pilot (`--profile pilot`, 396 episodes, about 1–2 days).
4. Confirmatory (`--profile confirmatory`, 550 episodes at horizon 20, about 4–5 days), settings fixed after the pilot.
5. DONE in code: FREE arm (D22); E2-seq follow-ups (D23) queued before the pilot, because they are short.
Queue: experiments/queue_20261221.sh: S7 step 2 DONE, devstral E2-seq DONE, explicit-RAV E2-seq DONE, pilot DONE (2026-12-25). Confirmatory NOT queued: needs the acceptance decision below and a compute budget from the user.
