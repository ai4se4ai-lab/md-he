# Companion prompt | Writing the Study 2 manuscript for Empirical Software Engineering

## Assignment

Act as the research software engineer and manuscript writer for Study 2. Follow this prompt alongside Study_2_MD_AHE_Prompt.md. Implement the study and write a complete, reproducible LaTeX article for Springer Nature's Empirical Software Engineering (EMSE). Maintain the paper as the implementation evolves. Produce the actual manuscript, figures, tables, verified bibliography, review records, replication instructions and compiled PDF. A proposed outline or a collection of writing tips is insufficient.

Use this working title until the evidence supports a more precise one.

**When Does Model-Driven Engineering Help Software Agents Adapt to Change?**

Another option is **Model-Driven Evolution of AI Agent Harnesses for Continuous Software Maintenance**. Choose a title that identifies the intervention and task. Avoid promises of efficiency, robustness, scalability or superiority until measured.

The paper investigates how to change the software that governs an agent while keeping its foundation model fixed. It must be understandable to a software engineering PhD student who has never used model-driven engineering (MDE). Keep the programmer harness as the single evolving object. The architect and proposal mechanism remain fixed. Exclude recursive creator evolution, training and unrelated projects. Do not refer to MORPH-FL. Use the manuscript's own definitions, examples and evidence.

## 1. Work in parallel with development

Read the implementation prompt, repository instructions, current code, protocol, study.yaml, manifests, STUDY_STATUS.md and any manuscript already present. Inventory each source of evidence. Reconcile names, configurations and scope before drafting. Use the actual pinned SWE-CI code and scorer to establish benchmark behaviour. Use the frozen protocol for planned analyses, run records for what happened, and verified primary papers for literature claims. Never let draft prose silently change the experiment.

Visit the journal's [submission guidelines](https://link.springer.com/journal/10664/submission-guidelines), [journal homepage](https://link.springer.com/journal/10664) and current Springer Nature policies on research data, authorship, generative AI and figures. Record access date, URLs, applicable requirements and unresolved items in paper/audit/journal.md. Check article type, abstract, keywords, review anonymity, declarations, reference style, supplements and source packaging. Use the current accepted LaTeX template. Verify class options against its actual documentation. If inaccessible, use a compilable provisional format and report the specific checks still needed. Treat about 25 typeset pages as an editorial target for the main narrative, subject to the journal's actual requirements. Move detail to appendices without removing primary evidence. Do not invent a journal page limit.

| Development checkpoint | Paper work to complete at that point |
|---|---|
| Before coding | Create the LaTeX project, literature protocol, claim ledger, research questions, terminology and running example. Start retrieval immediately. |
| Benchmark parity and formal models | Write background, definitions, scorer description and language rationale. Extract metamodel figures from the implementation. |
| Runtime, rules and verifier tested | Write the approach and algorithm. Replay the same example to generate traces and a counterexample. |
| Pilot complete, before confirmation | Reconcile methods with the frozen plan, record pilot-only observations separately and implement every table and plot generator. |
| While jobs run | Complete literature synthesis, build methods and supplemental material, and monitor job coverage. Keep locked outcomes inaccessible to development decisions. |
| After the analysis freeze | Regenerate results, uncertainty intervals, figures and tables. Write discussion, validity, conclusion, then revise the opening and write the abstract last. |
| Final pass | Refresh literature, audit evidence, compile from a clean checkout, inspect every page and export the package. |

Maintain a readable internal draft even when results are pending. In draft mode use visible markers such as “Author check — unresolved test visibility” or “Awaiting experiment E4”. In release mode make unresolved markers fail the build. Never supply invented counts, illustrative outcome graphs, simulated confidence intervals or fake citations. When blocked, finish independent sections and return a labelled draft plus a precise blocker list. Record partial coverage and distinguish failed, censored, excluded, pending and unrun observations.

## 2. Follow the author's writing style

- Write natural, direct academic English. Use consistent Canadian spelling if the journal permits. Prefer concrete subjects and active verbs. Use “we” for actions the research team performed. Name the runtime, verifier or proposer when it performs an action.
- Give each sentence one main idea. Aim for an average of 15–22 words, mostly 12–25, with a maximum of 30 in ordinary prose. Exclude equations, bibliographic titles, code and mandatory statements from automated checks. Audit exceptions manually.
- Keep most paragraphs to three to six sentences. State the point first, give evidence or an example, then explain the consequence. Connect paragraphs by naming the unresolved issue.
- Introduce the problem before each concept. Explain each formal definition in plain language, then show its effect on the same example. Define acronyms once. Replace vague uses of “this”, “that” and “it” with specific nouns.
- Avoid rhetorical questions outside the stated RQs, semicolons, colon-led explanations, forced contrasts, promotional claims, nested clauses and repeated summaries. Avoid bold or italic emphasis inside ordinary paragraphs. Prefer simple punctuation. Use at most one em dash per paragraph.
- Remove filler such as “It is worth noting”, “Importantly”, “In today's rapidly evolving landscape”, “delve”, “pivotal”, “leverage”, “seamless”, “showcase”, “underscore”, “intricate” and “nuanced”. Avoid sentence-initial “Furthermore” and “Moreover”. Reserve “robust” for a specific tested property. Avoid “original study” and “present study”.
- Preserve verified numbers, units, signs, decimals, denominators, interval bounds, hedges, citation keys, labels, references and mathematical meaning during revision. Fix errors at their evidence source and regenerate dependent text. Flag unresolved conflicts as “Author check” in the internal ledger.
- Vary paragraph structure naturally. Never turn a methods section into a catalogue of tools or a literature review into one paragraph per paper. Use explanatory prose around every equation, algorithm, table and figure.

Example of the desired tone, subject to verification against the implementation

> A maintenance agent can retry a failed test using its existing policy. Repeated failures may expose a limitation in the policy itself. For example, the agent may retain the latest test report while losing evidence of earlier regressions. Changing which results the agent stores also changes what later decisions can use.

## 3. Conduct a broad, reproducible literature review

Build and run the search pipeline alongside the implementation. Produce a critical thematic review supported by a reproducible search appendix. Do not call the review systematic or exhaustive unless the executed procedures support that description. Record every coverage limitation.

### Credentials and access

Read ELSEVIER_API_KEY and IEEE_API_KEY from the authorized process environment or a local secret store. Accept ELS_API_KEY and IEEE_XPLORE_API_KEY as aliases. Use the user's supplied credentials only for their respective official services. Do not reproduce their values in source files, prompts, notebooks, logs, shell history, reports, Git, request caches or exported artefacts. Include only empty variable names in .env.example. Ignore real .env files. Keep credentials outside the benchmark containers and agent context. Redact headers, error traces and full query URLs, including IEEE's apikey parameter. Test redaction with dummy credentials.

Implement literature/search.py with separate clients for Elsevier Scopus Search and IEEE Xplore. Verify current documentation at https://dev.elsevier.com/ and https://developer.ieee.org/ before running. Start from these interfaces and adjust to current licensed capabilities.

| Source | Interface and usage |
|---|---|
| Elsevier Scopus | GET https://api.elsevier.com/content/search/scopus with X-ELS-APIKey header and query parameter. Use TITLE-ABS-KEY where supported. Follow supported cursor or start/count pagination. |
| Elsevier full text | When entitled, use the official Article Retrieval API by DOI or PII. Separate indexed metadata from accessible paper text. |
| IEEE Xplore | GET https://ieeexploreapi.ieee.org/api/v1/search/articles with apikey, querytext, format=json, start_record and max_records. Use the documented syntax and limits. |
| Complementary sources | Search ACM Digital Library and SpringerLink, especially EMSE, plus accessible OpenAlex, Crossref, DBLP, arXiv, author copies and primary project documentation. Use these to locate omissions, trace versions and validate bibliographic fields. |

Validate with one narrow request per client. Respect quotas, terms, rate limits and Retry-After. Support paging, checkpoints, request timeouts, bounded retries, deduplication and resumable updates. Store only permitted metadata and normalized query descriptions. Never redistribute restricted full text. Report authentication, entitlement, indexing and retrieval failures separately. An unavailable source is not a zero-result search. Continue with accessible sources and record what remains unverified.

### Search plan

Cover database inception through the actual final search date. Include foundational work without a recent-year cutoff. Search titles, abstracts and keywords using multiple focused queries. Translate syntax per service. Split overlong expressions into smaller queries and union results. Preserve the exact executed expressions, source, date, filters, pages, total reported hits, retrieved records, errors and truncation.

Use these starting concept groups. Expand them with terminology from relevant papers and keep a record of amendments.

~~~text
A = "coding agent" OR "software engineering agent" OR "LLM agent" OR "language model agent"
B = harness OR scaffold OR orchestration OR "agent workflow" OR "agent framework" OR "agent architecture"
C = evolution OR adaptation OR optimization OR optimisation OR "self-improvement" OR "workflow search" OR "policy revision"
D = "model-driven engineering" OR "model-driven development" OR metamodel OR "domain-specific language" OR "models at runtime" OR "models@run.time"
E = "graph transformation" OR "model transformation" OR "model migration" OR "co-evolution" OR "incremental verification" OR "consistency checking"
F = "continuous integration" OR "repository maintenance" OR "software evolution" OR "regression testing" OR "long-horizon" OR "SWE-CI"
G = "context management" OR "agent memory" OR "tool use" OR "tool selection" OR "budget allocation" OR "agent guardrails"
H = "self-adaptive systems" OR "autonomic computing" OR "MAPE-K" OR "runtime assurance" OR "dynamic software product lines"
~~~

Run at least A AND B, A AND C, A AND D, A AND F, A AND G, B AND C AND (agent OR LLM), D AND E, D AND H, E AND H, and targeted searches for cross-view consistency, tool interface changes, transfer, recovery and verification cost. Run separate exact-title searches for benchmark and DSL sources. Search prompt optimization, agent design automation, workflow optimization, agent programming languages, program synthesis and framework-level self-modification even when authors never use “harness”. Search recent EMSE papers for closely related methods and evidence standards. Include relevant work regardless of venue.

Seed discovery with SWE-CI, SWE-agent, SWE-bench, SWE-EVO, AutoGen, DSPy, TextGrad, AFlow, Automated Design of Agentic Systems, Agent Workflow Memory, Meta-Harness, TransHarness and Self-HPO. Check actual titles, release dates, venue status and identity before citing. Include prior work on model-driven agent development, runtime models, autonomic systems, graph rewriting, incremental analysis and software product-line variability. Retrieve the primary specifications or articles for every formalism used, including SCXML, DMN, OCL, interface automata, Datalog, constrained generation, Cedar, cost models and typed double-pushout rewriting where applicable. Cite implementation documentation separately from foundational semantics.

### Screen, verify and synthesize

1. Build a candidate pool. Normalize DOI identifiers, titles, names and dates. Link arXiv, conference and journal versions. Prefer the authoritative version supporting the claim. Preserve genuinely expanded versions with an explanation.
2. Include research relevant to at least one mechanism, comparison, evaluation construct or formal foundation. Exclude unrelated uses of “agent”, unrelated harnesses and incidental mentions. Retain counterexamples and competing results. Record reasons for full-text exclusions.
3. Screen titles and abstracts, then inspect relevant full texts through authorized access. Follow backward and forward citations from close studies. Repeat until a documented round yields no additional eligible work or record the stopping limitation. Check whether each confirmed seed was retrieved and investigate missed terminology.
4. For each included work record ID, full reference, status, DOI or stable identifier, evidence location, research problem, represented elements, editable unit, adaptation timescale, optimization method, model-weight changes, validation guarantees, benchmark, baselines, costs, main findings, limitations and relationship to our work. Record “unknown” where the source is silent. Abstract-only access supports only explicit abstract-level statements.
5. Verify title, authors, year, venue, DOI, article number or pages against authoritative metadata. Check corrections, withdrawals and retractions. Validate the cited sentence against the actual passage. Record a page, section, table or paragraph pointer. Do not cite a search snippet or infer a study's findings from its title.
6. Maintain literature/queries.jsonl, retrieval.csv, screening.csv, studies.csv, versions.csv, evidence.csv, coverage.md and references.bib. Generate a reconciliation of retrieved, duplicate, excluded, inaccessible and included records. Count unique studies separately from reports. Report actual screening personnel. Do not invent independent reviewers, agreement statistics or manual validation.
7. Re-run the searches immediately before finalization, record new eligible studies and revise the novelty statement when needed. Never aim for a citation quota. A missing term in one paper does not establish the absence of a feature.

## 4. Construct the manuscript as a connected argument

### Abstract and keywords

Write the abstract last. Use the journal's current required format and length. Establish the maintenance problem, identify the missing evidence, explain the approach in one or two sentences, state the actual design and scale, report the most informative absolute effects with uncertainty, and close with a bounded implication. Include an important cost or limitation when it changes the interpretation. Do not use planned sample sizes or assume a positive result. Select searchable keywords covering the intervention, agents, software maintenance and empirical method.

### 1. Introduction

Write five to seven connected paragraphs. Begin with the exact engineering problem of maintaining an agent across repeated maintenance cycles. Avoid a general history of AI and a long example in the opening. Explain how a change in evidence, tool contracts or validation policy can affect several harness components. Cite evidence for real-world prevalence and distinguish it from our experimental interventions.

Explain what strong adaptive agents, direct code changes and existing optimizers already achieve. Identify the unresolved comparison after reviewing the closest work. Explain why explicit models might enable earlier checks, and why construction cost or constrained expressiveness could offset the benefit. Introduce the four research questions below. Summarize the actual evaluation and most consequential findings after the freeze. End with concrete contributions supported by available artefacts and evidence. Claim priority only after checking directly competing studies.

### 2. Background and problem formulation

Introduce only concepts needed later. First explain a software agent, a harness, repeated CI maintenance, metamodel conformance, a domain-specific language (DSL) and a model-to-model (M2M) transformation. Explain what a developer can change and what execution evidence reveals. Then introduce the running example and formal definitions.

Use a single example throughout. A programmer repairs a newly failing test while an earlier passing test regresses. A long test report hides the earlier failure. Later a revised tool changes the fields that identify tests. Show how an existing policy can retry a command, how the memory policy itself can evolve, and why an outdated reader can invalidate the change. Identify the example as a fixture unless real task IDs and traces support it. Keep the example separate from benchmark evidence.

Define A = (M,H) and H = (W,C,R,P,X,K,U,D,B,G). Introduce each symbol exactly once in a table with its role and example. Keep B for resource budget in the tuple and spell out the behavioural view when ambiguity is possible. Explain the four views, shared identities and immutable host. Distinguish context visibility from retained memory, capability from tool binding, and observable strategy from internal model reasoning.

Define runtime state, transition semantics, partial transformations, applicability, frame conditions, graph validity, acceptance, rollback and empirical improvement. Show what stays fixed and what can change. Give a plain-language reading and example after each important equation. Use the same notation in prose, implementation and diagrams. End with the unresolved engineering problem and design requirements.

If using the earlier GHAW pilot, re-run its script from the pinned input and clearly attribute original annotations and derived intersections. Explain that co-occurring requirements do not establish co-change, failed agents or MDE effectiveness. Keep this optional context brief. Do not present Study 1 as completed.

### 3. Approach

The **first subsection must be “Approach overview”**. Start with a publication-quality architecture diagram and a guided walkthrough. Trace one observation through the proposer, edit representation, checker, candidate replay, decision and next version. Show the independent evaluator outside the learning loop. Explain who can see which data and why a rejected candidate cannot change the deployed policy.

Follow the same order in the subsequent subsections.

1. Explain the four-view metamodel, dependencies and why each concern needs explicit representation. Give a compact class diagram generated from the implemented model.
2. Explain selected DSL profiles and alternatives. State exactly which published semantics are reused, restricted or newly defined. Provide a short executable fragment paired with its meaning. State coverage limits for free text and opaque scripts.
3. Define execution and typed interfaces. Show how information moves between views, including a versioned report, a failure outcome and an exhausted budget.
4. Define M2M rules as typed graph rewrites with a preserved interface. Explain matching, side conditions, forbidden matches, graph integrity, write sets, migration and transaction boundaries. Illustrate a primitive rule and one coordinated rewrite. Distinguish M2M editing from model-to-code compilation.
5. Explain structural, behavioural, data-flow and governance checks. State finite bounds, soundness assumptions, unresolved verdicts and dynamic checks. Include a counterexample trace. Only call a property proved when an actual argument establishes it under stated assumptions.
6. Explain feedback, choice of candidates, evidence visible during selection, versioning and rollback. Include concise pseudocode aligned with the implementation and a clear accounting of proposal and verification costs.

The **last subsection must be “End-to-end running example”**. Start from H0, show H1 retaining scoped evidence, H2 checking regressions with a bounded retry and H3 adapting the schema. Follow real implementation order if it differs. Include the observed symptom, affected elements, before/after snippets, rule match, verification verdict, changed runtime behaviour and evidence behind acceptance. Show one invalid edit rejected before execution and one valid edit that offers no improvement. Explain rollback of both policy and compatible data. Carry the same identifiers across diagrams, tables, code and prose.

### 4. Empirical study design

Begin with the reasoning behind each research question. Preserve its meaning from the frozen implementation protocol. State the experimental unit, treatment, outcome, comparison, uncertainty method and threats for each. Explain the distinction between editing an agent and editing the repository it maintains before describing the tasks.

| Question | Required comparison and evidence |
|---|---|
| RQ1. Which changes can the approach express and check reliably? | Same assigned edit intent across direct, typed and checked approaches. Independent oracles for successful implementation, invalid deployments, false rejections, unsupported edits and fault detection. Retain failed requests in the denominator. |
| RQ2. When does persistent evolution help, and what does MDE add? | Compare 0000 with FIXED, then 1111 with 0000 in S0 and S5. Compare these differences between conditions. Report whole-trajectory EvoScore and distinguish matched-checkpoint recovery. Include TYPED to isolate reusable rewriting when the checker is identical. |
| RQ3. What does comparable maintenance quality cost? | Compare quality at equal resources and cost to attain a predefined quality target. Include non-attainment, censoring, rejected proposals, replays and engineering costs. State whether timing is measured or estimated. |
| RQ4. Which views justify their costs? | All 16 BICO combinations. Estimate four marginal effects, behaviour × information and capability × operations interactions. Select a subset on validation data and evaluate it on held-out tasks. Separate transfer of fixed policies from transfer of evolution rules. |

Describe SWE-CI's benchmark role, task selection, commit pairs, source and data revisions, test visibility, build failures, repository splits and contamination controls. Verify against https://github.com/SKYLENAGE-AI/SWE-CI/tree/b2a0620f0168a5a89681be7919a98d9a49ab22af or document the actual replacement revision. Trace benchmark/run.py and benchmark/summarize.py under src/swe_ci. Explain the upstream run and the adapted experiment separately. Identify each modification, why it was necessary and what comparisons remain valid. Record the exact prompts, hardware, model revisions, serving backend, decoding, seeds, budgets, checkpoint policy and stopping criteria in the replication package.

Explain NATIVE, FREE, FIXED, 0000, TYPED, 1111, prompt-only and frozen-best controls. Report any genuine expert or published baseline separately. State what conventional implementations retain. A disabled modelling view still has its corresponding functionality. Distinguish a controlled change request from autonomous discovery. Explain how equivalent starting behaviour, evidence visibility, tools, opportunity limits and resource limits were checked.

Describe S0 stable, S1 report schema, S2 context pressure, S3 tool replacement, S4 resource change, S5 combined changes and S6 reversal. Explain what stays equivalent under each manipulation. Identify introduced shifts as experimental treatments. Keep the primary S0/S5 comparison separate from explanatory conditions. State whether every condition and arm was run. Describe early completion before a shift, sham changes and eligible checkpoints.

Define the exact implemented metrics. Explain EvoScore's asymmetric normalization, clipping, padding, horizon and aggregation with one worked calculation explicitly marked as arithmetic. Differentiate reaching the target once from maintaining it. Report losses of individual previously passing tests alongside decreases in total passes. A flat total can conceal one lost and one newly passing test. Never use end-of-episode padding for time-to-quality.

Report paired contrasts, repository grouping, seeds, weighting, sample-size rationale, practical margins, interval construction, multiple comparisons, censoring and missingness following the frozen plan. Describe deviations and reasons. An internal protocol freeze is different from public preregistration. Do not pool fixture results with live trajectories or interpret 1,024 structural checks as 1,024 live experiments.

### 5. Results

Open with a flow of eligible, assigned, completed, failed and analysed observations. Give repository and task counts separately from trajectories, epochs and proposals. State the extent of missing data. Organize the results by RQ in the same order as the study design.

For each RQ give a direct answer first, paired estimates with absolute values and intervals, supporting table or figure, a representative trace and a boundary case. Finish with a short interpretation limited to the data. If evidence conflicts across models or repositories, report that variation explicitly. Use a reproducible trace selection rule, such as the case closest to the median paired effect and the largest adverse effect. Avoid selecting only persuasive successes.

Report practical effect sizes and uncertainty before p-values. Use percentage points for differences in proportions and absolute score units for EvoScore. Report model-specific and pooled effects with weights. A non-significant difference does not establish equivalence. Use the stated noninferiority procedure where applicable. For incomplete blocks explain which estimands remain identifiable. Keep exploratory analyses separate.

Account for every experiment from the implementation plan in a coverage table. Include benchmark parity, pilot, intent-controlled edits, autonomous discovery, mutation testing, incremental verification, main factorial, targeted ablations, S1–S4 and S6, transfer, scalability, ten-bit structural tests and any live extension. Put detailed secondary results and per-configuration data in supplements. Retain primary findings, uncertainty, failures and contradictory outcomes in the article.

### 6. Discussion

Explain why the observed pattern might occur using measured traces, ablations and the closest papers. Separate evidence from interpretation. Ask whether a direct typed editor captures most of the benefit, whether early checks prevent expensive failed executions, whether model construction costs dominate small tasks, and whether a simpler view combination suffices. Explain any trade-off between restricting the change space and detecting errors. Quantify the break-even point only when actual cost assumptions support it.

Distinguish improvements in engineering work from improvements in task performance. Identical policies may execute equally well yet differ in how reliably they are changed. Compare explanations involving stronger tools, extra computation, more feedback, different change opportunities and unequal prompt detail. Discuss when a practitioner should keep a static harness, use direct edits, or adopt selected modelling views. Tie each recommendation to an observed condition. If evidence is inconclusive, state what would resolve the uncertainty.

### 7. Threats to validity

Use construct, internal, external and conclusion validity subsections. For each material threat explain the mechanism, likely direction where known, actual mitigation, diagnostic evidence and residual risk. Cover at least proxy metrics, limited DSL expressiveness, verifier-oracle circularity, injected shifts, independent test visibility, different runtime histories, early stopping, hardware contention, weak controls, task exclusion, model contamination, repeated measures, few repository clusters, incomplete arms, multiple comparisons and benchmark generalization. State which threats could reverse the central conclusion. Never describe a planned mitigation as completed.

### 8. Related work

Use thematic subsections, adjusting names to the reviewed evidence.

1. Software engineering agents and continuous maintenance benchmarks.
2. Harness engineering, agent architecture search and automated workflow evolution.
3. Context, memory, tool use and feedback policies.
4. Model-driven agent engineering, runtime models and self-adaptive systems.
5. Formal languages, graph transformation, verification and safe evolution.
6. Cost-aware evaluation, transfer and robustness of evolving agents, if supported by sufficient distinct work.

Start each subsection with the common problem. Compare several representative studies by mechanism, evidence, assumptions and boundaries. Explain what the nearest approaches already accomplish. End each subsection with a precise comparison to the implemented approach, including where prior work provides stronger capabilities. Discuss the closest competing work in depth. Distinguish model-weight adaptation, runtime adaptation, persistent harness editing and checked transformations. Keep the review up to date even if a late paper narrows the contribution.

Provide a comparison table covering the closest systems, their change unit, persistence, formal representation, cross-view checking, empirical setting, cost accounting and demonstrated transfer. Support every row with a citation and every nontrivial cell with an evidence pointer in the audit file. Distinguish absent, unclear, unreported and inapplicable. Do not turn a missing report into a negative verdict. End with a narrowly supported gap. Cite relevant prior work in earlier sections even when the full comparison appears here.

### 9. Conclusion and declarations

Restate the engineering question, summarize the implemented technique in one sentence, give the strongest quantitative findings with their limits and explain the practical implication. Identify a remaining limitation and one justified next study. Avoid new evidence, inflated novelty or generic claims about the future of AI.

Include applicable author contributions, conflicts, funding, data and code availability, ethics, acknowledgements and AI-use disclosures according to current policy. Record the actual AI assistance provided for writing, coding, retrieval and analysis. Do not invent participant consent, ethics clearance, author approvals, repository DOIs, funding or public availability. Keep missing personal declarations in the author checklist. Do not submit or publish.

## 5. Produce figures and tables as research evidence

Use versioned TikZ, Graphviz, PGFPlots or analysis scripts to generate diagrams and plots. Export vector PDF with embedded fonts where supported. Use colour-blind-safe colours, labels and shapes that remain distinct in grayscale. Draw compatible visual boundaries across figures. Use short descriptive captions that identify population, units, aggregation, intervals and the main reading. Define arrows and line styles. Inspect legibility at final page size. Never use generated artwork to depict measured outcomes.

The following exhibit map is a starting design. Merge redundant exhibits or move secondary detail to the supplement. Preserve each analytical purpose and give every item a stable label.

| Exhibit | Content and construction |
|---|---|
| Fig. 1 | Motivating failure, showing the repository change, test evidence and stale harness policy over successive epochs. Use an explicit fixture label when illustrative. |
| Fig. 2 | First approach subsection. Show fixed architect, programmer runtime, four linked views, visible feedback, proposal, checks, candidate replay, acceptance, rejection and protected independent evaluation. Use different arrows for control, data and policy change. |
| Fig. 3 | Generate a compact Ecore class diagram. Show cardinalities and cross-view dependencies. Put complete packages in the appendix. |
| Fig. 4 | Before/after graph rewrite for the running example. Mark preserved, inserted and removed elements and the migration dependency. |
| Fig. 5 | Paired study design and shift timeline. Mark development, frozen evaluation and which outcomes remain inaccessible. |
| Fig. 6 | S0 and S5 maintenance trajectories, with matched axes, shift boundaries, uncertainty and at-risk counts. Explain early stopping and padding. |
| Fig. 7 | Paired effect plot by model and repository with a zero line and practical thresholds. |
| Fig. 8 | Time-to-quality and cost-quality trade-offs with non-attainment and confidence intervals. |
| Fig. 9 | Four marginal effects and both prespecified interactions. Show full and partial configurations. |
| Fig. 10 | Verification scaling, incremental and full costs, disagreement and timeout rates. Separate synthetic and live results. |
| Tables 1–3 | Symbols and ten dimensions, DSL selection and formal limits, representative transformations with preconditions and postconditions. |
| Tables 4–6 | Task flow and held-out counts, arm capabilities and budgets, conditions and RQ-to-analysis mapping. |
| Tables 7–9 | RQ1 edit correctness and verifier errors, RQ2 primary paired contrasts, RQ3 costs and quality attainment. |
| Tables 10–11 | RQ4 all 16 cells with coverage, estimates and costs, plus closest-work comparison with primary citations. |
| Supplement | Search and screening flow, individual studies, full per-task results, transfer, ablations, sensitivity analyses, missingness, failure examples and all extension coverage. |

Use booktabs or the template equivalent. Put units in headings, align decimals, specify direction and denominator, and distinguish zero from missing. Avoid vertical rules, excessive precision and tiny resized tables. Introduce each exhibit before it appears and explain what readers should learn. Do not repeat every cell in prose.

## 6. Keep every claim auditable

Create the following structure or integrate it with the existing project. Keep a single source of truth for results.

~~~text
paper/
  main.tex
  sections/
  references.bib
  generated/values.tex
  generated/tables/
  figures/src/
  figures/pdf/
  supplement/
  literature/
  audit/
  scripts/
  Makefile
~~~

Create paper/audit/claims.csv. Each row must identify claim ID, section, text locator, evidence type, source path or DOI, revision, location, filter, analysis script, assumptions and status. Link formal claims to proof obligations, tested properties to test IDs, implementation claims to code, empirical statements to result rows and prior-work statements to verified passages. Maintain a terminology map across text, code and legends.

Implement a reproducible pipeline from frozen manifests and immutable measurements to validated analysis tables, named LaTeX macros, plots, manuscript and supplement. Store counts and effects without premature rounding. Round only for display. Use the same generated values in the abstract, results, captions, discussion and conclusion. Handwritten constants are acceptable for mathematical definitions, explicitly identified examples and cited external facts. Guard against a stale analysis hash, duplicate run IDs, incompatible cohorts and mismatched units.

Implement and test the following build targets or their documented equivalents.

~~~bash
make -C paper literature        # live refresh with authorized access
make -C paper verify-sources    # offline citation and evidence audit
make -C paper exhibits          # regenerate numbers, tables, diagrams and plots
make -C paper draft             # compile with visible internal markers
make -C paper audit             # validate claims, coverage and cross-references
make -C paper release           # clean final PDF, supplement and source bundle
~~~

Use the bibliography tool required by the template. Check duplicate keys, unmatched references, unsupported bibliographic fields, unresolved citations, orphan exhibits, missing fonts, overflow, broken links and leaked credentials. Rebuild from a fresh directory using cached permitted metadata and frozen results. Inspect every rendered page, including tables split across pages and supplements. Open the release archive and confirm that it compiles without private credentials. A network outage must not alter frozen measurements.

## 7. Review the manuscript before delivery

Perform these review passes and revise the actual manuscript after each. Report them as internal checks.

1. **Scientific argument.** Trace every introduction promise to an RQ, method, result, limitation and conclusion. Remove unsupported claims. Identify the strongest conventional alternative and what the comparisons establish.
2. **Formal precision.** Check binding, types, rule application, admissibility, termination assumptions, migration and rollback against code and traces. Resolve mismatches at the source.
3. **Empirical validity.** Independently recompute a small sample of each primary contrast and verify one plotted point per series. Audit hidden data, denominators, shared resources, confidence intervals and exclusions.
4. **Literature challenge.** Find the closest counterexample to each novelty claim. Verify quotations, publication status, comparison cells and any “first” or “only” wording. Prefer precise contributions to priority claims.
5. **Reader experience.** Read in order as a PhD student new to MDE. Repair undefined concepts, abrupt transitions, ambiguous pronouns, overloaded figures and unexplained choices. Shorten without losing conditions.
6. **Submission readiness.** Recheck current EMSE requirements, disclosures, reproducibility, PDF quality, anonymity if required, and author-only decisions.

Return the article PDF, editable LaTeX source bundle, bibliography, supplemental PDF, figure sources, literature review records, evidence audit and replication commands. In the handoff report actual search coverage, confirmed versus incomplete experiments, strongest finding, most important limitation and remaining author checks. Do not declare a paper submission-ready while essential evidence, permissions, declarations or compilation checks remain unresolved.
