# Study 2 — Model-Driven AI Harness Engineering

## Master implementation prompt for a coding agent

You are responsible for implementing, testing, running and analysing a reproducible empirical software engineering study. Work in the supplied repository. Deliver functioning software, formal artefacts, experiment records and a research report. Continue through execution and analysis when resources permit. A plan, diagrams, generated tables without observations, and mocked demonstrations alone are insufficient.

Use **SWE-CI** as the sole primary benchmark. The central problem is maintaining the agent software that governs repeated maintenance work. Distinguish changes to the target repository, changes to execution state, and persistent changes to the agent's own harness. Keep the underlying LLM weights, evaluator and external limits fixed within every paired comparison. Use a single evolving programmer harness. The architect is a fixed benchmark service. The change proposer is a frozen algorithm or frozen LLM service. Do not implement creator evolution, recursive optimization or training.

Work sequentially through the numbered stages. At every stage record commands, changed files, tests, current evidence, decisions and remaining blockers in STUDY_STATUS.md. On restart inspect this ledger and validate artefact hashes before resuming. Preserve unrelated changes. Use a dedicated module if the repository already contains a different study. Never push, publish, expose secrets, invent observations or overwrite previous runs. Use available authorized local models and cluster allocations. Respect existing account limits and site rules. Never infer an unlimited paid API or compute budget. If real execution is blocked, finish all independent tests and analyses, save the exact failed command and a working resume command, mark the affected experiment BLOCKED, and state which conclusions remain unavailable.

## 1. Define the questions before writing the optimizer

Write docs/protocol.md and a machine-readable study.yaml. For every question map the estimand to its arms, data split, unit, metrics, direction, exclusion rules, analysis and generated figure. Keep the following questions even if the results contradict the approach.

**RQ1 — Which harness changes can be expressed and checked reliably across multiple components?** Given identical change requests, compare direct edits, typed edits and checked transformations. Measure correctly implemented changes per assigned request, including rejected and failed requests. Separately measure valid edits rejected, faulty edits deployed, supported edit categories, and changes requiring custom code. Establish correctness with independent tests. Show at least one complete change trace and one counterexample where the approach fails or cannot guarantee the desired property.

**RQ2 — When does persistent evolution help a maintenance agent recover from change, and how much additional benefit comes from MDE?** Estimate direct evolution minus strong fixed adaptation, then full MDE minus direct evolution. Primary outcome is the paired difference in SWE-CI EvoScore over the full episode. Estimate each contrast separately for stable and shifted conditions and its change between those conditions. Secondary outcomes include resolved tasks, regressions, recovery and retained performance on fresh tasks. If no fixed arm fails a meaningful service target, describe comparative performance without claiming necessity.

**RQ3 — Does model-driven evolution reduce the resources needed to achieve comparable maintenance quality?** Compare total measured GPU time to reach a predefined quality target, application throughput, tokens, cost of failed proposals, verification overhead and repeated use of rules. Count non-attainment and censoring. Compare quality at equal resources and resources at comparable quality. A cheap arm that never reaches the target cannot win on speed. Include the one-time construction and maintenance cost of the framework.

**RQ4 — Which modelling views justify their cost, individually and together?** Estimate all four marginal effects and the behaviour × information and capability × operations interactions. Select the least expensive subset meeting a prespecified quality margin and safety criteria on validation data, then evaluate it once on held-out repositories. Test whether results persist across models and unfamiliar change combinations.

Primary hypotheses are directional expectations to challenge. Full MDE may help with coordinated changes and lose on simple edits. Test both. Write a falsification condition and a negative control per question. Predeclare primary contrasts, a practical effect size and noninferiority margins using development data and stakeholder requirements. For planning only use 0.02 absolute EvoScore as a sensitivity point, with 0.01 and 0.05 alternatives. Do not imply these values are validated thresholds. Freeze the protocol, code, rules, seeds, eligible IDs and analysis hash before confirmatory runs. Record deviations in an append-only file. Call this an internal freeze unless publicly preregistered.

## 2. Inspect and reproduce the upstream benchmark first

Use the following source anchors. Verify the commit, license, package layout, dependency versions and data availability before adapting anything.

- Repository https://github.com/SKYLENAGE-AI/SWE-CI
- Source revision b2a0620f0168a5a89681be7919a98d9a49ab22af
- Paper https://arxiv.org/abs/2603.03823
- Dataset https://huggingface.co/datasets/skylenage-ai/SWE-CI
- Inspect config.toml, src/swe_ci/{download,evaluate,summarize}.py and src/swe_ci/benchmark/{initialize,run,summarize}.py. Trace imports into agent calls, prompts, containers, test handling, nonpassed generation, iteration records and early stopping. Record exact dataset revision and image digests. If the specified revision is unavailable, document the discrepancy and keep substitute runs separate.

Use Python 3.11 for the upstream environment. Keep a clean pinned checkout and implement a separate adapter or reviewable patch. Upstream entry points from the checkout include these commands. Use an isolated local config with secrets kept out of logs and version control.

~~~bash
PYTHONPATH=src python -m swe_ci.download --splitting default
PYTHONPATH=src python -m swe_ci.evaluate --config_file study_native.toml
PYTHONPATH=src python -m swe_ci.summarize --experiment_name native_control --splitting default
~~~

Verify the config path and experiment name match before running. The README estimates roughly 50 GB for dataset storage alone. Check free space for unpacked environments, per-worker copies, test reports and checkpoints. Use Linux and Docker where allowed. On SLURM use a permitted container runtime. Apptainer requires an explicit backend adapter and parity tests for filesystem isolation, environment and evaluation. Never claim native equivalence if parity fails. Pin dependencies, CLI versions and model revisions. Provide a deterministic fixture backend that works offline.

Produce an inventory of all available tasks (upstream describes 100 commit pairs), repositories, commit ancestry, duplicate instances, base and target pass counts, tests, build failures, flakiness, runtime and resource estimates. Repeat base and reference tests on development examples. Quarantine demonstrably broken tasks by arm-blind criteria. Publish the full denominator and failure reasons. Never exclude a task because an agent performed poorly.

Implement two distinct tracks.

1. Native reference. Run the unmodified upstream agent on a declared subset with the upstream scorer. Record role settings, CLI, tdd/rdd mode and actual iteration limit. Use this as an external calibration. If unavailable, mark it unavailable.
2. Controlled study. Preserve the same task snapshots and test semantics. Interpose the study runtime at the programmer call. Fix architect model, prompt, tools, decoding, visibility, retry limits and mode across arms. Cache architect responses only for identical visible inputs and settings. Different histories may legitimately lead to different requirements. Add a matched-checkpoint experiment with identical starting repository, report and architect output for all treatments. Never inject a future requirement from a different trajectory. Label all modified results “SWE-CI adapted”.

Verify upstream metrics against benchmark/summarize.py metrics_func. It clips pass counts to [0,target], pads early completion with the last count or initial count, and truncates to the horizon. Above baseline divide improvement by target minus initial. Below baseline divide by initial. At baseline assign zero. Follow the function's boundary cases. Average per epoch. Resolved means the target was reached at any point including the initial state. Zero_reg. detects any drop in total passes. ZRR requires both resolution and zero drops. Add per-test regressions because totals can hide lost tests. For initial 4, target 8, observed [6,5,8] and horizon 4, expect [0.5,0.25,1,1], EvoScore 0.6875, Resolved 1, Zero_reg. 0, ZRR 0. Also test an empty sequence, target equal to initial, zero initial, a drop below baseline and over-target counts. Compare against upstream on randomized arrays. Distinguish valid early termination from incomplete infrastructure runs.

## 3. Build the research software

Use existing conventions where feasible. Otherwise provide a Python package named mdahe, typed interfaces, a locked environment, pytest, property-based tests, structured JSONL records, Parquet exports and a CLI. Use EMF Ecore or PyEcore for machine-readable metamodels. Provide an actual executable constraint checker. If using a custom OCL subset, specify exactly what it accepts, reject unsupported expressions and cross-check examples against a reference evaluator. Do not label Python predicates as executed OCL.

Required areas and responsibilities

| Path | Contents |
|---|---|
| docs/ | Protocol, formal semantics, language comparison, running example, limitations |
| metamodel/ | .ecore packages, namespace versions, constraints, valid and invalid XMI examples |
| languages/ | Versioned grammar, type system, parser, formatter and semantics for each view |
| src/mdahe/ | Runtime, bridges, baseline implementations, proposer, search, verification, metrics |
| rules/ | Machine-readable primitive and composite rules, guards, effects, migrations |
| adapters/ | Upstream integration, fixture engine, model providers, isolated tool execution |
| experiments/ | Split manifests, factorial matrix, interventions, budgets and frozen analysis plan |
| tests/ | Unit, property, mutation, differential, integration and end-to-end tests |
| hpc/ | SLURM job arrays, model service, resource probes, resume and aggregation scripts |
| analysis/ | Reproducible tables, plots, uncertainty estimates, report generation |
| artifacts/ | Immutable per-run records, hashes, provenance and completion audit |

Create a thin vertical slice first. A small offline repository must exhibit a maintenance failure, a typed proposal, a checked rewrite, execution of the changed policy on a new episode, a rejected invalid proposal and rollback. Run one real SWE-CI development case as soon as the integration works. Keep fixture measurements out of benchmark tables.

## 4. Specify the formal model and machine-checkable metamodel

Use a fixed metamodel MM and a versioned harness H = (W,C,R,P,X,K,U,D,B,G). Define four linked views with stable global IDs. Include a metamodel diagram generated from Ecore. Describe containment, cardinalities, cross-references, identity, version compatibility, serialization, typing and defaults for every class. A reference to a deleted or incompatible object must fail validation.

| Group | Minimum model elements | Example required checks |
|---|---|---|
| B, behaviour | W states, events, transitions, entry, exits, errors, bounded retries, forks and joins. R observable strategy subgraphs. D guards, decision rows, priorities and defaults | Every required outcome covered. No uncontrolled cycle. Every reachable required input available. Join semantics explicit. |
| I, information | P role, template variables, response schema and version. X authorized sources, filters, ranking, assembly, truncation and token limits. K stores, scope, read/write, keys, provenance, expiry and migration | No stale or out-of-scope reads. Required fields bound. Deterministic ordering. Budgeted context. |
| C, capability | C operation signatures, typed ports, pre/postconditions, effects and implementations. U tool protocol, adapter, versions, failure types, timeouts and permissions | Provider compatible with caller. Failure path handled. Effects declared. |
| O, operations | B allocation and cost counters. G authorization, approvals, audit, monitoring and immutable constraints | Nonnegative resources. External ceilings respected. Mandatory gates dominate effects. No permission expansion. |

Use view bits BICO in experiment IDs and qualified names such as Behaviour and ResourceBudget in code to avoid symbol ambiguity. Include an immutable host policy outside H. Give it precedence over every editable rule. External checks, test integrity, maximum spend and environment isolation apply to all arms.

Define runtime state s = (control, typed values, memory contents, remaining resources, environment, trace). Specify a small-step event semantics with explicit preconditions, successor state, observation, costs and failure result for each transition. Define a stochastic kernel for model/tool responses and a deterministic replay semantics for supplied responses. Specify ordering for concurrent results, atomic updates and timeouts. Give at least one inference rule for model invocation, tool invocation, memory update, branch, budget exhaustion, commit and rollback. Define strategy solely by observable actions and records.

Runtime adaptation maps (H,s) to (H,s'). Persisting a measurement changes memory contents. Changing retention, selection or write rules creates H'. Version the editable policy separately from repository commits and data snapshots. Prevent executable instructions hidden in writable data from bypassing the frozen-policy control. Record all three hashes.

Formalize candidate generation as a partial transformation on a graph space that includes invalid candidates. Define Valid(H) = Conforms(H,MM) AND static invariants AND protected-policy integrity. Separate precondition failure, invalid result, valid but ineffective change, empirical acceptance and subsequent rollback. State every assumption required for soundness. A schema cannot establish truth, and bounded model checking cannot prove arbitrary LLM behaviour.

## 5. Select and implement the DSLs

Build a comparison table with primary references, exact versions, formal coverage, missing semantics, binding to Ecore, supported operators, executable examples, unsupported constructs and analysis cost. Verify bibliographic details from primary publications before citing. Use existing formal foundations and small executable profiles. Do not claim the combined language is an existing standard.

| Concern | Starting point | Candidate comparison |
|---|---|---|
| W,R | W3C SCXML execution algorithm, https://www.w3.org/TR/scxml/ | Workflow nets for parallel control |
| D | OMG DMN 1.5, https://www.omg.org/spec/DMN/1.5 | Finite guarded transitions |
| P | LMQL, https://arxiv.org/abs/2212.06094 and JSON Schema 2020-12 | Typed templates with output validators |
| X,K | Stratified Datalog, Abiteboul, Hull and Vianu, Foundations of Databases | Relational views with explicit updates |
| C,U | de Alfaro and Henzinger, Interface Automata, https://doi.org/10.1145/503209.503226 and OMG OCL 2.4 | Schema-only contracts |
| B | Bounded resource counters plus PRISM reward analysis where probabilities are justified, https://www.prismmodelchecker.org/manual/ThePRISMLanguage/CostsAndRewards | Deterministic resource accounting |
| G | Cedar authorization, https://docs.cedarpolicy.com/ and a finite-state monitor for temporal obligations | Allowlist plus an explicit monitor |
| M2M | Typed double-pushout graph rewriting, Ehrig et al., https://doi.org/10.1007/3-540-31188-2 | Direct typed editing and validation |

Select each profile using development cases only. For each candidate encode at least two representative edits and one difficult counterexample. Compare coverage without opaque code, semantic faithfulness, cost to implement, runtime cost, verification support and diagnostic quality. Record unsupported edits. A paper reference alone is insufficient to establish suitability. Implement selected profiles end to end. An alternative can be a reference prototype with a documented scope.

For each selected DSL deliver abstract syntax, EBNF or equivalent concrete grammar, name resolution, typing judgments, operational or denotational semantics, deterministic serialization and a parser-to-model compiler. Provide a valid example, a rejected example, a semantics test and a round-trip test. Implement a common typed intermediate representation with explicit conversions at view boundaries. Test behaviour against an independent interpreter or hand-derived traces.

Restrict SCXML to finite control with bounded events and no arbitrary scripts. Restrict decision tables to defined domains and explicit unknowns. Compute stratified facts to a fixed point, enforce scope before ranking, then use deterministic tie breaking and tokenizer-aware truncation. Define memory insert, replace, expiry, deduplication and schema migration rules separately. Define tool protocol compatibility and input/output variance. A reward model estimates cost. The host must enforce hard limits independently.

## 6. Implement real model-to-model transformations

Represent each typed rule with a left graph L, preserved interface J and right graph R, with injective maps J→L and J→R. Define typed matches, negative application conditions, dangling and identification checks, deletion, creation and preserved identities. Implement and test the corresponding graph construction or delegate to a pinned engine. Distinguish formal graph rewriting from unconstrained code generation. Model-to-code generation is a separate compilation step.

Every rule needs an ID, version, parameters, motivating observation, read and write sets, match predicate, precondition, postcondition, frame condition, affected views, cost estimate, migration, inverse or snapshot recovery, and independent behavioural tests. Check conflicts for overlapping edits and order-sensitive examples. Apply composites transactionally. Incomplete intermediate models must never become runnable.

Implement at least these primitive operators.

| Dimension | Operators |
|---|---|
| W | InsertState, ReplaceEdge, AddBoundedRetry |
| R | IntroducePlanReview, ChangeCandidateSelection |
| D | SplitDecision, AddUnknownOutcome |
| P | BindRequiredEvidence, ChangeOutputSchema |
| X | AddSource, ChangeRanking, ReserveContext |
| K | IntroduceFailureStore, ChangeRetention, MigrateScope |
| C | AddCapability, RebindCapability |
| U | ReplaceAdapter, AddTimeoutOutcome |
| B | ReallocateBudget, ReserveValidationCost |
| G | RequireValidation, RestrictWriteScope |

Implement composites for regression-aware validation, context compression with evidence preservation, report-schema migration, replacement of an obsolete test tool and safe recovery on budget exhaustion. Allow mixed configurations to realize the same intended change through model rules for enabled views and ordinary edits for disabled views. Commit or reject the whole change across both representations.

### Required running example

An agent repeatedly fixes the latest failing test while breaking a previously passing test. Its long report displaces earlier evidence. H0 selects the latest failures and submits after a targeted check. H1 adds a scoped record of previously passed test IDs and selects newly lost IDs for context. H2 adds an explicit regression check, a bounded recovery edge and a reserved validation budget. H3 handles a report schema revision and migrates existing records. Use only visible development tests. Keep a distinct hidden test set for independent scoring.

Implement this example as a deterministic fixture plus an independently identified real case when supported by data. Include before/after DSL files, XMI, rule matches, traces, verification results and version diffs. Introduce an invalid change binding an obsolete field. Show rejection before a model call. Introduce a valid but counterproductive change and demonstrate empirical rejection or rollback. Never fabricate a real failure to fit this example.

## 7. Verify edits and measure the verifier independently

Implement checks for conformance, port compatibility, reachability, decision overlap and coverage, definite input availability by intersection at merges, stale evidence, tool protocol compatibility, governed effects and budgets. Check cycles with a bounded counter or decreasing measure. Check for reachable deadlocks and terminal paths that bypass required validation. Include unknown tool outputs, unavailable providers and empty memory.

Document the finite abstraction and its bounds. Use an explicit-state checker, SAT/SMT or equivalent. Return PASS, FAIL with a replayable witness, or UNKNOWN with reason. Fail closed for mandatory checks. Record unknown rates, spurious witnesses and timeouts. Include a conditional proof sketch of typing preservation for one primitive, resource monotonicity under debits and preservation of host restrictions under composition. Document where only dynamic monitoring is possible.

Maintain the dependency graph and implement incremental validation. Compare it to full validation on every pilot candidate and a prespecified audit sample thereafter. On disagreement fall back to full validation, preserve the counterexample and invalidate affected cached verdicts. Test cache keys with code, model, constraints, binding and rule changes.

Construct an independent mutation suite. Include good edits and defective edits with missing guards, type mismatches, invalid field migrations, stale reads, skipped validation, budget overspend, unresolved joins and unauthorized outputs. Cross single-view versus multi-view edits with fault types. Assess semantic reachability separately. Use executable witness tests written independently of the detector. Label equivalent or ambiguous cases. Compare ordinary tests, local-only checks, full analysis and incremental analysis on the same candidates. Record confusion matrices, detection time and LLM calls avoided. Count saved compute only when measured against a paired evaluation or clearly label estimates.

## 8. Implement the evolution controller

Put the reusable policy outside the mutable target checkout. Initialize every matched trial with a semantically identical H0, same tools, same visible examples and same empty or explicitly seeded data state. Check parity with deterministic transcripts before enabling edits.

For a SWE-CI task, one epoch is an upstream architect/programmer/test iteration. One trajectory is the complete sequence of epochs. At an adaptation boundary, code changes already earned remain in the target repository. Harness changes persist into subsequent epochs. A change cannot earn credit retroactively. Do not reset the repository after a bad score except where explicitly part of a matched replay. Count repository-level failures even when a harness rollback succeeds.

Implement the following algorithm with explicit state transitions.

~~~text
initialize pinned host, repository, H0, memory, budget and run manifest
for each epoch allowed by upstream termination rules
    expose only permitted inputs and the current public tool contract
    run fixed architect and current programmer harness
    evaluate using the independent benchmark service and record the outcome
    archive repository snapshot and harness version separately
    if done or no further boundary is available, stop
    if a scheduled boundary is reached
        construct evidence from already visible events
        for each proposal slot while budget remains
            propose an intent and representation-specific edits
            check host restrictions and the checks available to this arm
            sandbox valid candidates on matched development replays
            charge proposal, checking, migration and replay costs
        compare eligible candidates with incumbent on the same visible replays
        commit winning version plus compatible memory atomically or retain incumbent
        log parent, rule or code diff, score, alternatives and rejection reasons
finalize all records and score once using the independent service
~~~

Separate the public development signal from final scoring. Never reveal target code, hidden tests, reference solutions, future events or held-out aggregate scores to the agent, proposer or acceptance mechanism. Audit the upstream mode for test visibility. Keep native public feedback as designed. If reference test outcomes are part of that feedback, identify them as visible. Add independently curated hidden checks or a disjoint future-task evaluation for generalization. Do not claim native visible tests are hidden. Run evaluations on a fresh protected test tree. Prevent test deletion, changed collection and skipped tests from inflating scores. Record model-request provenance without collecting private reasoning.

Use the same proposal model, feedback categories, selection algorithm, starting tools and candidate opportunity limits for direct and checked evolution. Provide direct editors the same intended operation descriptions and ordinary documentation. Allow syntax-specific prompts of comparable information content. Count all prompt and feedback tokens. Separate two experiments.

- Controlled intent. Supply the identical edit specification and starting state to every edit-capable arm. This isolates change implementation and verification.
- Discovery. All arms receive equivalent past evidence. A fixed proposer selects changes without ground-truth hints. This measures end-to-end usefulness. Match attempt limits and provide an additional equal-compute analysis.

Default development schedule for a 20-epoch adapted episode is an opportunity after epochs 4, 8, 12 and 16, with up to two proposals per opportunity. Include a no-change option. Freeze defaults after the pilot. Define visible replay utility as the fraction of required obligations met, with no newly violated mandatory host or regression conditions. Use pooled public replay cases and identical model seeds. Prefer higher utility, then lower measured cost, then incumbent on a tie. Keep external ceilings invariant. Log empty replay pools and retain the incumbent if no evidence justifies a change. Score early completion as specified upstream. Report opportunity counts including zero. Do not restrict effectiveness comparisons to runs that survived long enough to evolve.

## 9. Baselines and combinations

Implement all of these comparators. Ordinary approaches must be competent and retain access to equivalent functional building blocks.

| ID | Method | Purpose |
|---|---|---|
| NATIVE | Pinned upstream CLI | Calibration only |
| FREE | LLM chooses evidence, notes, tools, retry and stopping inside the common host | Discretionary runtime baseline |
| FIXED | Tuned static policy with typed tools, validation, retrieval, scoped memory, bounded retry and dynamic switching | Strong adaptation baseline |
| 0000 | Direct evolution through reviewable Python or configuration edits with tests, types and lint | Conventional evolution |
| TYPED | Same typed representation and full checker as 1111, direct typed edits without reusable rewrites | Isolate rewrite contribution |
| 1111 | Checked M2M in all four views | Full approach |
| EXPERT | Independently authored conventional changes on a development subset | Optional human reference only when genuine author effort is recorded |

Add a frozen copy of the best evolved development harness on fresh tasks to distinguish improved initial design from continued evolution. Include a prompt-only evolution baseline. Add a trace-triggered policy baseline inspired by TransHarness (https://github.com/hustvl/TransHarness) if feasible. Describe differences from the original. Never present a reimplementation as the published system without parity evidence.

The factorial order is Behaviour, Information, Capability, Operations. A one means the view uses the selected DSL, checked M2M and view-specific analysis. A zero means that the same capability is maintained through direct editable code/configuration and conventional tests. A zero never removes memory, tools, safety, budget or access to evidence. The common host handles isolation and limits. Only apply cross-view static checks where both endpoints have appropriate semantics. Validate all bridges dynamically. Record unsupported claims and verification coverage. Prevent the direct arm from calling the M2M engine indirectly.

Enumerate every bit string with product([0,1], repeat=4). The unique cells are

~~~text
0000 0001 0010 0011
0100 0101 0110 0111
1000 1001 1010 1011
1100 1101 1110 1111
~~~

Run every cell under the same matched schedule. Reuse identical 0000 and 1111 records across analyses only when the full manifest matches. Test all 16 cells compile, start, evolve, migrate, roll back and recover in the fixture suite. Add targeted splits of context versus memory, verification versus rewriting, and local versus global checks. Report the 16-cell effects as grouped effects.

Additionally implement a ten-bit mode in W,C,R,P,X,K,U,D,B,G order. Enumerate all 1,024 masks and run offline structural, bridge and replay smoke tests for each. Validate the mapping from four-bit masks to ten-bit masks. Provide a separately costed exhaustive live mode for all 1,024 masks, streaming jobs in bounded batches. Run that extension when authorized resources fit. Otherwise report exact coverage and remaining cost separately. Never equate structural smoke tests with live evidence. Prioritize the complete 16-cell real study over partial ten-bit live sweeps.

## 10. Design the treatment streams

A benchmark code change alone does not establish a change to the harness environment. Construct paired original and modified streams on the same SWE-CI tasks. Label each intervention as experimentally introduced. It is not part of the native benchmark. Preserve task meaning and final scoring across matched conditions.

| Condition | Reproducible intervention | Independent checks |
|---|---|---|
| S0 stable | Same interfaces and context convention throughout | Normal task progress and unnecessary edits |
| S1 report evolution | Replace flat public failure fields with a documented versioned nested schema, with a lossless mapping | Same test identities and evidence recoverable, old field references detected |
| S2 context pressure | Reorder and expand visible logs with real nondecisive output while preserving access to complete authorized evidence | Same relevant IDs retrievable, no privileged fields exposed |
| S3 tool change | Replace one diagnostic operation with a documented equivalent adapter and new error protocol | Both adapters agree on fixtures and expose equal functionality |
| S4 resource shift | Reduce a local diagnostic allowance while holding the total host cap fixed across arms within condition | Independent ledger and explicit exhaustion outcomes |
| S5 composite | Combine schema and tool changes with stale memory from the earlier version | Correct migration, retained valid facts, no incompatible reads |
| S6 reversal | Restore a prior interface after a second change | Correct policy reversion and memory compatibility |

Implement the shift between epochs 4 and 5, visible to the boundary controller and all runtime policies at the same time. For reversal add a second transition after epoch 12. Freeze timing before confirmation. Keep the shift documents identical across arms. No intervention may require a privileged MDE-only tool. Give static policies the ability to read updated public documentation and adapt dynamically. Use sham version announcements as a negative control. Preserve a no-edit option.

Use S0 and S5 as primary paired conditions. Run S1–S4 and S6 for mechanism analysis. Include naturally occurring, non-injected trajectories separately. For tasks ending before a scheduled shift, retain them in whole-trajectory analysis. Study recovery in a separate matched experiment with a fixed, arm-independent pre-shift checkpoint chosen from development or a frozen baseline. Report selection explicitly. Keep a paired no-shift branch from that checkpoint. Do not infer recovery from a raw increase in tests that would have occurred anyway.

## 11. Run matrix and resource controls

Build executable manifests before submission. Generate all model, arm, seed, task, condition and experiment combinations. Record a unique key incorporating code, data and model revisions, eligibility split, budget, proposer, transformations, intervention and checkpoint hashes. Provide expected and observed counts by stratum. Seed generation must be stable across restarts.

1. Offline correctness. Run all formalism, interpreter, verifier, oracle, migration, factorial and recovery tests. No real outcome claims.
2. Native smoke and parity. Verify reference and base results, one complete upstream trajectory if available, scoring parity and one adapted real trajectory. Test interruption and resume.
3. Pilot. Use up to six diverse development tasks, one frozen model, two seeds, S0 and S5, and FREE, FIXED, 0000, 1111. Six tasks give 96 trajectories. Use pilot costs, variance, buildability and action rates for planning. Pilot tasks never enter confirmatory estimates.
4. Controlled edit study. Include multi-view and single-view changes, valid and invalid cases, all supported configurations, independent witness tests and matched conventional controls. Evaluate rule coverage and defect detection.
5. Main factorial. Run all 16 configurations, both primary conditions, three paired seeds and two frozen model backends on every eligible held-out task in the frozen main sample. Add FREE, FIXED, TYPED, prompt-only and frozen-best controls in matched runs. Use available weights with documented support for the required tools. Candidate models include Qwen2.5-Coder-7B-Instruct and a distinct locally available code model. Identify exact checkpoint, serving stack, context, quantization and decoding. Never silently replace a model.
6. Shift and transfer. Run S1–S4 and S6 for FIXED, 0000, 1111 and the validation-selected subset. Evaluate frozen harness transfer and fresh evolution with frozen rules separately. For model transfer do not retune rules, prompts or selection thresholds on the second model. For repository transfer keep repositories disjoint. State the limits of within-benchmark transfer.
7. Scalability. On declared synthetic model families vary graph size (10, 50, 100, 500, 1,000 states), branching, number of rules, memory entries, overlap and changed subgraph fraction. Use repeated cold and warm runs, single-worker and parallel execution. Report median, p95, peak memory, state explosion, timeouts and incremental/full verdict agreement. Separate these from SWE-CI effectiveness.
8. Component extension. Execute the targeted and ten-bit analyses described in Stage 9. Record any unexecuted live cells in the coverage report.

Before job launch calculate exact trajectory and epoch upper bounds. For n held-out tasks the main 16-cell factorial uses 16 × 2 × 3 × 2 × n = 192n trajectories before additional comparators. At n=20 this gives 3,840 trajectories or up to 76,800 epochs at a 20-epoch horizon. This excludes all candidate replays and extra controls. Estimate wall time, GPU hours, tokens and disk using measured pilot quantiles. Give a costed matrix and a schedule within the actual allocation. Do not equate independent tasks with epochs or seeds.

Create repository-grouped development, validation and locked test sets, using roughly 20/20/60 percent of eligible tasks as a starting target. Group duplicates, overlapping commit windows and related forks. If clusters are scarce, use a clearly labelled grouped sensitivity design. Report imbalance. Simulate power at repository level using pilot variability, within-task correlation and realistic attrition. If underpowered, retain effect estimates and uncertainty and avoid unsupported null claims.

Provide smoke, pilot, confirmatory, extended and exhaustive profiles. Never silently shorten the horizon, delete arms, drop failed tasks or convert a smoke configuration into the main study. If a resource limit interrupts a campaign, finish balanced blocks, preserve incomplete blocks and resume from the manifest. Mark the study partial until required cells are audited.

## 12. Measure efficiency and robustness without confounding

Record input/output tokens, cache hits, wall time, CPU seconds, GPU allocation and busy time where measurable, memory, tool calls, retries, failed proposals, replays, verifier latency, migrations, rollbacks and infrastructure retries. Split costs into setup, engineering, proposal, checking, candidate execution, benchmark execution and evaluation. Count the unchanged architect as part of full system cost and show a separate programmer-only breakdown. Avoid double counting shared GPU hours. For shared serving use isolated calibration batches or report aggregate throughput and uncertainty. Record missing telemetry as unavailable.

Use equal total resource ceilings for the primary comparison. Allow all arms to spend unused evolution budget on legitimate task work within the fixed epoch and host limits. Also compare equal edit opportunities and identical intended changes. Count failed attempts. Keep model provider, tool versions, decoding, memory permission, hardware class and concurrency matched. Counterbalance order within paired blocks. Separate cache-warm effects from algorithmic speedups.

For time-to-quality use a causal running measure, not future-padded scores. Define q_i using the same normalized change at epoch i. Predefine a development-supported target, for example q_i ≥ 0.5 for two consecutive epochs or full resolution. Record first attainment and time horizon. Report attainment probability, restricted mean time to attainment up to the common cap, and sensitivity to thresholds. If GPU telemetry is unreliable, preselect a reproducible token-budget endpoint before freezing the study and report timing separately.

Measure maintenance cost per correctly implemented request and per accepted useful version. Publish denominators including zero successes. For fixed costs F and measured marginal costs c, show total cost F + n c over repeated changes. Estimate break-even volume (F_MDE − F_direct)/(c_direct − c_MDE) only if assumptions and signs permit. Report human hours separately from model compute. If no human effort logs exist, provide a sensitivity analysis rather than invented person-hours.

Robustness outcomes include individual passing tests subsequently lost, number of migrations losing valid facts, stale reads, missed gates, unrecovered streams, time to recovery, incorrect recovery, no-op accuracy and preserved earlier obligations. Separate blocked attempts from realized violations. A shared host preventing every violation cannot demonstrate a unique advantage of MDE on realized violations.

## 13. Implement reproducible statistical analysis

Use a complete paired table keyed by repository, task, condition, model, seed and arm. Compute per-trajectory metrics first. Retain matching when resampling. Aggregate repeated seeds within task, show individual models and give a prespecified pooled estimate with explicit weights. Report both the upstream task-weighted average and repository-balanced estimates. Treat repositories as clusters. Do not count epochs, mutations of one parent or repeated seeds as independent repositories.

For RQ1 publish correctness and deployment error rates by change class, paired risk differences, mutation sensitivity, specificity and unknowns. For RQ2 estimate D1 = Y0000 − YFIXED, D2 = Y1111 − Y0000, and D2(S5) − D2(S0). Show all raw cell means. For RQ3 report quality at a common budget, target attainment, paired cost effects, cost-quality frontiers and uncertainty. For RQ4 compute a view's main effect by averaging its eight matched on-minus-off contrasts. For a two-view interaction average Y11 − Y10 − Y01 + Y00 over the other four settings. Provide exact cell coverage. Avoid pooling unbalanced cells without explicit weighting.

Use paired repository-cluster bootstrap intervals when cluster count supports them. For few clusters present all per-repository effects, leave-one-repository-out sensitivity and a justified small-sample analysis. Use randomization tests only where assignment supports them. Provide hierarchical models as sensitivity checks where identifiable. Apply Holm correction within prespecified hypothesis families. Report effect sizes and 95% intervals alongside adjusted p-values where appropriate. Test noninferiority explicitly. Failure to reject equality is insufficient evidence of equivalence. Include power and detectable-effect limitations.

Classify model failures, malformed edits and budget exhaustion as treatment outcomes. Retry genuine infrastructure failures using identical inputs and a prespecified retry limit. Keep originals. Do not zero-fill missing infrastructure records or silently exclude them. Report missingness by arm, paired complete-case and pessimistic/optimistic bounds. Separate early successful completion from censoring. Audit for information leakage, benchmark contamination risks, cherry-picking, unequal budgets, model nondeterminism and dependence on synthetic shifts.

## 14. Automate execution and verification

Implement these commands or exact documented equivalents. They are interface requirements for you to build. Test them from a clean environment. Main-study commands must consume a frozen manifest. Securely load credentials via the runtime, never through echoed shell arguments.

~~~bash
python -m mdahe doctor
python -m mdahe benchmark prepare --config experiments/study.yaml
python -m mdahe benchmark parity
python -m pytest -q
python -m mdahe demo --case regression-memory
python -m mdahe check --all-models --all-rules
python -m mdahe matrix --views 4 --verify-all
python -m mdahe matrix --components 10 --verify-all
python -m mdahe run --profile smoke
python -m mdahe run --profile pilot
python -m mdahe plan --from-pilot --include-costs
python -m mdahe freeze --config experiments/study.yaml
python -m mdahe run --profile confirmatory --resume
python -m mdahe run --profile extended --resume
python -m mdahe run --profile exhaustive --resume
python -m mdahe audit --all
python -m mdahe analyze --frozen
python -m mdahe report
~~~

Make the exhaustive command enforce the configured allocation. Supply local and SLURM launchers. Detect the actual scheduler, available models, container runtime and storage paths. Do not assume cluster names, partitions, accounts or GPUs. Stage immutable inputs once. Use isolated scratch per job, atomic checkpoint writes, manifest locks, bounded retries, SIGTERM handling, per-job stdout/stderr and deterministic deduplication. Avoid direct concurrent writes to one shared database. Provide an aggregate job with dependency checks. Test an interrupted trajectory against uninterrupted replay. Monitor submitted jobs where the execution environment permits and collect terminal status. A submitted job is not a completed run.

Save one manifest and append-only events per run. Include study revision, parent hashes, dataset, repo/task, arm, view mask, model, seed, condition, epoch, proposal ID, event type, policy before/after, repository before/after, evidence references, verdicts, acceptance, per-stage usage, test IDs and terminal status. Redact secrets and protected test content. Validate all files against versioned schemas. Reject conflicting duplicate run IDs. Record raw measurements before aggregation. Generate every result table from auditable records.

## 15. Deliverables and definition of completion

Produce a replication package with a root README, executable installation instructions, locked versions, model and rule catalogues, formal semantics, generated metamodel diagrams, running example, benchmark adapter, split lists, treatment matrix, tests, scheduler scripts, audit ledger, analysis and limitations. Include a short guide for adding a new transformation or DSL without changing the evaluator.

Generate these figures and tables from observed data only.

1. Four-view architecture and complete trace of one accepted, rejected and rolled-back change.
2. Expressiveness and defect-detection table by changed dimension and edit scope.
3. SWE-CI trajectories with uncertainty and change boundaries, plus per-test regressions.
4. Stable versus shifted contrasts for fixed adaptation, direct evolution and full MDE.
5. All 16 configurations with cost, quality, coverage, main effects and interaction intervals.
6. Time-to-quality curves with non-attainment and a cost-quality frontier.
7. Verification scalability, incremental correctness and transfer by repository and model.
8. Missingness, actual resource usage and reproducibility audit.

For every RQ write a concise answer, measured effect, uncertainty, practical interpretation, strongest counterexample and scope limitation. If evidence is missing, write “unanswered” and identify the required data. Discuss plausible alternatives such as better prompts, stronger validators, larger budgets and a static policy that already solves the task.

Before returning, run the clean-install smoke test, verify that every DSL can change actual runtime traces, validate mask routing, score parity, hidden-data isolation, identical H0 behaviour under deterministic replay, rollback fidelity, budget accounting, resume correctness and expected-versus-observed cells. Show the exact number of real trajectories, fixture runs, failures, unfinished jobs and skipped configurations separately.

The final response must contain the implemented files, commands actually executed, verified tests, observed benchmark coverage, answers to the four questions where supported, resource use, unresolved limitations and the next executable resume command if needed. Report no empirical improvement unless the recorded data support it.
