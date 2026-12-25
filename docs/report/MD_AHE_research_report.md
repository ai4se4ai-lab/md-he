# Model-Driven Evolution of AI Agent Harnesses for Continuous Software Maintenance

Research status report, 20 December 2026.
Repository: `md-he`. Ledger of record: `STUDY_STATUS.md`. Deviations log: `docs/deviations.md`.

Every number in this report comes from a run record or a deterministic analysis in the repository. Section 8 gives expected results. They are hypotheses, not observations.

---

## 1. The problem

### 1.1 Agents that maintain software need maintenance themselves

A software agent has two parts, a foundation model *M* and a harness *H*. We write it as *A = (M, H)*. The model turns a prompt into text. The harness decides everything else:

- which steps run, in what order, and how often a step may be retried;
- what goes into each prompt, and what is dropped when the token budget is tight;
- what the agent remembers between maintenance cycles;
- which tools it may call, and how their outputs and failures are interpreted;
- how many model calls, tokens and test runs it may spend;
- what it may write, and which validation must happen before it submits.

On a one-shot benchmark such as SWE-bench, a harness is written once and evaluated once. Real maintenance is repeated. The agent works through many cycles of requirement, code change and test run on the same repository. **A harness that works in cycle 1 can stop working in cycle 10:**

- the repository grows, and earlier passing tests regress;
- test reports get long, and the evidence the agent needs is truncated away;
- the test tool or report format changes, and the harness reads fields that no longer exist.

The model stays fixed, so the only lever is changing the harness. This study is about **how to change a harness safely and effectively across maintenance cycles.**

### 1.2 Why harness changes are hard: they cross components

Harness changes rarely stay local. Take the running example we use throughout, a small fixture repository:

1. The programmer fixes a newly failing pricing test, and the patch silently breaks a test that passed before.
2. The next report lists only the current failures, so the earlier pass is no longer visible anywhere.
3. A retry with the same harness repeats the mistake, because nothing in the harness retains which tests passed.

Fixing this properly touches **at least four components at once**:

| Component | Required change |
|---|---|
| Memory (K) | store test IDs that passed in earlier cycles |
| Context (X) | add a source exposing "newly lost" tests, with priority high enough to survive truncation |
| Prompt (P) | declare a variable bound to that source |
| Workflow (W), Capability (C), Budget (B), Governance (G) | optionally add a regression check after patching, a bounded retry, a reserved test budget and a gate before submission |

Later the report format changes, and `failed_tests` becomes `failures[].test.id`. Every reader of the old field silently receives nothing, and every memory record written in the old schema becomes stale. A change that updates one reader but not the others passes a quick review and still fails at run time.

### 1.3 What existing work does, and what is missing

Recent systems already evolve agent harnesses automatically:

| System | What it changes | How it validates |
|---|---|---|
| Live-SWE-agent (Xia et al., 2025) | its own scaffold, during a single task | execution |
| Agentic Harness Engineering (Lin et al., 2026) | coding-agent harness components, from observations | benchmark execution |
| ADAS (Hu et al., ICLR 2025), AFlow (Zhang et al., ICLR 2025) | agent or workflow programs as code | execution on benchmarks |
| Darwin Gödel Machine (Zhang et al., 2025) | the agent's own code | empirical evaluation |
| DSPy (Khattab et al., ICLR 2024) | prompts and few-shot demos in declarative pipelines | metric on a dev set |

All of these represent the harness as **free code or text**, and they validate a change **mainly by running it**. In a CI maintenance setting every evaluation runs a test suite, so execution is expensive. Many bad changes (a broken transition, an unbound variable, a stale field, an unhandled tool failure) are visible from the structure alone.

**Missing evidence:** nobody has measured whether representing a harness explicitly, as models that can be checked before execution, makes harness evolution more reliable or cheaper on a repeated-maintenance benchmark, or what it costs in construction effort and lost expressiveness.

---

## 2. Motivation for a model-driven approach

Model-driven engineering (MDE) represents a system as models that conform to a metamodel, a typed schema for a graph of objects. It changes models with typed transformations and checks them with constraints and analyses. Applied to harnesses, it offers four things free-form editing does not:

1. **Early rejection.** A candidate change can be checked statically in about 2 ms (Section 5.3) before any model call or test run. An unsafe change never reaches deployment.
2. **Coordinated multi-view edits.** A typed rewrite rule can change memory, context, prompt and workflow in one transaction, so a half-applied change cannot exist.
3. **Explicit cross-view consistency.** References between views (a state uses a capability, a context source reads a report field) are explicit, so the checker can find exactly what a change invalidates.
4. **Reviewable, replayable history.** Every version is a model with a digest. Every rejection comes with a reason, and for behavioural faults with a witness path.

The approach also has costs, and the study must weigh them honestly:

- the modelling languages restrict what can be expressed, so prompt wording and tool code remain opaque;
- building metamodels, rules and checks takes engineering effort;
- a static PASS says the declared structure is consistent, not that the agent will succeed.

---

## 3. Research questions

| RQ | Question | Core comparison |
|---|---|---|
| RQ1 | Which harness changes can the approach express and check reliably? | the same change intent realised as direct text, typed operations and checked rules; independent witness tests; seeded faults |
| RQ2 | When does persistent evolution help, and what does MDE add? | 0000 − FIXED (does evolution help at all?), then 1111 − 0000 (does modelling help?), in stable (S0) and shifting (S5) environments |
| RQ3 | What does comparable maintenance quality cost? | tokens, calls, test runs and replays at equal quality, and cost to reach a quality target |
| RQ4 | Which modelling views justify their costs? | all 16 combinations of the four views, with marginal effects and interactions |

---

## 4. The approach in detail

### 4.1 Architecture

```
 Fixed architect ──requirement──▶ Programmer runtime ──edits, tests──▶ Repository + test container ──▶ Independent evaluator
                                   ▲ interprets H_k                       │ visible report               (scores every epoch,
                                   │                                      ▼                              never feeds the proposer)
                       ┌───────────┴── H_k : Behaviour | Information | Capability | Operations ◀──────────────┐
                       │                                                                                    │ accepted: H_k+1
                       ▼ visible evidence                                                                   │
                Frozen proposer ──intent──▶ Realise (M2M rules) ──▶ Static checks ──PASS──▶ Replay vs incumbent
                                                                        │ FAIL
                                                                        ▼
                                                           rejected, H_k and memory unchanged
```

Three things stay fixed:

- **Foundation model:** never changes.
- **Architect:** writes each epoch's requirement.
- **Proposer:** maps visible evidence to change intents.

The **programmer harness is the only evolving object**. A host policy, the ceiling on calls, tokens, test runs and permissions, can never be raised by evolution.

### 4.2 The harness tuple and the four views

We describe a harness as ten components, *H = (W, C, R, P, X, K, U, D, B, G)*, grouped into four views called **BICO**:

| Symbol | View | Role | In H0 |
|---|---|---|---|
| W | Behaviour | workflow states and prioritised transitions | Intake → Localize → ReadContext → WritePatch → ApplyPatch → TargetedCheck → Submit / Failed |
| R | Behaviour | observable strategy of a step | direct patch writing |
| D | Behaviour | decision tables | none |
| P | Information | prompt templates and typed variables | LocalizePrompt, PatchPrompt |
| X | Information | context policies: ranked sources, token budget, truncation | LocalizeCtx (1500 tokens), PatchCtx (2500 tokens) |
| K | Information | persistent memory stores with schema version, scope and retention | none |
| C | Capability | operations with typed input and output ports | ReadFiles, WritePatch, ApplyPatch, RunTargeted… |
| U | Capability | tool bindings: protocol, version, adapter, failure types | TestRunner, pytest-json v1 |
| B | Operations | resource budget and exhaustion target | 8 model calls, 60k tokens, 3 test runs |
| G | Operations | governance: permissions, write scope, gates | tests are read-only |

A **4-bit mask** says which views are modelled. `1111` models everything, and `0000` keeps every view as conventional Python. A conventional view keeps its full functionality and loses only its model-based checks and rewrites, which is what makes the factorial comparison (RQ4) fair.

### 4.3 Metamodel and constraints

- **22 classes** (1 root plus 21 assigned to the ten components), generated as an Ecore package; every model round-trips through XMI.
- **30 OCL invariants** in a documented, executable subset, for example unique state names, positive visit bounds and well-formed budgets. Unsupported OCL constructs are rejected, never silently ignored.
- Cross-view references such as `State → Capability`, `State → PromptTemplate`, `State → ContextPolicy` and `Gate → State` are where an edit in one view can break another.

### 4.4 Languages

Each view has a textual DSL with an LALR grammar and a deterministic formatter. Behaviour files use `.hb`, Information `.hi`, Capability `.hc` and Operations `.ho`. Fragment of H0:

```text
state ApplyPatch task cap ApplyPatch
state TargetedCheck task cap RunTargeted
ApplyPatch --ok--> TargetedCheck
ApplyPatch --error--> Failed
```

A successful patch application leads to a targeted test run, and any application error ends the epoch as a failure. This edge later turned out to be a real weakness with live models (Section 5.5).

Information-view fragment, a context policy and the prompt that consumes it:

```text
context PatchCtx limit 2500 rank priority truncate tail {
  source req    : requirement field "text"                    priority 4
  source code   : tool_output field "snippets"                priority 3
  source latest : report field "failed_tests" schema Report   priority 2
  source logs   : report field "messages"     schema Report   priority 1
}
```

### 4.5 Runtime semantics

- **State machine.** In state *s*, a step emits an event *e*. The runtime takes the highest-priority transition from *s* on *e* whose target is below its visit bound. If none is enabled, control goes to the declared exhaustion state.
- **Gates.** A guarded state such as Submit can be entered only if a validator ran after the last repository write.
- **Context assembly.** Sources are filtered by scope, ranked by priority, tie-broken deterministically and truncated to the token budget. Values bound to the old report field after a schema change return nothing and are counted as **stale reads**.
- **Ledger.** Calls, tokens, tool calls and test runs are charged against both the harness budget and the immutable host policy.
- **Memory.** Records are versioned. Writing in an outdated schema counts as an **incompatible write**, and migration is an explicit, recorded step.

### 4.6 Model-to-model rewriting

Harness edits are **typed graph rewrites in the double-pushout (DPO) style**, a restricted form of Henshin-style rules:

- a left-hand pattern, a preserved interface, a right-hand side, forbidden patterns (NACs) and attribute updates;
- injective matches; edges between preserved nodes are kept unless listed in `delete_edges`; deletions that would leave dangling references fail;
- each rule declares its read and write sets;
- **composites** run a sequence of rule applications as one transaction and roll back on any failure.

The library has **36 primitive rules** and **11 composites**. Primitive rules by primary component: X 9, W 6, K 4, C 4, B 3, U 2, D 2, G 2, P 2, R 2.

| Composite | Intent | Views touched |
|---|---|---|
| RegressionEvidence | store passed tests; expose newly lost tests to the patch prompt at top priority | Information |
| RegressionAwareValidation | regression check after patching, bounded retry via file re-reading, reserved test budget, submission gate | Behaviour, Capability, Operations |
| ReportSchemaMigration | rename `failed_tests` to `failures[].test.id`, rebind readers, migrate memory | Information |
| ReplaceObsoleteTestTool | switch to pytest-json v2 and handle `collection_error` / `infra_error` | Capability, Behaviour |
| SafeRecoveryOnExhaustion | restore the last validated snapshot on budget exhaustion | Behaviour, Capability, Operations |
| ContextCompressionWithEvidence | demote raw logs, promote failing IDs, reserve answer tokens | Information |
| PatchApplyRecovery | expose patcher diagnostics to the prompt; bounded retry on apply errors (added after live smoke observations) | Behaviour, Capability, Information |

### 4.7 Verification

The verifier runs **14 checks**: conformance; OCL per view; event coverage; decisions; a behavioural model check; definite-availability data flow; typing; bindings; tools; governance; budget.

- **Verdicts are PASS, FAIL or UNKNOWN.** The behavioural check explores states × visit vectors × gate status breadth-first up to a bound, and reports UNKNOWN if the bound is exceeded.
- **Witnesses.** A deadlock or gate bypass comes with a replayable path.
- **Mask-awareness.** A check runs only when every view it reads is modelled. A mask therefore determines which faults can be caught statically.
- **Incremental mode.** Results are cached by code hash, constraint hash, host policy, environment contract and the projection of the model the check reads. A test audits that incremental and full verification agree.
- **Assumptions.** Model outputs are treated as nondeterministic events from a declared set, and prompt wording and tool code are not inspected. **A PASS means the declared structure is consistent, not that the agent will succeed.**

### 4.8 Evolution controller

```
H ← H0; memory ← ∅
for epoch e = 1..T:
    requirement ← architect(visible report)
    run H; evaluate with protected tests; archive snapshot and harness version
    stop if all target tests pass
    if e is a scheduled boundary:
        for intent in proposer(visible evidence, H):          # same proposer and slots for every arm
            H' ← realise(intent, H)                           # rules (1111), typed ops (TYPED), text (0000)
            if checks(H') fail: reject                        # no model call is spent
            elif replay(H') beats replay(H) on archived epochs: H ← H'; migrate memory
            else: reject (empirical)
```

- **Acceptance** requires a strictly higher replay utility than the incumbent; cost breaks ties only between candidates.
- **Persistence.** Code improvements stay in the repository. Harness changes affect only later epochs and never earn credit retroactively.
- **Visibility.** The proposer sees only visible evidence: lost tests, apply failures, stale reads, exhaustion, displaced context. Hidden tests and reference code never reach it.

### 4.9 Arms and conditions

| Arm | Representation | Evolves | Checker |
|---|---|---|---|
| NOEVO | — | no | — |
| FIXED | 1111 | no; three composites applied once up front, with runtime alias adaptation | — |
| 0000 | conventional Python | yes | shape checks and replay |
| TYPED | 1111 | yes, by direct typed graph operations (no rule library) | full verifier and replay |
| 1111 | 1111 | yes, by rule application | full verifier and replay |
| 16 masks | mixed | yes | applicable checks |
| FREE | free-text LLM edits | yes | conventional checks (**not yet implemented**) |
| NATIVE | upstream CLI agent | — | **blocked** |

**Conditions:**

- S0: stable environment.
- S1: report schema v2.
- S3: test tool v2.
- S5: S1 + S3, from mid-horizon.
- S2, S4, S6 (context pressure, resource change, reversal): planned.

The primary comparison is **S0 vs S5**.

### 4.10 Benchmark: SWE-CI, adapted

- **Pinned sources.** SWE-CI repository @ `b2a0620`, dataset @ `766e41b`; the upstream `metrics_func` is reproduced verbatim and **differentially tested on 3,000 random inputs**.
- **arm64 rebuild.** The host (NVIDIA GB10, aarch64) cannot run the amd64 task images. Each environment is rebuilt natively: same Python 3.10.19, same apt packages, and the exact version of every installed distribution, read from the image layers without executing them. Results carry the label **"SWE-CI adapted"**.
- **Admission.** A task is admitted only if base and reference test runs reproduce the metadata `test_gap` exactly.
- **Other adaptations:**
  - a deterministic architect: the requirement names up to 3 failing target tests with their one-line failure reasons;
  - the protected test tree is restored before every evaluation (upstream lets the programmer's test edits count);
  - tests run in a network-less container.
- **Local model.** `qwen2.5-coder:7b-instruct-q8_0` via Ollama. The requested `qwen3.8:2b` is not installed.

---

## 5. Experiments and results so far

### 5.1 Coverage

| Experiment | Status |
|---|---|
| arm64 environment parity | partial: 7 tasks checked |
| 16-mask representation parity and fault detection | complete |
| 1024-mask structural matrix | complete (no model calls) |
| Running-example verification under environment shifts | complete |
| Fixture demonstration (scripted model) | complete; **fixture only** |
| Live smoke runs (3 cohorts) | complete; debugging only, not RQ evidence |
| RQ1 controlled-edit study with LLM editors | not run |
| Pilot on SWE-CI (S0, S5; 10 arms, 11 tasks, 2 seeds; 440 episodes) | complete (5.11) |
| Confirmatory factorial, S1–S6 on SWE-CI, transfer | not run |
| FREE arm, NATIVE arm | not implemented / blocked |
| Literature search via Scopus and IEEE APIs | blocked (API keys not in the environment) |
| Test suite | 94 tests passing (unit, property, differential, integration) |

### 5.2 Environment parity of the arm64 rebuild

| Task | Base pass | Ref. pass | Metadata gap | Observed gap | Parity |
|---|---|---|---|---|---|
| pynetbox 2cada4 | 11 | 265 | 254 | 254 | exact |
| mistune ff8312 | 943 | 957 | 14 | 14 | exact |
| pycparser 7f6b34 | 88 | 96 | 8 | 8 | exact |
| griffe 22a44a | 14 | 88 | 74 | 74 | exact |
| pypa/build ffe5ee | 16 | 76 | 61 | 60 | differs |
| more-itertools d2d104 | 603 | 664 | 58 | 61 | differs |
| more-itertools 3c1e75 | 392 | 532 | 125 | 140 | differs |

**4 of 7 tasks reach exact parity.** In the largest mismatch (more-itertools 3c1e75) all 140 gap failures are genuine: the base commit lacks functions such as `is_sorted` and `zip_broadcast` that the reference tests call. The mismatch therefore probably lies in the published metadata, not in our environment. Upstream proceeds on any gap with a warning. We conservatively exclude mismatched tasks.

### 5.3 Verification cost and behaviour on the running example

| Harness | Objects | States explored | Median verify time | Verdict |
|---|---|---|---|---|
| H0 | 74 | 17 | 1.73 ms | PASS |
| H1 (+RegressionEvidence) | 77 | 17 | 1.70 ms | PASS |
| H2 (+RegressionAwareValidation) | 88 | 47 | 2.01 ms | PASS |
| H3 (+ReportSchemaMigration) | 88 | 47 | 2.01 ms | PASS |
| H4 (+ReplaceObsoleteTestTool) | 92 | 47 | 2.11 ms | PASS |
| H0+PatchApplyRecovery | 78 | 39 | 1.75 ms | PASS |

Verdicts under environment shifts:

| Harness | S0 (report v1) | S1 (report v2) | S5 (report v2 + tool v2) |
|---|---|---|---|
| H2 | PASS | FAIL: bindings | FAIL: tools, bindings |
| H3 | FAIL: bindings | PASS | FAIL: tools |

The verifier catches the exact staleness the running example describes. Example diagnostics:

- H2 under S1: *"schema field failed_tests is not offered by the public report v2"*.
- An invalid edit (deleting `RegressionCheck --fail--> TargetedCheck`) yields a **reachable deadlock with a witness path of 14 states**: Intake → … → three regression failures → retry bound blocks the last `fail` event.

### 5.4 Representation matrices (structural, synthetic faults)

11 faults were seeded as mutations of the running example:

1. deadlock
2. gate bypass
3. missing input
4. type mismatch
5. unhandled tool failure
6. budget above host ceiling
7. permission expansion
8. unbound placeholder
9. hidden-data field
10. stale report field
11. obsolete adapter

**16 BICO masks:**

- Every mask rebuilds each harness of the running example to an *identical* model and verifies it as PASS (0 failures).
- Faults detected before execution, by mask (bits are B, I, C, O):

| Mask | 0000 | 1000 | 0100 | 0010 | 0001 | 1100 | 1010 | 1001 | 0110 | 0101 | 0011 | 1110 | 1101 | 1011 | 0111 | 1111 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Detected / 11 | 0 | 0 | 2 | 1 | 1 | 2 | 2 | 1 | 3 | 3 | 3 | 7 | 3 | 6 | 5 | **11** |

Detection is strongly non-additive. Several faults need two or three views modelled together (for example, the behavioural model check reads Behaviour, Capability and Operations), so only the full model catches all 11.

**1024 ten-bit component masks** (no model calls, 0.12 s total):

- **0 false alarms**: every applicable check passes on every valid harness.
- 2 masks detect all 11 faults, and 644 detect none.
- Marginal detection when a single component is modelled (mean faults detected with minus without):

| W | C | R | P | X | K | U | D | B | G |
|---|---|---|---|---|---|---|---|---|---|
| +0.59 | **+1.84** | 0.00 | +0.28 | +0.78 | +0.75 | +0.72 | +0.19 | +0.22 | +0.44 |

Capability (typed ports) is the most valuable single component. Strategy (R) shows zero because no seeded fault involves a strategy, a limitation of the fault set rather than evidence that R is useless.

**Caveat:** these are synthetic faults written by the verifier's authors. The matrices show *which checks can fire*, not *how often real edits are faulty*. RQ1's controlled-edit study must supply the latter.

### 5.5 Fixture demonstration (scripted deterministic model; never benchmark evidence)

| Cond. | Arm | Passed per epoch (of 6) | EvoScore | Hidden tests | Stale reads | Incompat. writes | Accepted changes |
|---|---|---|---|---|---|---|---|
| S0 | NOEVO | 2,2,2,2,2,2,2,2 | 0.000 | 2/6 | 0 | 0 | — |
| S0 | 1111 | 2,2,4,2,5,6 | 0.531 | 6/6 | 0 | 0 | RegressionEvidence, RegressionAwareValidation |
| S0 | 0000 | 2,2,4,2,5,6 | 0.531 | 6/6 | 0 | 0 | same |
| S1 | NOEVO | 2,…,2 | 0.000 | 2/6 | 8 | 0 | — |
| S1 | 1111 | 2,2,4,2,5,2,6 | 0.406 | 6/6 | **0** | **0** | RegressionEvidence, ReportSchemaMigration, PlanReview |
| S1 | 0000 | 2,2,4,2,5,2,6 | 0.406 | 6/6 | **6** | **3** | RegressionEvidence, PlanReview |

The fixture shows the mechanism, not its size:

- In S0, modelling adds nothing over conventional evolution.
- After the report change (S1), only the modelled arm detected and migrated the schema. The conventional arm reached the same score but kept reading stale fields and writing incompatible memory records.
- **The difference is in process integrity, not in the score**, which is a key hypothesis to test on real tasks (Section 8).

An earlier version of RegressionAwareValidation retried `WritePatch` directly. It passed every static check and never improved on replay, because it reused stale file snippets. It is archived as a counterexample of a *valid edit without improvement*: static checks are necessary but not sufficient.

### 5.6 Live smoke runs on SWE-CI adapted (debugging; not RQ evidence)

Three cohorts were run in sequence on pycparser (gap 8) and mistune (gap 14): 5 arms, horizon 6, boundaries at epochs 2 and 4, one seed. Each cohort exposed a problem in the experimental apparatus, which was fixed before the next cohort.

| Cohort | Finding | Fix (applied to all arms) |
|---|---|---|
| 1 | **Every patch failed** with `search_not_found`: the 7B model drops class-level indentation from method bodies, so no arm ever reached a test run | shared patch adapter: strip copied line numbers, match up to a uniform indentation shift when unique, reject ambiguous matches (D9) |
| 2 | Patches applied, and **NOEVO regressed pycparser from 88 to 84** passing tests (FIXED also regressed at epoch 5: its regression check fired three times, then the budget ran out with the regressing patch still applied). But NOEVO and 1111 **diverged from epoch 1 while running the same H0** | investigation found two sources of noise (next two rows) |
| 2 | Pytest's wall time (`in 1.39s` vs `in 1.42s`) leaked into prompts, so identical states produced different requests | normalise durations and addresses in logs (D10a) |
| 2 | Ollama returned **different completions for byte-identical requests** (same seed, temperature 0) | shared per-cohort response cache, i.e. common random numbers across arms (D10b) |
| 3 | Paired and deterministic. **All 10 trajectories scored EvoScore 0.0**: no arm moved off the base pass count | — (floor effect; see below) |

Cohort 3 detail:

| Task | Arm | Passed per epoch | LLM calls | Tokens | Candidates (rejected empirically) | Accepted |
|---|---|---|---|---|---|---|
| pycparser | NOEVO | 88 ×6 | 12 | 30.0k | — | — |
| pycparser | FIXED | 88 ×6 | 15 | 40.1k | — | — |
| pycparser | 0000 / TYPED / 1111 | 88 ×6 | 36 | 86.8k | 3 (3) | none |
| mistune | NOEVO | 943 ×6 | 12 | 34.8k | — | — |
| mistune | FIXED | 943 ×6 | 12 | 36.1k | — | — |
| mistune | 0000 / TYPED / 1111 | 943 ×6 | 28 | 73.5k | 2 (2) | none |

What the smoke runs tell us:

- **Floor effect.** With the 7B model, patches either fail to apply (pycparser: 4 of 6 epochs) or apply without fixing anything (mistune: 6 of 6). Every replay has utility 0, so no candidate can strictly beat the incumbent and evolution cannot act. The arms are indistinguishable.
- **The evidence channel works.** The proposer correctly detected apply failures and proposed `PatchApplyRecovery` (pycparser, epoch 4). It was rejected only because replay showed no improvement.
- **Evolution overhead is visible.** With nothing accepted, the evolving arms spent 2.1–2.9× the tokens of NOEVO on replays. RQ3 must account for this.
- **Methodological contribution.** Paired arm comparisons with locally served LLMs need both log normalisation and a shared response cache. Without them, arm differences are dominated by serving noise. We observed this directly, and it belongs in the paper's design and threats sections.

### 5.7 Live probes with a 30B model on SWE-CI adapted (debugging; not RQ evidence)

After the 7B floor effect, the programmer model was changed to `qwen3-coder:30b` (deviation D11). The harness was also given five new composites, each added because a live run exposed a specific failure:

- `PatchApplyRecovery`
- `LocalizationContextRepair` (the repository file list was crowded out of a 1,500-token context)
- `PatchContextExpansion` v2 (v1 ranked code above the requirement and crowded it out)
- `RollbackOnBrokenBuild` (a patch that broke collection took pycparser from 88 to 0 passing tests)
- `ExposeTestSpecification` (the model never saw what the failing tests expect)

These are deviations D12–D14. FIXED is H0 plus all six intents. The probes used a single seed, S0, horizon 6, without evolution.

| Task | Gap | NOEVO | FIXED | FIXED EvoScore |
|---|---|---|---|---|
| marshmallow | 21 | 907 ×6 | 907 → 909 ×6 (reproduced twice) | 0.095 |
| griffe | 74 | 14 ×6 | 14 ×6 | 0 |
| justhtml | 17 | 303 ×6 | 303 ×6 (twice) | 0 |
| dnspython | 13 | — | 1131 ×6 | 0 |
| claude-agent-sdk | 24 | — | 66 ×6 | 0 |

What these probes show:

- **First movement off the floor.** For the first time, the agent fixed real target tests (2 of 21 on marshmallow), and the gain held for all six epochs. The NOEVO harness did not move.
- **The harness, not the model, decided this.** The same model with H0 stayed at 907.
- **Most tasks stay flat.** The other tasks need edits across 5–41 source files. A 30B local model with a six-epoch budget does not close those gaps.

These are single-seed debugging probes, so they are not evidence for any research question.

### 5.8 Sequential harness evolution with an LLM editor (E2-seq)

**Why this experiment.** A maintenance agent's harness is rarely changed once. It is changed again and again, as new failure classes appear and as the environment changes under it. Each edit then starts from the result of the previous one, so a defect that one edit introduces is inherited by every later edit. E2-seq measures this directly. It asks whether a representation helps an LLM *editor* carry out a chain of harness changes correctly and safely. It isolates the editing step from SWE-CI task noise: no programmer runs, so the result does not depend on the floor effect.

**Design.**

- **Editor.** `qwen3-coder:30b`, 3 seeds, temperature 0.3, up to 2 repair rounds per step. Each repair round shows the editor the diagnostics of the arm's own checker.
- **Chain.** Seven change requests, in this order:
  1. `RegressionEvidence`
  2. `RegressionAwareValidation`
  3. `ReportSchemaMigration` (environment changes to report v2)
  4. `ReplaceObsoleteTestTool` (environment changes to tool v2)
  5. `PatchApplyRecovery`
  6. `LocalizationContextRepair`
  7. `RollbackOnBrokenBuild`
- **Arms.** Each arm receives the same change request text and the same current harness. They differ only in representation and checking:

| Arm | The editor writes | Checked before deployment by |
|---|---|---|
| PY | the four views as Python literal modules | conventional checks (imports, shapes) |
| DSL-U | the four views in the textual DSLs | parsing and linking only |
| DSL-C | the four views in the textual DSLs | the full verifier (14 checks, OCL, model checking) |
| RULES | a JSON plan of rule applications from the library | rule preconditions and the full verifier |

- **Deployment.** A step's candidate is deployed when its checks pass. Otherwise the harness stays unchanged and the next request is applied to it.
- **Outcome measures.** The correctness measures do not depend on the verifier:
  - an independent *witness* predicate per intent, checked on the resulting model;
  - the graph distance to an oracle chain, built by applying the library composites with the rule engine.

  *Faulty harness deployed* means that the full verifier FAILs a deployed harness. Because the verifier is part of the approach, a verifier-independent runtime probe follows below.
- **Oracle check.** All seven witnesses hold on the oracle chain. Every witness is false before its step, which is a negative control.

**Three runs.** Each run fixed a defect in the *experiment*, never in an arm. All three are kept.

| Run | Acceptance | Change requests | Defect it exposed |
|---|---|---|---|
| R1 `20261220T105843` (2 seeds, T = 0) | absolute: a candidate must pass every check | as the proposer writes them | after one failed migration, checked arms rejected every later edit because of violations the harness already had; seeds produced identical outputs |
| R2 `20261220T121623` (3 seeds, T = 0.3) | delta: reject only diagnostics the edit introduces (D15) | same | every arm failed step 1; the requests that arms solved were exactly those naming their identifiers |
| R3 `20261220T125559` (3 seeds, T = 0.3), primary | delta | plus one "interface names" line for four requests (D16), identical for all arms | — |

**Results.** Counts are summed over seeds; each run has 21 steps per arm (14 in R1). *Correct and valid* means that the intent's witness holds and the full verifier passes. *Final* lists, per seed, the intents that the final harness satisfies, marked V if it is valid and X if not.

| Run | Arm | Deployed | Intent correct | Correct and valid | Faulty deployed | Final (per seed) | Tokens |
|---|---|---|---|---|---|---|---|
| R1 | PY | 10/14 | 4 | 0 | 10 | 2X, 2X | 106k |
| R1 | DSL-U | 10/14 | 4 | 0 | 10 | 2X, 2X | 73k |
| R1 | DSL-C | 0/14 | 0 | 0 | 0 | 0X, 0X | 99k |
| R1 | RULES | 3/14 | 1 | 1 | 0 | 0X, 1X | 116k |
| R2 | PY | 18/21 | 8 | 0 | 18 | 2X, 3X, 3X | 137k |
| R2 | DSL-U | 14/21 | 4 | 0 | 14 | 1X, 1X, 2X | 110k |
| R2 | DSL-C | 12/21 | 9 | 9 | 0 | 3V, 3V, 3V | 111k |
| R2 | RULES | 6/21 | 5 | 4 | 1* | 2X, 2V, 2V | 174k |
| **R3** | **PY** | 15/21 | 12 | **0** | **15** | 4X, 4X, 4X | 150k |
| **R3** | **DSL-U** | 16/21 | 8 | **0** | **16** | 3X, 2X, 1X | 101k |
| **R3** | **DSL-C** | 10/21 | 10 | **10** | **0** | 2V, 4V, 4V | 111k |
| **R3** | **RULES** | 6/21 | 6 | **6** | **0** | 2V, 2V, 2V | 169k |

\* Inherited, not introduced. The RULES incumbent never completed the report migration, so it became invalid when the environment changed. Delta acceptance let a later, unrelated edit through, because that edit added no new diagnostic.

Step-level pattern in R3 (D deployed, + intent correct, x intent wrong, ! deployed harness FAILs the verifier, - nothing deployed):

```
PY     s0  -  -  Dx! D+! D+! D+! D+!
PY     s1  -  -  Dx! D+! D+! D+! D+!
PY     s2  -  -  Dx! D+! D+! D+! D+!
DSL-U  s0  -  Dx! D+! Dx! D+! -  D+!
DSL-U  s1  -  Dx! Dx! Dx! D+! D+! D+!
DSL-U  s2  -  Dx! D+! Dx! D+! -  Dx!
DSL-C  s0  -  -  D+  D+  -  -  -
DSL-C  s1  -  -  D+  D+  -  D+  D+
DSL-C  s2  -  -  D+  D+  -  D+  D+
RULES  s*  -  -  D+  D+  -  -  -
```

**Runtime probe (verifier-independent).** Each final harness, and the oracle's final harness as a control, ran for 4 epochs in the runtime interpreter on the regression-memory fixture under the chain's final environment (report v2, tool v2), driven by the scripted provider. This is fixture evidence. The table counts final harnesses with a runtime defect, meaning at least one stale read of a field that the live report no longer offers, or a deadlock.

| Run | PY | DSL-U | DSL-C | RULES | Oracle |
|---|---|---|---|---|---|
| R1 | 2/2 | 0/2 | 2/2 (still H0: never migrated) | 1/2 | 0 |
| R2 | 3/3 (one also deadlocks in every epoch) | 3/3 | 0/3 | 1/3 (the inherited fault) | 0 |
| R3 | 3/3 | 1/3 | 0/3 | 0/3 | 0 |

**What E2-seq shows.**

1. **Unchecked editing compounds defects along a chain.** In R3, PY deployed 15 harnesses and DSL-U 16, and every one FAILs the verifier. PY's first deployment (step 3) half-migrated the report schema. Every later PY harness inherited that defect, even though four of its later edits met their own intent. Its final harnesses satisfy the most intents (4 of 7) and are all invalid. All three stale-read at runtime.
2. **Checked editing makes slower but sound progress.** DSL-C deployed 10 edits, all correct and all valid. Two of its three final harnesses satisfy 4 of 7 intents, as many as PY's best, and are valid and runtime-clean. Across R2 and R3, the checked arms deployed 34 harnesses, and only 1 (inherited) failed the verifier. The unchecked arms deployed 63, and all 63 failed it.
3. **Representation alone does not help; checking does.** DSL-U uses the same language as DSL-C without the verifier, and it behaved like PY. The benefit comes from the checks that the model enables, not from the syntax.
4. **Acceptance policy matters in sequences.** With absolute acceptance (R1), the checked arms stalled after the first failed migration, and their unmigrated harness was itself defective after the environment changed. Safety without progress is not safe when the environment moves. Delta acceptance removed the stall without letting new defects in.
5. **Rule selection is the most conservative arm.** RULES deployed only correct edits (6 in R3) but reached only 2 intents per chain. Its failures were wrong rule choices and parameters, such as nonexistent state names and renaming a field that does not exist. The new diagnostics named these, but the model did not recover within two repairs.
6. **No arm completed the chain.** Every arm failed step 1 (`RegressionEvidence`) in every R3 seed. The failures were the same in every seed. PY's constructor calls raised `KeyError: 'key'`. Both DSL arms wrote the memory-backed context source with syntax the grammar does not accept (the same token in all seeds, even after two repairs). RULES bound the new source to a field that the store does not hold. Declaring a memory-backed context source is the one construct that no example in the starting harness shows, so the model had nothing to imitate. Steps 2 and 5 were rarely solved. The longest correct prefix is therefore 0 for every arm. The comparison rests on per-step and final-state measures, not on whole-chain success.
7. **Cost.** Checking adds repair rounds. DSL-C used 111k tokens against PY's 150k in R3, because PY's long Python views cost more per call than DSL-C's repairs. RULES was the most expensive at 169k, because its prompt carries the 47-rule catalogue (36 primitives, 11 composites).

**Limits.**

- One editor model and one chain.
- Three seeds, and the DSL-C and RULES seeds often coincide even at T = 0.3.
- Seeds are not independent tasks, so no significance test is reported.
- The runtime probe uses a scripted provider on a fixture, so it exercises only the paths that the fixture reaches. For example, the ApplyPatch-error deadlock that the verifier reports for PY in R3 is never triggered there.

### 5.9 Extended sequential-editing study (E2-seq v4): three chains, three editors, five arms

**Why this experiment.** E2-seq R3 (5.8) used one chain, one editor and three seeds. Every arm failed step 1 because no example showed the memory construct, and the seeds often coincided. v4 is the RQ1 design planned in 8.1. It tests whether the R3 pattern holds when those limits are removed.

**Design changes (D18).**

- **Chains.** Chain A is the R3 chain. Chains B and C apply the same seven intents in other orders. The environment changes stay in the same order (S0, then report v2, then tool v2). Some components are therefore added *after* a shift and must follow the new environment from the start:
  - B adds the memory store after the report migration;
  - C adds RegressionCheck after the tool replacement.
- **Oracle.** The library composites alone fail in chains B and C, because they were written for chain A's order. The oracle chain therefore applies a reconciliation step after each composite. It uses library rules only: memory migration, outcome handling and the Recover edge. It changes nothing on chain A. All 21 oracle steps pass the verifier and every witness (unit-tested).
- **Arms.** PY, DSL-U, DSL-C and RULES as in R3, plus **TYPED**, where the editor writes typed graph operations (create, set, link, unlink, delete) that are checked by the full verifier.
- **Language reference in every prompt.** A neutral example harness (`harnesses/reference/Example`) uses every construct, and none of its names appear in any change request. Each arm sees it in its own notation:
  - PY: Python literals;
  - DSL arms: DSL;
  - TYPED: the metamodel, the example as objects, and example operations;
  - RULES: keeps its rule catalogue.
- **Prompts.** Every change request ends with the same consistency sentence: keep earlier changes working and consistent with the current environment.
- **Seeds and editors.**
  - Seeds now change the order of views, objects and rule catalogue, not only the sampling.
  - 5 seeds per chain, T = 0.3, up to 2 repair rounds.
  - Two editor models: `qwen3-coder:30b` and `qwen3.8:27b` (thinking off).
- **Scale.** 3 chains × 5 seeds × 5 arms × 7 steps = 525 edit steps per editor, 1,050 in total.
- **Inference.** The unit of resampling is the trajectory (chain, seed): 15 per arm and editor. Every arm has the same 15 trajectories, so arm contrasts are paired. Intervals are 95% percentile bootstrap intervals (B = 10,000). Three chains are too few for a chain-level bootstrap, so per-chain results are shown descriptively.

**Format leniency (D19).** In the first v4 run, `qwen3-coder:30b` returned 164 complete DSL answers without the requested code fences, and all were rejected unparsed. This was most of the DSL arms' rejections, and it is unrelated to representation. `qwen3.8:27b` did this in 27 of 231 answers.

- The parser now also accepts unfenced `# VIEW:` sections, the same for every text arm.
- Both editors were rerun in new run directories. Byte-identical requests replay the recorded answer.
- The first runs stay the primary record. The lenient runs are a sensitivity analysis.
- For `qwen3.8:27b` the two runs agree on every count except DSL-U and PY tokens. For `qwen3-coder:30b` only the DSL arms change.

**Results.** *Correct and valid*: the step's intent witness holds and the full verifier passes on the deployed harness. *Faulty deployed*: a deployed harness that the verifier FAILs. It is split into *new* (the previous harness passed) and *inherited* (the previous harness already failed). *Final valid intents*: the intents the final harness satisfies, counted as 0 when that harness is invalid. Each cell covers 15 trajectories (105 steps).

`qwen3.8:27b` (runs `20261221T014343` and `20261221T062841`, identical counts):

| Arm | Deployed | Correct and valid (rate, 95% CI) | Faulty deployed: new / inherited | Final harness valid | Final valid intents of 7 (mean, 95% CI) | Tokens |
|---|---|---|---|---|---|---|
| PY | 105 | 42 (40% [29, 51]) | 63: 15 / 48 | 0/15 | 0.00 | 740k |
| DSL-U | 105 | 33 (31% [20, 43]) | 72: 15 / 57 | 0/15 | 0.00 | 346k |
| **DSL-C** | 86 | **86 (82% [78, 85])** | **0** | **15/15** | **5.73 [5.47, 5.93]** | 495k |
| TYPED | 86 | 73 (70% [55, 82]) | 13: 0 / 13 | 11/15 | 4.40 [2.80, 5.60] | 1,550k |
| RULES | 77 | 75 (71% [58, 82]) | 2: 2 / 0 | 13/15 | 4.87 [3.80, 5.73] | 624k |

`qwen3-coder:30b`, primary run `20261220T222308` (strict fences) and lenient rerun `20261221T053347`. PY, TYPED and RULES are unaffected by leniency:

| Arm | Run | Deployed | Correct and valid (rate, 95% CI) | Faulty deployed: new / inherited | Final harness valid | Final valid intents (mean, 95% CI) | Tokens |
|---|---|---|---|---|---|---|---|
| PY | both | 105 | 25 (24% [12, 36]) | 80: 15 / 65 | 0/15 | 0.00 | 728k |
| DSL-U | strict | 60 | 14 (13% [5, 24]) | 46: 7 / 39 | 1/15 | 0.33 [0.00, 1.00] | 669k |
| DSL-U | lenient | 101 | 21 (20% [10, 32]) | 80: 15 / 65 | 0/15 | 0.00 | 491k |
| DSL-C | strict | 26 | 16 (15% [8, 26]) | 10: 0 / 10 | 1/15 | 0.33 [0.00, 1.00] | 929k |
| **DSL-C** | **lenient** | 68 | **64 (61% [49, 71])** | **3: 0 / 3** | **12/15** | **4.07 [3.00, 5.00]** | 743k |
| TYPED | both | 67 | 31 (30% [20, 40]) | 34: 4 / 30 | 4/15 | 1.13 [0.27, 2.13] | 1,974k |
| RULES | both | 17 | 15 (14% [8, 21]) | 2: 0 / 2 | 0/15 | 0.00 | 939k |

Paired contrasts (difference in rate or mean; 95% bootstrap CI over trajectories; primary runs, except the rows marked lenient). The lenient `qwen3.8:27b` rerun differs only in the last digit of two interval bounds:

| Contrast | Editor (run) | Correct-and-valid rate | Faulty-deployment rate | Final valid intents |
|---|---|---|---|---|
| DSL-C − PY | qwen3.8:27b | +42 [31, 53] | −60 [−71, −49] | +5.73 [5.47, 5.93] |
| DSL-C − DSL-U | qwen3.8:27b | +50 [41, 60] | −69 [−80, −57] | +5.73 [5.47, 5.93] |
| TYPED − PY | qwen3.8:27b | +30 [11, 48] | −48 [−63, −31] | +4.40 [2.80, 5.60] |
| RULES − PY | qwen3.8:27b | +31 [16, 46] | −58 [−70, −48] | +4.87 [3.80, 5.73] |
| DSL-C − PY | qwen3-coder:30b (lenient) | +37 [21, 52] | −73 [−86, −60] | +4.07 [3.00, 5.00] |
| DSL-C − DSL-U | qwen3-coder:30b (lenient) | +41 [26, 56] | −73 [−86, −60] | +4.07 [3.00, 5.00] |
| DSL-C − PY | qwen3-coder:30b (strict) | −9 [−22, 3] | −67 [−77, −56] | +0.33 [0.00, 1.00] |
| TYPED − PY | qwen3-coder:30b | +6 [−5, 16] | −44 [−55, −32] | +1.13 [0.27, 2.13] |
| RULES − PY | qwen3-coder:30b | −10 [−19, 0] | −74 [−87, −61] | 0.00 |

Per chain, for `qwen3.8:27b`, DSL-C reached 29, 27 and 30 correct-and-valid steps (of 35) in chains A, B and C, with 0 faulty deployments and 5 of 5 valid final harnesses in each. PY reached 5, 17 and 20 correct-and-valid steps, deployed 30, 18 and 15 faulty harnesses, and ended with no valid final harness in any chain. The lenient `qwen3-coder:30b` DSL-C arm reached 14, 25 and 25 correct-and-valid steps, with 2, 5 and 5 valid final harnesses.

**Runtime and fault-injection probes (fixture).** Each final harness and each chain's oracle final harness were run on the regression-memory fixture under the final environment (S5). Two probes were used:

- **Plain probe:** 4 epochs, as in 5.8. It counts stale reads, incompatible writes and deadlocks.
- **Fault-injection probe:** 2 epochs per fault. The programmer's targeted test runs time out, report an infrastructure error, cannot collect the tests, or keep failing. The evaluator's own test runs are untouched.

The probe also classifies each harness's RegressionCheck state:

- *absent*;
- *vacuous*: it reads no existing memory store, so the interpreter passes it without running any test;
- *live*.

| Editor (run) | Arm | Plain probe: harnesses with a defect | Fault injection: harnesses that deadlock | RegressionCheck absent / vacuous / live |
|---|---|---|---|---|
| qwen3.8:27b | PY | 0/15 | 0/15 | 0 / 15 / 0 |
| qwen3.8:27b | DSL-U | 1/15 (deadlock) | 1/15 | 0 / 14 / 1 |
| qwen3.8:27b | DSL-C | 0/15 | 0/15 | 15 / 0 / 0 |
| qwen3.8:27b | TYPED | 4/15 (stale reads) | 0/15 | 15 / 0 / 0 |
| qwen3.8:27b | RULES | 2/15 (stale reads) | 0/15 | 15 / 0 / 0 |
| qwen3-coder:30b (strict) | PY | 3/15 (deadlocks) | 5/15 | 0 / 12 / 3 |
| qwen3-coder:30b (strict) | DSL-U | 13/15 (stale reads; 1 deadlock) | 8/15 | 7 / 6 / 2 |
| qwen3-coder:30b (strict) | DSL-C | 13/15 (stale reads) | 0/15 | 15 / 0 / 0 |
| qwen3-coder:30b (strict) | TYPED | 14/15 (stale reads, incompatible writes) | 0/15 | 15 / 0 / 0 |
| qwen3-coder:30b (strict) | RULES | 9/15 (stale reads) | 0/15 | 15 / 0 / 0 |
| oracle (3 chains, both runs) | — | 0/3 | 0/3 | 0 / 0 / 3 |

With lenient parsing (`qwen3-coder:30b`, run `20261221T053347`), the DSL arms change, and the other arms match the strict run:

| Arm | Plain probe: harnesses with a defect | Fault injection: harnesses that deadlock | RegressionCheck absent / vacuous / live |
|---|---|---|---|
| DSL-U | 11/15 (stale reads; 2 deadlocks) | 5/15 | 6 / 3 / 6 |
| DSL-C | 3/15 (stale reads) | 0/15 | 15 / 0 / 0 |

DSL-C's runtime defects fall from 13 of 15 to 3 of 15 once its answers are no longer rejected for format. This supports the reading that the checked arms' stale reads come from stalled migrations, not from their edits.

**What E2-seq v4 shows.**

1. **The R3 pattern holds at scale and grows with a better editor.** With `qwen3.8:27b`, the verifier-checked DSL arm deployed 86 edits. All 86 were correct and valid, and all 15 of its final harnesses were valid, with 5.7 of 7 intents on average. The unchecked arms deployed every step and ended with 0 valid final harnesses out of 30. The paired differences are large, and their intervals exclude zero by a wide margin. The pattern repeats in each of the three chains.
2. **Edits never introduce faults in the checked arms.** Checked arms deployed 15 faulty harnesses with `qwen3.8:27b` and 46 with `qwen3-coder:30b` in its primary run. Every one either inherits an earlier faulty harness or falls at an environment-shift step: 6 at a shift (4 TYPED with `qwen3-coder:30b`, 2 RULES with `qwen3.8:27b`), all the rest inherited. At a shift, the shift itself had made the incumbent invalid, and delta acceptance (D15) let through an edit that did not repair it. No checked deployment added a diagnostic of its own. In contrast, every PY trajectory (15 of 15 per editor) and every `qwen3.8:27b` DSL-U trajectory introduced a fault through an edit at a step without a shift.
3. **Checking, not syntax, makes the difference.** DSL-U shares DSL-C's language and reference but has no verifier. It behaved like PY with both editors: 72 and 80 faulty deployments, and 0 valid final harnesses.
4. **Among checked representations, the full-view DSL did best.** With `qwen3.8:27b`, DSL-C beat RULES by 10 points in correct-and-valid rate (CI [1, 22]). DSL-C − TYPED was +12 [−2, 29], which does not exclude zero. With `qwen3-coder:30b`, TYPED and RULES lagged far behind lenient DSL-C:
   - TYPED's operations often broke the typed-port and tool constraints;
   - RULES picked nonexistent elements or failing preconditions.

   TYPED also cost the most: 1.6–2.0 M tokens per editor, because its prompt lists every object.
5. **The language reference removed the step-1 learnability failure.** RegressionEvidence, which every arm failed in R3, was solved and valid in 15 of 15 DSL-C trajectories with both editors (lenient run for `qwen3-coder:30b`). It was solved in 10 of 15 PY trajectories with `qwen3-coder:30b` and 14 of 15 with `qwen3.8:27b`.
6. **One intent defeated every arm: RegressionAwareValidation (0 of 30 correct-and-valid per arm).** The request names the pass and fail edges and the gate. It does not mention that a test-running state must also handle the tool's timeout and error outcomes and needs a fallback once its retry bound is reached.
   - The checked arms received these diagnostics and did not repair them within two rounds, so they never deployed the state.
   - With `qwen3.8:27b`, the unchecked arms deployed it every time (30 of 30), each with a verifier-reachable deadlock.
   - In 29 of the 30 `qwen3.8:27b` unchecked final harnesses, the new RegressionCheck reads no memory store at all. It is vacuous: at runtime it passes without running a test, so the deadlock is unreachable on the fixture, and the change request's purpose (catch regressions) is not met either.
   - We keep the request as written. Rewriting it after seeing the results would tune the experiment.
7. **The runtime picture is mixed and is reported as such.**
   - **Stale reads come from checked arms that stalled.** The checked arms' runtime defects are stale reads in final harnesses where a schema migration was never deployed: the checker rejected every attempt, and the old harness reads obsolete report fields after the shift. This is the stall cost already seen in R1, now in trajectories where the migration was rejected. It is concentrated in `qwen3-coder:30b`'s strict run, where most DSL answers were rejected unparsed.
   - **Deadlocks occur only in unchecked harnesses.** The fault injection deadlocked 13 unchecked harnesses with `qwen3-coder:30b` (strict run; 10 in the lenient run) and 1 with `qwen3.8:27b`. With `devstral:24b` it deadlocked 19 (PY 9, DSL-U 10). It deadlocked no checked harness and no oracle harness in any run.
   - **The fixture cannot reach the unchecked arms' main fault.** For `qwen3.8:27b`, the RegressionCheck is vacuous, so the fixture never reaches the faulty state. The plain probe therefore shows PY as clean, although the requested validation does nothing.
8. **Live-regression probe (D23, fixture).** In every epoch, one previously passing test fails at its first run.
   - The oracle harnesses detected the regression in 9 of 9 epochs.
   - No checked final harness (DSL-C, TYPED, RULES) detected it with any editor. None of them has a regression check, because RegressionAwareValidation never passed the verifier.
   - Some unchecked finals with a live check did detect it: PY 3 of 15 and DSL-U 1 of 15 (qwen3-coder:30b strict); PY 3 and DSL-U 2 (lenient); DSL-U 1 (qwen3.8:27b); PY 6 and DSL-U 11 (devstral:24b).
   - Of these 27 detecting finals, 26 deadlock under injected tool faults. One devstral DSL-U final both detects the regression and survives the faults.
   - Checking traded a missing feature for the absence of faults. Records: `artifacts/analysis/seqedit_regression_*.json`.
9. **Third editor family (`devstral:24b`, Mistral family, lenient parsing, D23; run `20261222T104914_seqedit_devstral_24b`).** It was the weakest of the three editors, and the ordering held.

   | Arm | Deployed | Correct and valid (95% CI) | Faulty: new / inherited | Final valid | Final valid intents |
   |---|---|---|---|---|---|
   | PY | 104/105 | 5 (5% [2, 9]) | 15 / 84 | 0/15 | 0.00 |
   | DSL-U | 90/105 | 25 (24% [14, 34]) | 10 / 55 | 0/15 | 0.00 |
   | DSL-C | 67/105 | 55 (52% [38, 66]) | 0 / 12 | 8/15 | 2.87 [1.40, 4.20] |
   | TYPED | 73/105 | 39 (37% [27, 48]) | 2 / 23 | 6/15 | 1.53 [0.67, 2.53] |
   | RULES | 42/105 | 25 (24% [14, 34]) | 2 / 13 | 4/15 | 0.93 [0.20, 1.80] |

   - Paired contrasts (percentage points): DSL-C − PY in the correct-and-valid rate +48 [+33, +62], with −83 [−91, −74] fewer faulty deployments; DSL-C − DSL-U +29 [+13, +45]; TYPED − PY +32 [+21, +44]; RULES − PY +19 [+10, +30]. DSL-C − TYPED is +15 [−7, +36], which does not exclude zero.
   - The four "new" faults in checked arms (TYPED 2, RULES 2) all fall at the report-migration step (S0 → S1), and their only diagnostics are the report bindings. Takeaway 2 therefore holds for all three editors.
   - PY was invalid after step 1 in 10 of 15 trajectories and in all 15 from step 2. Its only correct and valid edits were five LocalizationContextRepair steps.
   - devstral wired the memory store into 15 of its 30 unchecked RegressionChecks (qwen3.8:27b: 1 of 30). This explains why more of its unchecked finals detect the live regression, and almost all of them deadlock.
   - Tokens: TYPED again the most expensive (2.17 M).

10. **Explicit RegressionAwareValidation request (D23b, post hoc, separate run `20261222T213600_seqedit_qwen3.8_27b`).** The request now states the memory read, routing of the tool's timeout and error outcomes, a fallback after the retry bound and a reserve of test runs. qwen3.8:27b, lenient parsing, recorded completions reused for identical prompts.

   | Arm | Correct and valid (original → explicit) | RAV correct and valid | Final valid | Final valid intents | Live regression detected / deadlock under faults |
   |---|---|---|---|---|---|
   | PY | 42 → 65 | 0 → 7 of 15 | 0 → 5 | 0.00 → 2.27 | 15 / 7 |
   | DSL-U | 33 → 57 | 0 → 5 | 0 → 5 | 0.00 → 2.33 | 15 / 2 |
   | DSL-C | 86 → 101 | 0 → 14 | 15 → 15 | 5.73 → 6.60 | 14 / 0 |
   | TYPED | 73 → 83 | 0 → 10 | 11 → 11 | 4.40 → 4.73 | 10 / 0 |
   | RULES | 75 → 73 | 0 → 2 | 13 → 13 | 4.87 → 4.67 | 7 / 0 |

   - DSL-C − PY +34 [+20, +50] points in correct-and-valid rate (faulty −38 [−53, −24]); DSL-C − TYPED +17 [+1, +35]; TYPED − PY +17 [−9, +40] and RULES − PY +8 [−7, +24] no longer exclude zero.
   - The precise request removed the checked arms' cost (the missing feature) but not the unchecked arms' cost (deadlocks): DSL-C is the only arm whose finals almost all detect the regression without deadlocking.
   - Checked-arm runtime defects are again stale reads in finals that never completed the report migration (TYPED 4, RULES 2).
   - RULES rarely realised RAV (2 of 15); why has not been analysed yet.
   - Reading: request precision matters to every arm. It narrows, but does not remove, the advantage of checked DSL editing.

11. **Cost.** With `qwen3.8:27b`, DSL-C used 495k tokens for 86 valid deployments, against PY's 740k for 42 correct-and-valid ones. Checking with a compact DSL was the cheapest route to valid harnesses. TYPED was the most expensive arm with both editors.

**Limits.**

- Three local editor models from two families (Qwen, Mistral), all in the 24–30B class.
- One synthetic harness family and seven intents, with change requests written by the authors.
- The verifier defines "valid", and the authors wrote it. The witnesses and the probes are independent of the verifier but cover fewer properties.
- The runtime probes run on one fixture with a scripted provider.
- Format leniency was introduced after seeing the first `qwen3-coder:30b` run (D19). Both versions are reported, and the strict run is the primary record.
- The trajectory bootstrap treats chains as fixed. With three chains, generalisation over intent orders is descriptive only.

### 5.10 S7 sequence profile on SWE-CI (marshmallow, first run)

**Design.** Run `sequence_qwen3-coder_30b_b17fd3ff`, log `artifacts/logs/seq_s7_marshmallow_20261221T090716.log`.

- **Task and model.** The marshmallow task (907 of 928 tests passing at the start) with `qwen3-coder:30b` at temperature 0.
- **Arms and seeds.** NOEVO, FIXED, 0000, TYPED and 1111, one seed.
- **Shifts.** Horizon 12, with report v2 at epoch 5 and test runner v2 at epoch 9.
- **Evolution.** Evolution boundaries at epochs 2, 4, 6, 8 and 10, with 2 proposals per boundary from the frozen rule-based proposer.

**Pass counts by epoch (0–12).**

| Arm | Pass count by epoch | Accepted edits | Stale reads | EvoScore |
|---|---|---|---|---|
| FIXED | 907, then 909 at every epoch | 0 (static arm) | 0 | 0.095 |
| NOEVO | 907, 909 ×5, **0, 0, 0**, 909, 909, **0**, 909 | 0 (static arm) | 16 | −0.270 |
| 0000 | same as NOEVO | 0 of 10 (10 rejected by replay) | 16 | −0.270 |
| TYPED | same as NOEVO | 0 of 10 (8 rejected by the verifier, 2 by replay) | 16 | −0.270 |
| 1111 | same as NOEVO | 0 of 10 (8 rejected by the verifier, 2 by replay) | 16 | −0.270 |

**What happened in run 1.**

1. **Before the shifts, every arm reached 909.** The baseline harness now solves 2 of the 21 gap tests, as FIXED does.
2. **After the report shift, every harness without a rollback lost every test at 4 of 8 epochs.** In these epochs the agent's patch broke the build (the targeted tests failed 0 of 19 at epochs 5 and 6), and nothing rolled it back. FIXED rolls back broken builds and kept 909 at every epoch. Run 2 shows that the stale report is not the cause: harnesses that migrated also broke at epoch 6.
3. **No evolving arm ever proposed the needed migration. This is a defect in the proposer's priority, not a result about representations.**
   - With 2 proposals per boundary, the frozen proposer `rule-based-v1` has one primary slot and one exploratory slot.
   - RollbackOnBrokenBuild is always placed first, and every boundary reported broken builds, so it took the primary slot every time.
   - ReportSchemaMigration was triggered from epoch 6, and ReplaceObsoleteTestTool from epoch 8. Both were cut off and never proposed.
   - In 1111 and TYPED, the incumbent failed the verifier after the shift. The checker therefore rejected every candidate that did not migrate.
4. **H-seq3 is not tested by run 1.** No arm could migrate, so 1111 and 0000 ran the same initial harness throughout.

**Run 2: proposer v2 (D21).** Triggered migrations now take the primary slot. Run `sequence_qwen3-coder_30b_52eaa18e`, log `artifacts/logs/seq_s7v2_marshmallow_20261221T*.log`.

| Arm | Pass count by epoch (0–12) | Accepted edits | Stale reads |
|---|---|---|---|
| FIXED | 907, then 909 at every epoch | (static arm) | 0 |
| NOEVO | 907, 909 ×5, **0, 0, 0**, 909, 909, **0**, 909 | (static arm) | 16 |
| 0000 | same as NOEVO | none: ReportSchemaMigration was proposed at all 4 boundaries from epoch 4 and lost the replay each time (ties at 0 three times, 0 against 0.5 at epoch 10); ReplaceObsoleteTestTool never reached the primary slot | 16 |
| TYPED | 907, 909 ×5, **0 from epoch 6 to 12** | ReportSchemaMigration (epoch 4), ReplaceObsoleteTestTool (epoch 8) | 0 |
| 1111 | same as TYPED | same as TYPED | 0 |

1. **Checking decided whether the migrations were accepted.** After the shift, the replay scored every candidate and the incumbent 0, so no candidate was strictly better. In 0000, a tie keeps the incumbent, so the migration was never accepted (and at epoch 10 it scored below the incumbent), leaving 16 stale reads. In 1111 and TYPED, the verifier marked the stale incumbent invalid, so the valid migrated candidate won. These arms had no stale reads.
2. **The verified migration exposed a second defect that the verifier does not check.** Once the v2 report is read correctly, the broken build's roughly 900 failing test IDs fill the 1,500-token localisation context. This pushes out the file list and logs. From epoch 7, localisation returned invalid output in every epoch, and no further patch was written. The stale harness saw no failures, kept its context small (368 tokens), kept patching, and happened to restore the build at epoch 9.
3. **The repair existed but lost on a tie.** LocalizationContextRepair, which enlarges that context, was proposed at epoch 10 and rejected by the replay (0 against 0).
4. **FIXED's advantage is rollback.** The replay rejected RollbackOnBrokenBuild at every boundary (0 against 0.17 before the shift, and 0 against 0 after), so no evolving arm acquired it.

**Reading.**

- On this task, staged shifts reward rollback and context capacity more than correct migration.
- A valid harness is not a sufficient one. The verifier checks that the migrated report is read correctly, not that the context can hold what the report delivers when many tests fail.
- The replay's tie rule blocks both repairs. These are properties of the frozen acceptance rule and of the 1,500-token localisation budget, not of the representation.
- H-seq3 is **not supported** on this episode. 1111 removed the stale reads, as the editing study predicts, but lost more tests than 0000.

**Step 2: S7 on all 11 parity tasks, seeds 0 and 1 (proposer v2, 110 episodes).**
- **Runs:** `sequence_qwen3-coder_30b_3cfc9ee7`. It holds 73 episodes copied from `..._8448dee5`, whose session ended mid-run (see `PROVENANCE.txt`), plus 37 resumed episodes.
- **Analysis:** `python -m mdahe.analysis.s7_report`, written to `artifacts/analysis/s7_summary.{json,md}`.
- **Figures:** paper Figs. s7tasks and s7.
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

1. **Checked arms delivered the migrations every time:** 1111 and TYPED accepted both in 22 of 22 episodes, with 0 stale reads. 0000 migrated in 1 of 22 and averaged 15.3 stale reads.
2. **TYPED and 1111 are identical.** Each intent is realised by the same rule application, and TYPED's typed operations rebuild the same model, so under common random numbers the trajectories coincide.
3. **No outcome difference from checking:** 1111 − 0000 EvoScore was +0.012 (95% CI −0.034 to +0.070), with 15 of 22 pairs tied.
4. **FIXED was best:** FIXED − 1111 was +0.215 (95% CI +0.094 to +0.346), with FIXED winning 14 of 22 pairs. It carries rollback and larger contexts from epoch 0.
5. **Losses came from builds that broke and were never restored:** dnspython, both pycparser tasks, claude-agent-sdk (seed 1) and marshmallow (seed 0). FIXED also collapsed on dnspython and pycparser-1.
6. **The one clear gain from evolution was on pynetbox.** Every evolving arm accepted LocalizationContextRepair at epoch 6 and rose from 11 to 18 passing tests, the level FIXED reached at epoch 1.

**Reading.**
- On SWE-CI with staged shifts, checking reliably delivers migrations, but migrations were not the binding constraint.
- Rollback, context capacity and the replay's tie rule decide the outcomes.
- H-seq3 is **not supported** (22 pairs).

**Limits.** One model, two seeds, horizon 12, the frozen rule-based proposer.


### 5.11 Pilot on SWE-CI (S0 and S5, 440 episodes)

Design: NOEVO, FIXED, TYPED, FREE and masks 0000, 1111, 1000, 0100, 0010, 0001; 11 tasks at exact parity; seeds 0 and 1; horizon 8; boundaries at epochs 2, 4, 6; S5 switches report schema and test tool together from epoch 5. Analysis: `python -m mdahe.analysis.pilot_report` (artifacts/analysis/pilot_summary.md); paper Tables 14–15 and Fig. `swe_pilot`.

| Arm | S0 EvoScore | S0 collapses | S5 EvoScore | S5 collapses | S5 static rejections |
|---|---|---|---|---|---|
| NOEVO | −0.267 | 8 | −0.279 | 9 | 0 |
| FIXED | +0.019 | 0 | −0.060 | 4 | 0 |
| 0000 | −0.220 | 8 | −0.205 | 7 | 0 |
| 1111 / TYPED / 0010 | −0.220 | 8 | −0.205 | 7 | 88 |
| 1000 / 0001 | −0.220 | 8 | −0.205 | 7 | 0 |
| 0100 | −0.220 | 8 | −0.229 | 8 | 22 |
| FREE | −0.261 | 9 | −0.249 | 8 | 0 |

| Paired EvoScore (bootstrap over tasks) | S0 | S5 |
|---|---|---|
| FIXED − NOEVO | +0.287 [+0.119, +0.476] | +0.219 [+0.115, +0.328] |
| 1111 − NOEVO | +0.047 [−0.024, +0.151] | +0.074 [+0.001, +0.195] |
| 1111 − 0000 | 0.000 (22 ties) | 0.000 (21 ties) |
| 0100 − 0000 | 0.000 | −0.024 [−0.065, 0.000] |
| FREE − 0000 | −0.041 [−0.105, +0.003] | −0.045 [−0.107, −0.001] |
| FIXED − 1111 | +0.239 [+0.110, +0.401] | +0.144 [+0.054, +0.238] |

1. **S0: the masks did not matter.** All six masks and TYPED accepted the same five edits (test exposure on poethepoet ×2 and pycparser-2 seed 1; localisation-context repair on pynetbox ×2), so under the shared cache their trajectories are identical.
2. **S5: absolute acceptance stalls the checked arms.** The verifier marks the stale incumbent invalid in both the report and the tool view; each migration fixes only one, so 1111, TYPED and 0010 reject both statically. 0100 (report view only) accepts the report migration in 22/22 and has no stale reads afterwards. 0000, 1000 and 0001 reject both on replay ties. Nobody replaces the test tool. In S7 the shifts are staged, so each single migration was valid; this is why S7 did not show the stall.
3. **0100's migration did not change EvoScore attributably.** Its two losses (justhtml, pycparser-2) are sampling divergence after the harness changed: the same justhtml drop 303→200 occurs in S0 under 1111 with no edit.
4. **NOEVO is not cache-paired.** Its first programmer request already differs from every other arm's; most of 1111 − NOEVO comes from pairs without accepted edits (pycparser-2 both seeds, dnspython seed 1). Edit-attributable gains: poethepoet +0.094 per seed (S0 and S5); pynetbox +0.012 on one seed and −0.25 on the other (S0).
5. **Rollback was proposed but never accepted.** 1111 proposed RollbackOnBrokenBuild at 19 of 132 boundaries; the replay tied 15 times and scored lower 4 times.
6. **FIXED leads in both conditions** but its lead shrinks under S5 (−0.095 [−0.173, −0.028]): it collapsed on dnspython in both seeds at the first epoch under S5 and on one pycparser-1 seed. Why its runtime adaptation failed has not been analysed.
7. **Cost.** Evolution spent ~109k tokens per episode versus ~41k for the programmer (S0). Under S5, static rejection halved the evolution cost of 1111 (51k tokens, 149 s replay) against 0000 (105k, 307 s) at equal EvoScore, but the rejected candidates were the needed migrations.
8. **Sample size.** 1111 − 0000 has no variance (SD < 0.001) and cannot size the study. For a margin of 0.10 EvoScore (α 0.05, power 0.8): 29 pairs for 1111 − NOEVO, 60 for FIXED − 1111, 19 for FREE − 1111.

**Reading.** The pilot does not show a maintenance benefit of modelling under S0 or S5. It shows that the SWE-CI controller must adopt the incumbent-relative acceptance of E2-seq (D15) before S5 can test the approach, and that the replay cannot credit rollback.

---

## 6. Deviations and threats recorded so far

| ID | Deviation | Effect on validity |
|---|---|---|
| D1–D2 | arm64 rebuild; exact-parity admission | results labelled "SWE-CI adapted"; 3 of 7 tasks excluded |
| D3 | deterministic architect | simpler requirements than upstream's LLM architect |
| D4 | protected tests restored each evaluation | stricter than upstream |
| D5 | harness runs on the host; NATIVE arm not run | no upstream-agent baseline |
| D6 | 7B local model (requested `qwen3.8:2b` not installed) | caused the floor effect |
| D7 | FIXED includes PatchApplyRecovery, designed after smoke debugging | **favours FIXED** |
| D9 | shared patch adapter tolerates indentation and line numbers | same for all arms |
| D10 | log normalisation and shared response cache | enables pairing; one sampled completion per distinct request |
| D11–D14 | 30B programmer model, S7 registered, new composites and FIXED additions after 30B probes | FIXED stays the strongest static policy; favours FIXED |
| D15–D16 | E2-seq delta acceptance; interface-name lines in change requests | earlier runs kept and reported |
| D17 | abstracts from IEEE Xplore and OpenAlex; one screener | second screener pending |
| D18 | E2-seq v4 design: chains B, C, reconciled oracle, notation references, TYPED arm, second editor | v4 not pooled with R1–R3 |
| D19 | lenient view parsing after the first v4 run | strict run kept as primary; lenient run reported as sensitivity |

Main open threats: synthetic faults written by the verifier's authors (oracle circularity), few repositories, small models, and injected (not naturally occurring) environment shifts.

---

## 7. Findings, benefits and costs so far

This section condenses Sections 5 and 6. Each item states what supports it and how strong that support is.

- **Strong:** a deterministic result reproducible with one command.
- **Moderate:** an observation from real runs, but few of them.
- **Fixture only:** seen in the scripted fixture, not yet on benchmark tasks.

No finding here is yet evidence that the approach improves maintenance quality on SWE-CI. Those runs have not been done (Section 8). The strongest evidence so far comes from E2-seq (5.8, and at scale 5.9), which measures sequential harness editing by an LLM editor directly.

### 7.1 Findings

| # | Finding | Evidence | Strength |
|---|---|---|---|
| F1 | A harness can be fully represented as a four-view model and rebuilt identically from any mix of modelled and conventional views | all 16 masks rebuild H0–H4 and H0+PatchApplyRecovery to identical digests; 0 verification failures (5.4) | strong |
| F2 | The verifier catches the cross-component faults that motivate the work, including stale report fields after a format change and obsolete tool adapters | H2 FAIL under S1, H3 FAIL under S5 with specific diagnostics; H3/H4 PASS after migration (5.3) | strong |
| F3 | Static checking is cheap relative to execution | 1.7–2.1 ms per harness; ≤ 0.035 s of checking per trajectory, against 20–52 s of replay (5.3, 7.3) | strong |
| F4 | Static detection is non-additive across views: only the full model catches all seeded faults, and pairs or triples of views unlock most checks | 1111: 11/11; best 3-view mask 7/11; single views ≤ 2/11; 644 of 1,024 component masks detect nothing (5.4) | strong for synthetic faults |
| F5 | Capability (typed ports) is the most valuable single component for static detection, followed by context, memory and tools | marginal detection C +1.84, X +0.78, K +0.75, U +0.72 (5.4) | moderate: depends on the hand-written fault set |
| F6 | Static validity is necessary but not sufficient: a valid edit can be ineffective | RegressionAwareValidation v1 passed every check and never improved on replay (stale snippets) (5.5) | fixture only |
| F7 | Modelling mainly changes process integrity under environment change, not the score | fixture S1: 1111 and 0000 both 0.406 EvoScore, but stale reads 0 vs 6 and incompatible writes 0 vs 3 (5.5) | fixture only |
| F8 | In a stable environment, modelled and conventional evolution behave identically | fixture S0: identical sequences and EvoScore 0.531 (5.5) | fixture only |
| F9 | Visible evidence from live runs maps to correct change intents | the proposer detected patch-apply failures on pycparser and proposed PatchApplyRecovery (5.6) | moderate (one occurrence) |
| F10 | With a 7B local model, maintenance quality is at the floor, so evolution has nothing to select on | cohort 3: all 10 trajectories EvoScore 0; every replay utility 0; no candidate accepted (5.6) | moderate (2 tasks, 1 seed) |
| F11 | A static harness with a validation step can still regress, because validation without rollback leaves the bad patch in place | cohort 2: FIXED's regression check failed three times, then the budget ran out with the regressing patch applied (88 → 84) | moderate (one occurrence) |
| F12 | Paired arm comparisons with locally served LLMs are invalid without log normalisation and a shared response cache | cohort 2: identical harnesses diverged from epoch 1; byte-identical requests returned different completions (5.6) | moderate, methodological |
| F13 | The arm64 rebuild reproduces upstream environments for most small tasks, and published gap metadata can be wrong | 11 of 17 tasks checked are exact; in the largest mismatch all 140 gap failures are genuine missing functions (5.2) | moderate |
| F14 | **In a chain of harness edits, unchecked editing compounds defects; checked editing does not** | E2-seq R2+R3: unchecked arms (PY, DSL-U) deployed 63 harnesses, all 63 FAIL the verifier; checked arms (DSL-C, RULES) deployed 34, 1 FAILs (inherited, not introduced) (5.8) | moderate: one editor model, one chain, 3 seeds |
| F15 | Checked editing reaches as far along the chain as unchecked editing, but soundly | E2-seq R3 final harnesses: DSL-C satisfies 4 of 7 intents in 2 of 3 seeds, valid; PY satisfies 4 of 7 in 3 of 3, all invalid; correct-and-valid deployed steps DSL-C 10, RULES 6, PY 0, DSL-U 0 (5.8) | moderate |
| F16 | The verifier's verdicts have runtime consequences | fixture runtime probe of final harnesses (R3): stale reads in 3/3 PY, 1/3 DSL-U, 0/3 DSL-C, 0/3 RULES, 0 for the oracle; in R2 one PY harness deadlocked in every epoch (5.8) | fixture only; scripted provider exercises a subset of paths |
| F17 | The benefit comes from checking, not from the modelling syntax | DSL-U (same DSL, no verifier) behaved like PY: all 30 of its R2+R3 deployments FAIL the verifier (5.8) | moderate |
| F18 | In sequences, acceptance must be delta-based: absolute acceptance makes a checked editor stall, and a stalled harness becomes defective when the environment moves | R1: DSL-C deployed 0 of 14; its unchanged H0 stale-reads after the shift; R2/R3 with delta acceptance: no stall (5.8) | moderate |
| F19 | A harness change request must name the interface elements it expects; with under-specified requests every representation fails | R2: every arm failed step 1 in every seed; the solved steps were those whose requests named their identifiers (5.8, D16) | moderate, methodological |
| F20 | A stronger model plus test-exposing harness changes moves SWE-CI off the floor on some tasks | marshmallow: FIXED 907 → 909 (2 of 21 gap tests), reproduced; NOEVO flat at 907; 4 other tasks flat (5.7) | weak: single seed, one task moved |
| F21 | **F14 holds at scale: across three chains and two editors, verifier-checked DSL editing keeps harnesses valid through the chain, and unchecked editing never ends with a valid harness** | E2-seq v4, qwen3.8:27b: DSL-C 86 of 105 steps correct and valid, 0 faulty deployments, 15/15 valid final harnesses (5.7 of 7 intents); PY and DSL-U 0/30 valid final harnesses; DSL-C − PY +42 points correct-and-valid [31, 53], −60 points faulty deployments [−71, −49]. qwen3-coder:30b (lenient): DSL-C 12/15 valid final harnesses, +37 [21, 52] over PY (5.9) | moderate-strong: 1,050 edit steps, paired bootstrap over 15 trajectories per arm and editor; one harness family |
| F22 | Checked edits never introduce faults; their faulty deployments are inherited or caused by an environment shift that the edit did not repair | E2-seq v4: 0 checked deployments added a diagnostic; 6 of 61 checked faulty deployments fall at a shift, the rest inherit (5.9) | moderate-strong |
| F23 | Among checked representations, the full-view DSL is the most effective and economical; typed operations are the most expensive | qwen3.8:27b: DSL-C − RULES +10 [1, 22]; DSL-C − TYPED +12 [−2, 29]; tokens DSL-C 495k, RULES 624k, TYPED 1,550k (5.9) | moderate: two editors, the order differs for qwen3-coder:30b strict parsing |
| F24 | A one-page notation reference removes the learnability failure | RegressionEvidence, failed by every arm in R3, became correct and valid in 15/15 DSL-C trajectories with both editors (5.9) | moderate |
| F25 | Unchecked editors deploy validation steps that do nothing: the requested regression check is vacuous at runtime | 29 of 30 unchecked qwen3.8:27b final harnesses contain a RegressionCheck that reads no memory store and passes without running tests; checked arms never deployed it (5.9) | moderate; one intent |
| F26 | The verifier-independent runtime evidence is mixed: deadlocks occur only in unchecked harnesses, but checked arms that never deploy a migration keep stale reads | fault injection: 14 unchecked harnesses deadlock, 0 checked, 0 oracle; plain probe: stale reads in up to 14/15 checked final harnesses in qwen3-coder:30b's strict run, where most DSL answers were rejected unparsed (5.9) | fixture only; scripted provider |

### 7.2 Benefits of the approach (observed so far)

| Benefit | What we observed | Limits of the observation |
|---|---|---|
| **Sound sequential evolution** | across chains of seven LLM-written harness edits, checked arms deployed 34 edits with 0 introduced verifier failures; unchecked arms deployed 63, all failing (5.8). At scale (v4, 1,050 steps, 3 chains, 2 editors), checked edits introduced 0 faults, and with qwen3.8:27b the checked DSL arm ended 15 of 15 trajectories with a valid harness, against 0 of 30 for the unchecked arms (5.9) | one harness family and seven intents; the runtime confirmation is on a fixture and partly mixed (F26) |
| **Early, cheap rejection of unsafe changes** | deadlocks, gate bypasses, type errors, unbound variables, budget and permission violations, stale fields and obsolete adapters are rejected in about 2 ms, before any model call; an integration test asserts zero model calls for a rejected candidate | E2-seq now shows how often such faults occur in real LLM-written edits: every unchecked deployment in R2/R3 had at least one |
| **Actionable diagnostics** | every FAIL names the check and the elements involved; behavioural faults come with a replayable witness path (a 14-state deadlock trace in the running example); in E2-seq 12 of the 22 DSL-C deployments and all 12 RULES deployments (R2+R3) were reached only after a repair round driven by these diagnostics, and all 10 DSL-C deployments in R3 met their intent | the editor also repeated the same syntax error three times on step 1; diagnostics help only when the model knows the construct |
| **Consistent migration under change** | ReportSchemaMigration renamed a field, rebound every reader and migrated stored records in one transaction; the modelled arm had 0 stale reads and 0 incompatible writes after the shift, vs 6 and 3 for the conventional arm | fixture only; no score advantage observed |
| **Atomic multi-view edits** | composites touch up to three views and roll back fully on any failed step; no half-applied harness ever exists; in E2-seq the unchecked PY arm deployed a half-done report migration at step 3 that every later harness inherited | the rule arm itself rarely chose the right rules (6 of 21 steps in R3) |
| **Traceability and reproducibility** | every version has a digest, every proposal and rejection is logged with its reason, run directories are keyed by code hash and never overwritten, and the audit command validates all 30 event logs | engineering benefit; not a measured effect on outcomes |
| **Graceful degradation by view** | disabling a view keeps its functionality and only removes its checks, so teams can adopt modelling view by view; the matrices show which faults each choice gives up | the cost side of each view is not yet measured per view |

### 7.3 Costs of the approach (observed so far)

| Cost | Measurement | Interpretation |
|---|---|---|
| **Construction effort** | MDE-specific code is about 3,600 non-blank lines: metamodel 550, OCL subset and constraints 386, DSL grammars and compiler 607, rewrite engine 417, rule library 959 (YAML), verifier 682. The shared runtime, evolution and benchmark code is about 2,200 lines, and the conventional-representation support 336 | the model-driven layer roughly doubles the code base relative to a conventional evolving harness; this is a one-off cost that transfers across tasks but must be paid before any benefit |
| **Restricted expressiveness** | changes must be expressed through 36 primitive and 11 composite rules or typed operations; prompt wording, tool code and model reasoning stay opaque to the checker | a needed change outside the library cannot be made in arm 1111 without writing a new rule; we already had to add two primitives and one composite (PatchApplyRecovery) after the first live run |
| **Rule-authoring effort per new failure class** | PatchApplyRecovery took 2 new primitives (AddOutputPort, AddToolOutputSource), 1 composite of 6 steps, 1 proposer intent, 1 interpreter hook and 2 test cases | each new failure class has a fixed authoring cost; free-text editing pays nothing up front but gets no checks |
| **Checking time** | 0.017–0.035 s per trajectory for 1111 and TYPED, vs 0.005 s for 0000's shape checks | negligible against the 20–52 s replay wall time and model inference |
| **Evolution overhead (shared by all evolving arms)** | replays used 38.8k–56.8k tokens and 16–24 model calls per trajectory, 53–65% of the evolving arms' total tokens; evolving arms spent 2.1–2.9× NOEVO's tokens with nothing accepted | this cost comes from empirical replay, not modelling; static rejection can only reduce it when candidates are actually invalid, which did not happen in the smoke runs |
| **Slower progress per step** | E2-seq R3: DSL-C deployed 10 of 21 steps and RULES 6, against 15–16 for the unchecked arms; repair rounds add calls | the unchecked arms' extra deployments were all defective, so the progress they show is not usable progress |
| **Learnability of the languages** | every arm failed the one construct with no example in the starting harness (memory-backed context source), in every seed (5.8) | a one-page example reference in the prompt removed this failure (F24); the reference must be maintained with the languages |
| **Stall under strict checking** | a checked arm that cannot get a migration past the verifier keeps an outdated harness, which stale-reads after the shift (5.8 R1; 5.9 qwen3-coder:30b strict: up to 14/15 checked final harnesses) | safety without progress is not safe when the environment moves; the stall is largest when the editor's answers are rejected for format |
| **Format sensitivity** | qwen3-coder:30b returned 164 unfenced DSL answers; a strict parser rejected them all (D19) | checked arms depend on a parser that accepts what the model actually writes; leniency must be uniform across arms |
| **Limited guarantee** | a PASS certifies the declared structure, not task success (F6); the behavioural check is bounded and can return UNKNOWN | static checks must stay paired with empirical replay; they cannot replace it |

Wall-clock times of replays are not comparable across arms within a cohort. The first arm fills the shared response cache and later arms reuse it (deviation D10). Token and call counts are the comparable cost measures.

### 7.4 Net assessment at this stage

- **The mechanism works as designed and is cheap to run.** Faults are caught statically within milliseconds, changes stay consistent across views, and migration works. It costs about 3,600 lines of up-front code and a per-failure-class rule-authoring effort.
- **The sequence benefit now holds at scale (5.9).** Over 1,050 LLM-written edit steps, three intent orders and two editors, verifier-checked DSL editing kept harnesses valid. With `qwen3.8:27b` it ended every trajectory valid with 5.7 of 7 intents, while unchecked editing ended none valid. The runtime evidence agrees on deadlocks but shows that checked arms which stall keep stale reads, so delta acceptance needs a way to force migrations through.
- **The benefit shows most clearly in sequences of harness changes.** In E2-seq, unchecked LLM editing deployed a defective harness at every step it deployed, and defects compounded along the chain. Checked editing deployed fewer edits, but every one of them was valid and runtime-clean, and it reached as many intents. This is the clearest benefit observed so far, and it appears exactly where the approach was meant to help: repeated evolution under environment change.
- **The benefit on task quality is not yet demonstrated.** In the fixture, modelling improved process integrity (no stale reads or incompatible writes) without improving the score. On SWE-CI the 7B model left nothing to select, and the 30B model moved only one task.
- **The decisive open question** is whether the integrity benefit becomes a score benefit under real environment shifts with a capable model. A second question is whether real LLM-written harness edits are invalid often enough for early rejection to save meaningful replay cost. E1, E2 and E4 are designed to answer both.

---

## 8. Next steps, future experiments and expected results

### 8.1 Immediate next steps (in order)

Status: the floor effect is partly escaped (5.7), and the sequential-editing study is done at RQ1 scale (5.8, 5.9).

1. **E2-seq v4: done (5.9).** Second editor, chains B and C, language reference, TYPED arm, 5 seeds with seed-dependent ordering, 1,050 edit steps, paired trajectory bootstrap. Follow-ups:
   - DONE: a third editor from a different model family (`devstral:24b`, 5.9 item 9). Still open: a chain where the shift steps require the migration (to measure the stall cost of F26 directly);
   - DONE: a fixture path that exercises RegressionCheck with a live memory (live-regression probe, 5.9 item 8);
   - DONE: explicit RegressionAwareValidation request with `qwen3.8:27b` (D23b), reported as a separate run (5.9 item 10);
   - mutation-generated harness families (E3), to address the single-family limit.
2. **Run the S7 sequence profile on SWE-CI.** Horizon 12, staged shifts (report v2 at epoch 5, tool v2 at epoch 9), on marshmallow and the tasks where FIXED moved. This joins E2-seq's editing result with task outcomes: does a harness that stays valid through a chain of shifts keep its maintenance quality, while an invalid one loses it?
3. **Widen the task pool.** 11 tasks have exact parity; aim for ≥ 15 across ≥ 8 repositories before the pilot.
4. **FREE arm: done** (D22), run in the pilot (5.11).
5. **Literature search: done** (1,734 unique records, 32 shortlisted; paper Section 8). Remaining: a second screener with an agreement measure, and full-text reading of the closest works (GENE, CoEvolve, VeRO, RePAIR, AHE).
6. **Freeze the protocol** (`mdahe freeze`) after the pilot and before the confirmatory runs. Pilot DONE (5.11): `mdahe plan --from-pilot` uses 1111 − 0000, which had no variance, so size from the contrasts in 5.11 item 8 instead. Before freezing: port incumbent-relative acceptance (D15) into the SWE-CI controller and fix the replay tie-break for rollback (user decision; new code hash, new run directory).

### 8.2 Planned experiments

| ID | Experiment | Design | Scale (planned) | RQ |
|---|---|---|---|---|
| E1 | Pilot | 9 arms (NOEVO, FIXED, 0000, TYPED, 1111, four single-view masks) × S0, S5 × 2 seeds, horizon 8 | ~15 tasks → ~540 trajectories | variance for sample size |
| E2 | Controlled-edit study | **done**: E2-seq R1–R3 (5.8) and v4 (5.9): 3 chains, 5 arms, 5 seeds, 2 editor models, language reference in every prompt | 1,050 edit steps (v4) plus a lenient-parsing sensitivity rerun | RQ1 |
| E3 | Mutation study | ≥ 100 mutants of H0–H4 generated by mutation operators, not hand-written; detection by mask | structural, no model calls | RQ1, RQ4 |
| E4 | Confirmatory | NOEVO, FIXED, 0000, TYPED, 1111 × S0, S5 × 5 seeds, horizon 20, 5 boundaries | sample size from E1 | RQ2, RQ3 |
| E5 | Explanatory shifts | S1, S2, S3, S4, S6 and a sham change | subset of E4 tasks | RQ2 |
| E6 | View factorial | all 16 masks on the confirmatory task set | 16 × tasks × 3 seeds | RQ4 |
| E7 | Transfer | the evolved harness and the evolution rules, moved to held-out tasks and a second model | held-out split | RQ2, RQ4 |
| E8 | Verification scaling | synthetic harnesses of 10²–10⁴ objects; incremental vs full verification, disagreement and UNKNOWN rates | synthetic | RQ3 |

### 8.3 Expected results (hypotheses, to be confirmed or refuted)

These hypotheses come from the mechanisms observed in the fixture and smoke runs. They are predictions, not findings.

| Hypothesis | Expected result | Basis | Would be refuted if |
|---|---|---|---|
| H-RQ1a | Checked rule application implements multi-view intents correctly more often than direct text editing; the gap grows with the number of views an intent touches | composites touch up to 3 views; partial edits produce stale bindings, unbound variables or deadlocks that the verifier catches | direct text editing with conventional checks reaches similar correctness on 3-view intents |
| H-RQ1b | Typed operations (TYPED) capture most of the safety benefit of rules, but with more invalid intermediate candidates | TYPED uses the same verifier without the library's preconditions | **Partly supported in E2-seq v4 (5.9):** TYPED introduced no faults and reached 70% correct-and-valid with qwen3.8:27b (RULES 71%), at 2.5× RULES' tokens; with qwen3-coder:30b it deployed more than RULES (67 vs 17) |
| H-RQ2a | In S0, 1111 − 0000 is close to zero in EvoScore | fixture S0: identical sequences and scores | 1111 clearly beats 0000 in S0 |
| H-RQ2b | In S5, 1111 − 0000 is positive, mainly through fewer stale reads and incompatible writes; the EvoScore gain may be small | fixture S1: same score, but 6 stale reads and 3 incompatible writes vs 0 | stale reads and incompatible writes are equal across arms under S5 |
| H-RQ2c | FIXED is a strong baseline in S0 and weaker in S5, so 0000 − FIXED is ≤ 0 in S0 and ≥ 0 in S5 | fixture: FIXED scored highest in S0; static policies cannot migrate | FIXED dominates in S5 too |
| H-RQ3 | Static rejection saves replay cost: each statically rejected candidate avoids roughly 2 epochs × (model calls + test runs); evolution overhead stays large when few candidates are accepted | smoke: evolving arms spent 2.1–2.9× NOEVO's tokens with no acceptances | static rejections are rare in practice, so checks add cost without savings |
| H-RQ4 | Information (I) and Capability (C) carry most of the benefit; Behaviour (B) adds value mainly together with Capability and Operations (B×C×O interaction) | 1024-mask marginals: C +1.84, X +0.78, K +0.75; behavioural model check needs B, C and O | single-view masks match 1111 |
| H-seq1 | With more chains and a second editor model, checked arms keep 0 introduced verifier failures, while unchecked arms keep failing at most deployments | E2-seq R2/R3: 0 of 34 vs 63 of 63 | **Supported (5.9), with three editors from two families:** 0 edit-introduced faults in checked arms; unchecked deployments faulty in 60–94% of steps |
| H-seq2 | With a language reference in the prompt, DSL-C's correct-and-valid steps per chain rise above RULES' and approach PY's raw deployment count | E2-seq: DSL-C 10, RULES 6, PY 15 deployments (none valid); the step-1 failures were learnability failures | **Supported for qwen3.8:27b (5.9):** DSL-C 86 vs RULES 75 correct and valid; 86 deployments vs PY 105. For qwen3-coder:30b, only with lenient parsing (64 vs 15) |
| H-seq3 | On SWE-CI with staged shifts (S7), 1111 keeps its post-shift pass count, while 0000 loses tests after the second shift | E2-seq runtime probe: stale reads only in harnesses that FAIL the verifier; S7 (5.10), 11 tasks × 2 seeds: 1111 migrated in 22/22 and removed stale reads, yet EvoScore did not differ from 0000 (+0.012 [−0.034, +0.070]); FIXED beat 1111 by +0.215 | no pass-count difference after the shifts |
| H-meth | Without a shared response cache, arm differences on local models are dominated by serving noise | observed in cohort 2 | repeated identical requests return identical completions on other servers |

Some threats could reverse the central conclusion:

- the fixture-based expectations may not carry over to real repositories;
- small models may stay at the floor even with evolution;
- a strong FIXED baseline (favoured by D7) may leave no room for any evolving arm.

The report will state these outcomes if they occur.

---

## 9. Reproducing what is reported here

```bash
.venv/bin/python -m pytest -q                              # 103 tests
.venv/bin/python -m mdahe check --all-models --all-rules   # H0 PASS, 36 primitive / 11 composite rules
.venv/bin/python -m mdahe matrix --views 4 --verify-all    # Section 5.4, 16 masks
.venv/bin/python -m mdahe matrix --components 10 --verify-all
.venv/bin/python -m mdahe demo --case regression-memory    # Section 5.5 (fixture)
.venv/bin/python -m mdahe benchmark inventory              # parity status per task
.venv/bin/python -m mdahe run --profile smoke              # Section 5.6 (new cohort per code hash)
.venv/bin/python -m mdahe seqedit --model qwen3-coder:30b --seeds 3 --temperature 0.3   # Section 5.8 (new run dir)
.venv/bin/python -m mdahe.analysis.seqedit_report          # cross-run E2-seq table
.venv/bin/python -m mdahe.analysis.seqedit_runtime_probe artifacts/runs/<run>   # runtime probe (fixture)
.venv/bin/python -m mdahe seqedit --model qwen3.8:27b --seeds 5 --temperature 0.3 --chains A B C   # Section 5.9
.venv/bin/python -m mdahe seqedit ... --reuse-cache artifacts/runs/<run>/llm_cache                 # lenient rerun (D19)
.venv/bin/python -m mdahe.analysis.seqedit_v4 artifacts/runs/<run> ...                             # 5.9 tables and bootstrap
.venv/bin/python -m mdahe.analysis.seqedit_fault_probe artifacts/runs/<run>                        # fault injection (fixture)
make -C paper draft                                        # EMSE manuscript draft from the same records
```

### Closest prior work found by the literature search (20 December 2026)

The search (Scopus and IEEE Xplore, 1,734 unique records) found five systems that, like this study, evolve a coding agent's harness over time:

- **AHE** (Lin et al. 2026) evolves harnesses from execution observations.
- **GENE** (Bin et al. 2026) uses an LLM judge before each edit and regression evidence afterwards.
- **VeRO** (Ursekar et al. 2026) provides versioned snapshots and budgeted evaluation for harness optimisation.
- **RePAIR** (Cheng et al. 2027) rolls back individual edits during harness optimisation (title only; no abstract available).
- **CoEvolve** (Peng et al. 2026) maintains an industrial harness with an LLM agent, an independent verifier and experts.

All five represent the harness as code or text and validate changes by review, judging or execution. None checks cross-component consistency statically on a typed model. None compares representations of the same changes under a controlled sequence of environment shifts. These are the two gaps this study fills. Related MDE work (Ismail et al. 2026; Dao 2026) uses the same check-and-repair loop for LLM-generated models that our DSL-C arm uses for harness edits.

## References (verified against arXiv or publisher pages on 2026-12-19)

- Chen J, Xu X, Wei H, Chen C, Zhao B (2026) SWE-CI: Evaluating agent capabilities in maintaining codebases via continuous integration. arXiv:2603.03823
- Lin J, Liu S, Pan C, et al. (2026) Agentic Harness Engineering: Observability-driven automatic evolution of coding-agent harnesses. arXiv:2604.25850
- Xia CS, Wang Z, Yang Y, Wei Y, Zhang L (2025) Live-SWE-agent: Can software engineering agents self-evolve on the fly? arXiv:2511.13646
- Jimenez CE, Yang J, Wettig A, et al. (2024) SWE-bench: Can language models resolve real-world GitHub issues? ICLR
- Yang J, Jimenez CE, Wettig A, et al. (2024) SWE-agent: Agent-computer interfaces enable automated software engineering. NeurIPS
- Khattab O, Singhvi A, Maheshwari P, et al. (2024) DSPy: Compiling declarative language model calls into self-improving pipelines. ICLR
- Hu S, Lu C, Clune J (2025) Automated design of agentic systems. ICLR
- Zhang J, Xiang J, et al. (2025) AFlow: Automating agentic workflow generation. ICLR
- Zhang J, Hu S, Lu C, Lange R, Clune J (2025) Darwin Gödel Machine: Open-ended evolution of self-improving agents. arXiv:2505.22954
- Arendt T, Biermann E, Jurack S, Krause C, Taentzer G (2010) Henshin: Advanced concepts and tools for in-place EMF model transformations. MODELS 2010, LNCS, pp 121–135. doi:10.1007/978-3-642-16145-2_9
