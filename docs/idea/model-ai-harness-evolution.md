I suggest developing a **general-purpose metamodel for AI agent harnesses** before introducing the creator–executor architecture. This would give MD-RHE a stronger theoretical foundation and make harness evolution an independent software engineering problem.

After reviewing Steps 1, 4, 5, and 6 of your study guide, I think your existing representation is a good starting point. However, it primarily models workflow, capabilities, tools, and configuration. Several other aspects of agent behaviour deserve explicit modelling, particularly context management, memory, reasoning strategies, and feedback.

# 1. What exactly is an AI agent harness?

An AI agent can be represented as:

\[
A=\langle M,H\rangle
\]

where:

- \(M\) is the underlying foundation model.
- \(H\) is the software harness governing how the model interacts with its environment and accomplishes tasks.

The harness determines what the LLM observes, how it reasons, which actions it can perform, what it remembers, and when it stops.

For now, we assume that \(M\) remains fixed throughout evolution.

\[
A_0=\langle M,H_0\rangle
\]

\[
A_1=\langle M,H_1\rangle
\]

\[
A_2=\langle M,H_2\rangle
\]

The research problem is to systematically evolve \(H\) while preserving its validity and evaluating its effectiveness.

# 2. What aspects of a harness should we model?

I recommend decomposing the harness into **ten interconnected modelling dimensions**.

| Dimension | What it represents | Example of evolution |
|---|---|---|
| 1. Workflow | Execution order, branching, loops and parallelism | Insert root-cause analysis |
| 2. Capabilities | Operations the agent can perform | Introduce patch validation |
| 3. Reasoning | Strategies used to solve problems | Introduce reflection or decomposition |
| 4. Instructions | Prompts, roles and output specifications | Refine localization instructions |
| 5. Context | Information exposed to each LLM invocation | Include caller relationships |
| 6. Memory | Information retained across operations or tasks | Store unsuccessful repair attempts |
| 7. Tools | External operations and environment interactions | Introduce a test runner |
| 8. Decision policies | Conditions governing runtime decisions | Retry after unsuccessful validation |
| 9. Resources | Computational limits and allocation strategies | Allocate more tokens to analysis |
| 10. Governance | Permissions, constraints, monitoring and safety | Require approval before committing changes |

Each dimension should have explicit model elements, relationships, constraints, and transformation operations.

This allows us to study different forms of harness evolution independently and in combination.

# 3. A multidimensional harness metamodel

Instead of representing everything through a single workflow graph, I recommend a **multi-view modelling approach** with a shared underlying metamodel.

```mermaid
flowchart TD
    H["Agent Harness Model"]

    H --> B["Behavioural view"]
    H --> I["Information view"]
    H --> C["Capability view"]
    H --> G["Operational view"]

    B --> W["Workflow"]
    B --> R["Reasoning strategies"]
    B --> D["Decision policies"]

    I --> P["Instructions"]
    I --> X["Context management"]
    I --> M["Memory management"]

    C --> CA["Capabilities"]
    C --> T["Tools"]

    G --> RE["Resource management"]
    G --> GO["Governance and monitoring"]

    style H fill:#17365d,color:#fff
    style B fill:#dbeafe
    style I fill:#dcfce7
    style C fill:#fef3c7
    style G fill:#fce7f3
```

Each view describes a different concern of the same harness. Cross-view references ensure that these concerns remain consistent.

For example, introducing a validation operation may require changes to the workflow, tools, data flow, decision policies, and resource allocation.

## 3.1. Formal representation

We can define a harness as:

\[
\boxed{
H=\langle
W,C,R,P,X,K,U,D,B,G
\rangle
}
\]

| Symbol | Model | Responsibility |
|---|---|---|
| \(W\) | Workflow model | Coordinates execution |
| \(C\) | Capability model | Defines available operations |
| \(R\) | Reasoning model | Defines reasoning strategies |
| \(P\) | Instruction model | Defines prompts and response contracts |
| \(X\) | Context model | Determines information visibility |
| \(K\) | Memory model | Determines information retention |
| \(U\) | Tool model | Defines external interactions |
| \(D\) | Decision model | Governs runtime choices |
| \(B\) | Resource model | Controls resource consumption |
| \(G\) | Governance model | Defines permissions, monitoring and constraints |

This tuple provides the abstract definition. An Ecore metamodel would provide its concrete abstract syntax.

# 4. How to model each dimension using MDE

## 4.1. Workflow model

The workflow specifies the execution structure.

\[
W=\langle S,T,s_0,F\rangle
\]

where:

- \(S\) is the set of states.
- \(T\) is the set of guarded transitions.
- \(s_0\) is the initial state.
- \(F\) is the set of terminal states.

Using your date-library example, the initial workflow is:

```mermaid
flowchart TD
    A["Intake"] --> B["Search"]
    B --> C["PickFile"]
    C --> D["ReadContext"]
    D --> E["WritePatch"]
    E --> F["Deliver"]

    style A fill:#dbeafe
    style F fill:#dcfce7
```

The workflow metamodel should support:

- Sequential execution.
- Conditional branching.
- Bounded loops.
- Parallel execution and synchronization.
- Exception handling.
- Subworkflows.
- Successful and unsuccessful termination.

## 4.2. Capability model

A capability describes a reusable operation with a defined interface and execution contract.

\[
c=\langle id,I,O,Pre,Post,Impl\rangle
\]

| Attribute | Meaning |
|---|---|
| \(id\) | Capability identifier |
| \(I\) | Typed input slots |
| \(O\) | Typed output slots |
| \(Pre\) | Preconditions |
| \(Post\) | Postconditions |
| \(Impl\) | Implementation binding |

For example:

```yaml
capability:
  name: FileLocalization

  inputs:
    - name: issue
      type: Issue
      required: true

    - name: candidates
      type: List<SourceFile>
      required: true

    - name: analysis
      type: AnalysisReport
      required: false

  outputs:
    - name: selectedFile
      type: SourceFile

  implementation: LLMInvocation
```

An important distinction in your existing study guide is worth preserving. A state determines when an operation executes. A capability determines what that operation does.

Multiple states can reuse the same capability with different configurations.

## 4.3. Reasoning model

Reasoning strategies should be first-class model elements because changing how an agent approaches a problem can substantially affect its performance.

Possible strategies include:

| Strategy | Behaviour |
|---|---|
| Direct | Produce an answer in one invocation |
| Decomposition | Divide the task into smaller subtasks |
| Plan-and-execute | Construct and follow a plan |
| ReAct | Alternate reasoning, actions and observations |
| Reflection | Evaluate and revise a proposed solution |
| Multi-candidate | Generate and compare alternative solutions |
| Evidence-based | Require supporting evidence for decisions |

For example:

```yaml
reasoningStrategy:
  name: EvidenceBasedLocalization
  type: MultiCandidate

  candidateCount: 3

  evaluationCriteria:
    - issueRelevance
    - dependencyEvidence
    - rootCauseEvidence

  selectionPolicy: HighestScore
```

The metamodel describes the observable reasoning procedure, its inputs, intermediate artifacts, and selection criteria. It does not require access to the LLM's private internal reasoning.

A reasoning strategy can be implemented as a reusable subworkflow.

## 4.4. Instruction model

Prompts should be structured, versioned model elements.

\[
p=\langle role,objective,variables,constraints,schema\rangle
\]

For example:

```yaml
prompt:
  id: localizationPrompt
  version: 1

  role: Software debugging expert

  objective: Identify the defective source file

  variables:
    - issue
    - candidateFiles

  constraints:
    - Select an existing file
    - Provide supporting evidence

  outputSchema: LocalizationResult
```

Evolution can modify individual instruction components while preserving their interface.

For example, a transformation can introduce the requirement to investigate shared implementation functions before selecting a file.

## 4.5. Context model

Context management deserves its own metamodel because the information available to an agent may differ from the information the LLM receives.

\[
X=\langle Sources,Selection,Ranking,Assembly,Limit\rangle
\]

```yaml
contextPolicy:
  name: LocalizationContext

  sources:
    - issue
    - searchResults
    - analysisReport

  selection:
    strategy: TopK
    k: 5

  ranking:
    strategy: SemanticSimilarity

  assembly:
    order:
      - issue
      - analysisReport
      - searchResults

  tokenLimit: 8000
```

Possible context transformations include:

- Adding dependency information.
- Changing retrieval strategies.
- Introducing context summarization.
- Removing irrelevant observations.
- Changing context ordering.
- Adjusting token allocation.

These changes can occur without modifying the workflow.

## 4.6. Memory model

The memory model determines what information the harness retains and how it can be accessed.

\[
K=\langle Stores,Read,Write,Retention,Update\rangle
\]

| Memory type | Example |
|---|---|
| Working memory | Current task information |
| Episodic memory | Previous execution experiences |
| Semantic memory | Repository knowledge |
| Procedural memory | Reusable solution strategies |
| Failure memory | Unsuccessful attempts |

For example:

```yaml
memory:
  name: RepairHistory
  type: Episodic
  scope: CurrentTask

  writeOn:
    - ValidationFailure

  readBy:
    - WritePatch

  retention:
    maximumEntries: 5

  updatePolicy: Append
```

The distinction between context and memory is essential.

**Memory determines what the agent retains. Context determines what the LLM sees during a particular invocation.**

## 4.7. Tool model

Each tool should have an explicit interface and behavioural contract.

```yaml
tool:
  name: RunTests
  version: 1

  inputs:
    - repository: Repository
    - patch: Patch

  outputs:
    - result: TestReport

  permissions:
    - ReadRepository
    - ExecuteTests

  timeoutSeconds: 120
  sideEffects: TemporaryWorkspace
```

Tool evolution may involve introducing, replacing, removing, or reconfiguring tools.

The metamodel should also capture tool availability, permissions, costs, timeouts, and failure conditions.

## 4.8. Decision model

Decision policies determine what the agent should do under specific conditions.

\[
d=\langle condition,action,priority\rangle
\]

For example:

| Condition | Action |
|---|---|
| Validation succeeds | Deliver |
| Validation fails and budget remains | Revise patch |
| Validation fails and budget is exhausted | Fail |
| Tool execution times out | Invoke recovery policy |

These policies can be represented using decision tables, guarded transitions, or a restricted expression language.

Keeping decision policies explicit makes them independently analysable and evolvable.

## 4.9. Resource model

The resource model specifies both global limits and local allocation policies.

```yaml
resourcePolicy:
  global:
    maxLLMCalls: 20
    maxTokens: 50000
    maxExecutionTimeSeconds: 600

  allocation:
    analysis: 0.30
    localization: 0.20
    repair: 0.35
    validation: 0.15

  exhaustionPolicy: GracefulTermination
```

Evolution can redistribute resources among operations while preserving the overall budget.

This is particularly useful for fair experimental comparisons.

## 4.10. Governance model

The governance model captures constraints that apply across the harness.

Examples include:

- Permitted tool operations.
- Human approval requirements.
- Protected files and directories.
- Output validation.
- Audit logging.
- Data confidentiality.
- Execution isolation.
- Mandatory monitoring.

Some governance constraints should be designated as immutable during evolution. Otherwise, a transformation could improve measured performance simply by removing an important restriction.

# 5. How these models work together

The following diagram represents a simplified Ecore-style metamodel.

```mermaid
classDiagram
    class Harness {
        id
        version
    }

    class Workflow
    class State {
        name
    }
    class Transition {
        guard
    }
    class Capability {
        name
        implementation
    }
    class TypedSlot {
        name
        type
        required
    }
    class ReasoningStrategy
    class PromptTemplate
    class ContextPolicy
    class MemoryStore
    class Tool
    class DecisionPolicy
    class ResourcePolicy
    class GovernancePolicy

    Harness "1" *-- "1" Workflow
    Harness "1" *-- "1..*" Capability
    Harness "1" *-- "*" MemoryStore
    Harness "1" *-- "*" Tool
    Harness "1" *-- "*" DecisionPolicy
    Harness "1" *-- "1" ResourcePolicy
    Harness "1" *-- "1" GovernancePolicy

    Workflow "1" *-- "1..*" State
    Workflow "1" *-- "*" Transition
    Transition --> State : source
    Transition --> State : target
    Transition --> DecisionPolicy : governedBy

    State --> Capability : invokes
    State --> ReasoningStrategy : uses
    State --> PromptTemplate : configuredBy
    State --> ContextPolicy : observesThrough

    Capability *-- TypedSlot
    Capability --> Tool : requires
    ContextPolicy --> MemoryStore : reads
    Capability --> MemoryStore : updates
```

This is a conceptual metamodel. A complete Ecore implementation would additionally require containment relationships for reusable strategies and templates, concrete data types, binding specifications, and formal constraints.

# 6. Where does this fit within MDE?

We can organize the approach using the standard four modelling levels.

| Level | Representation | Example |
|---|---|---|
| M3 | Meta-metamodel | Ecore |
| M2 | Harness metamodel | State, Capability, ContextPolicy, MemoryStore |
| M1 | Concrete harness model | \(H_0,H_1,H_2\) |
| M0 | Runtime instances | Actual LLM calls, tool executions, observations and generated patches |

```mermaid
flowchart TD
    M3["M3 — Ecore"]
    M2["M2 — Harness metamodel"]
    M10["M1 — Harness H₀"]
    M11["M1 — Harness H₁"]
    M12["M1 — Harness H₂"]

    R0["M0 — Execution traces"]
    R1["M0 — Execution traces"]
    R2["M0 — Execution traces"]

    M3 --> M2
    M2 --> M10
    M2 --> M11
    M2 --> M12

    M10 -->|"Transformation 1"| M11
    M11 -->|"Transformation 2"| M12

    M10 --> R0
    M11 --> R1
    M12 --> R2

    style M3 fill:#e5e7eb
    style M2 fill:#dbeafe
    style M10 fill:#fef3c7
    style M11 fill:#fef3c7
    style M12 fill:#fef3c7
```

For the initial research scope, I recommend keeping M2 fixed and studying evolution at M1.

This gives every harness version a common language and allows systematic comparison.

# 7. Defining harness evolution

We can now formally define harness evolution from an MDE perspective.

### Definition 1. Harness model

Let \(MM_H\) be the harness metamodel. A harness model \(H\) is a model conforming to \(MM_H\).

\[
H\models MM_H
\]

Let \(\mathcal{H}\) denote the space of structurally and semantically valid harness models.

\[
\mathcal{H}=
\{H\mid H\models MM_H
\land Inv(H)\}
\]

where \(Inv(H)\) represents the required semantic invariants.

### Definition 2. Harness transformation

A harness transformation is a partial model-to-model transformation:

\[
\tau:\mathcal{H}\rightharpoonup\mathcal{H}
\]

A transformation is applicable when its preconditions hold.

\[
Pre_\tau(H_i)=true
\]

Its application produces a new harness model:

\[
H_{i+1}=\tau(H_i)
\]

The resulting model must satisfy its postconditions and the required invariants.

\[
Post_\tau(H_i,H_{i+1})
\land Inv(H_{i+1})
\]

### Definition 3. Harness evolution

**Harness evolution is the systematic modification of an AI agent's harness through a sequence of model transformations that preserve specified structural and semantic constraints.**

\[
\boxed{
H_0
\xrightarrow{\tau_1}
H_1
\xrightarrow{\tau_2}
H_2
\xrightarrow{\tau_3}
\cdots
\xrightarrow{\tau_n}
H_n
}
\]

where:

\[
\forall i\in\{0,\ldots,n\},\quad H_i\in\mathcal H
\]

Each transformation may modify one or several dimensions of the harness.

# 8. Taxonomy of harness evolution

This could become an important research contribution of your paper.

| Evolution category | Example transformation | Affected dimensions |
|---|---|---|
| Structural evolution | Insert an analysis state | \(W\) |
| Functional evolution | Introduce a new capability | \(C\) |
| Reasoning evolution | Introduce reflection | \(R\) |
| Instruction evolution | Refine a prompt | \(P\) |
| Context evolution | Introduce dependency retrieval | \(X\) |
| Memory evolution | Retain failed attempts | \(K\) |
| Tool evolution | Introduce a test runner | \(U\) |
| Policy evolution | Introduce conditional retries | \(D\) |
| Resource evolution | Redistribute token budgets | \(B\) |
| Governance evolution | Introduce output verification | \(G\) |
| Composite evolution | Introduce a complete validation loop | Multiple dimensions |

This classification also allows a systematic investigation of which aspects of a harness contribute most to agent effectiveness.

# 9. Defining reusable transformation operators

We can provide a library of primitive transformation operators.

| Dimension | Transformation operators |
|---|---|
| Workflow | `AddState`, `RemoveState`, `ReorderStates`, `AddTransition`, `IntroduceLoop` |
| Capability | `AddCapability`, `ReplaceCapability`, `BindCapability` |
| Reasoning | `ChangeStrategy`, `IntroduceReflection`, `IntroduceDecomposition` |
| Instructions | `RefinePrompt`, `AddConstraint`, `ChangeOutputSchema` |
| Context | `AddContextSource`, `ChangeRanking`, `IntroduceSummarization` |
| Memory | `AddMemoryStore`, `ChangeRetention`, `ChangeUpdatePolicy` |
| Tools | `RegisterTool`, `ReplaceTool`, `BindTool` |
| Decisions | `ChangeGuard`, `AddDecisionRule`, `ChangePriority` |
| Resources | `ChangeBudget`, `ReallocateResources` |
| Governance | `AddApprovalGate`, `RestrictPermission`, `AddMonitor` |

These operators can be composed into higher-level transformations.

For example:

\[
\begin{aligned}
\tau_{\text{Validation}}={}&
\tau_{\text{AddRetryPolicy}}
\circ\tau_{\text{AddTransitions}}\\
&\circ\tau_{\text{AddValidationState}}\\
&\circ\tau_{\text{AddCapability}}\\
&\circ\tau_{\text{RegisterTestTool}}
\end{aligned}
\]

The composition is applied from right to left.

A composite transformation should be committed atomically after validating the complete result. Individual intermediate edits may temporarily leave the model incomplete.

# 10. End-to-end running example

Let us apply this definition to your date-library example.

The defect occurs because `_normalize_day` accepts invalid calendar dates by rolling them into the following month. Both public operations depend on this shared implementation.

The initial agent may modify `parse_date` while leaving the underlying defect unresolved.

## Generation 0 — Initial harness

```mermaid
flowchart TD
    A["Intake"] --> B["Search"]
    B --> C["PickFile"]
    C --> D["ReadContext"]
    D --> E["WritePatch"]
    E --> F["Deliver"]

    style C fill:#fee2e2
    style F fill:#fee2e2
```

Observed limitations:

- The agent may select the file containing the visible symptom.
- The agent has no explicit root-cause analysis.
- The agent delivers its patch without validation.

## Generation 1 — Structural and reasoning evolution

Apply:

\[
H_1=\tau_{\text{IntroduceAnalysis}}(H_0)
\]

```mermaid
flowchart TD
    A["Intake"] --> B["Search"]
    B --> X["AnalyzeIssue"]
    X --> C["PickFile"]
    C --> D["ReadContext"]
    D --> E["WritePatch"]
    E --> F["Deliver"]

    style X fill:#bbf7d0,stroke:#15803d,stroke-width:3px
```

The transformation introduces:

- An analysis capability.
- A new workflow state.
- An analysis prompt.
- An `AnalysisReport` output.
- A context binding for `PickFile`.

Affected dimensions:

\[
\Delta_1=\{W,C,R,P,X\}
\]

## Generation 2 — Context and tool evolution

Suppose the agent still lacks sufficient evidence about shared functions.

Apply:

\[
H_2=\tau_{\text{DependencyContext}}(H_1)
\]

```mermaid
flowchart TD
    A["Intake"] --> B["Search"]
    B --> X["AnalyzeIssue"]
    X --> C["PickFile"]
    C --> D["ReadContext"]
    D --> E["WritePatch"]
    E --> F["Deliver"]

    T["FindCallers tool"] -.-> X
    K["Dependency information"] -.-> C

    style T fill:#bbf7d0,stroke:#15803d,stroke-width:3px
    style K fill:#bbf7d0,stroke:#15803d,stroke-width:3px
```

The workflow remains unchanged. The harness gains a tool and a richer context policy.

\[
\Delta_2=\{U,X\}
\]

This example demonstrates why workflow-level modelling alone is insufficient. Two harnesses can have identical workflow graphs and substantially different execution behaviour.

## Generation 3 — Validation and feedback evolution

Apply:

\[
H_3=\tau_{\text{IntroduceValidation}}(H_2)
\]

```mermaid
flowchart TD
    A["Intake"] --> B["Search"]
    B --> X["AnalyzeIssue"]
    X --> C["PickFile"]
    C --> D["ReadContext"]
    D --> E["WritePatch"]

    E --> V["ValidatePatch"]
    V --> Q{"Tests pass?"}

    Q -->|Yes| F["Deliver"]
    Q -->|No| R{"Budget available?"}

    R -->|Yes| M["Record failure"]
    M --> E
    R -->|No| Z["Fail"]

    style V fill:#bbf7d0,stroke:#15803d,stroke-width:3px
    style M fill:#bbf7d0,stroke:#15803d,stroke-width:3px
    style Q fill:#fef3c7
    style R fill:#fef3c7
    style Z fill:#fee2e2
```

This composite transformation introduces validation, feedback, failure memory, and bounded retries.

\[
\Delta_3=\{W,C,X,K,U,D,B\}
\]

The resulting harness can use test failures to revise its proposed patch.

# 11. How to ensure that evolution is valid

One of the strongest motivations for MDE is that a model transformation can be checked before executing an expensive LLM-based experiment.

I recommend organizing verification into three levels.

### Level 1. Structural correctness

- Every state references an existing capability.
- Every transition has a valid source and target.
- Every referenced tool exists.
- Every model element satisfies its multiplicity constraints.

### Level 2. Behavioural and data-flow correctness

- Every reachable operation receives its required inputs on every incoming execution path.
- Input and output types are compatible.
- Decision conditions cover all relevant outcomes.
- Every loop has a termination mechanism.
- Failure paths lead to defined recovery or termination behaviour.
- Context policies reference available information.

### Level 3. Operational and governance correctness

- Resource allocation respects global limits.
- Tool invocations respect permissions.
- Mandatory validation cannot be bypassed.
- Protected constraints remain unchanged.
- Memory access respects its scope.

For example, an OCL invariant could ensure that every operational state has an assigned capability.

```ocl
context OperationalState
inv CapabilityAssigned:
    not self.capability.oclIsUndefined()
```

An additional analysis can check data availability:

\[
RequiredInputs(s)\subseteq DefinitelyAvailable(s)
\]

Here, \(DefinitelyAvailable(s)\) represents the data guaranteed to exist whenever execution reaches state \(s\).

Structural conformance alone cannot establish this property. It requires control-flow and data-flow analysis.

# 12. Distinguishing evolution from improvement

This distinction is particularly important for your research.

A valid transformation can produce a worse-performing harness.

### Harness evolution

\[
H_{i+1}=\tau(H_i)
\]

### Harness improvement

Given a task distribution \(\mathcal D\), a fixed foundation model \(M\), and an evaluation budget \(B^*\), define:

\[
Q(H)=
\mathbb{E}_{t\sim\mathcal D,\omega}
[q(M,H,t,\omega;B^*)]
\]

where \(\omega\) captures execution randomness.

The improvement is:

\[
\Delta Q_i=Q(H_{i+1})-Q(H_i)
\]

| Condition | Interpretation |
|---|---|
| \(\Delta Q_i>0\) | Improvement |
| \(\Delta Q_i=0\) | Neutral evolution |
| \(\Delta Q_i<0\) | Regression |

In practice, these quantities must be estimated using repeated experiments and uncertainty intervals.

A harness may also improve along multiple objectives.

\[
\mathbf Q(H)=
\langle
Success,\ Reliability,\ Cost,\ Latency,\ Safety
\rangle
\]

This supports constrained optimization or Pareto-based selection when objectives conflict.

# 13. Feedback-driven harness evolution

Even with only one harness, we can define a complete evolution process.

```mermaid
flowchart TD
    H["Current harness Hᵢ"]
    H --> E["Execute on tasks"]
    E --> T["Collect execution traces"]
    T --> A["Analyze failures and performance"]
    A --> S["Select model transformation"]
    S --> C["Generate candidate harness"]
    C --> V{"Valid model?"}

    V -->|No| S
    V -->|Yes| Q["Evaluate candidate"]

    Q --> D{"Acceptance criteria met?"}
    D -->|Yes| N["Accept new version Hᵢ₊₁"]
    D -->|No| R["Retain current version"]

    N --> H
    R --> H

    style H fill:#dbeafe
    style C fill:#fef3c7
    style N fill:#bbf7d0
    style R fill:#fee2e2
```

At this stage, transformation selection can be performed manually, through rules, or through a search algorithm. We do not need to introduce a creator agent yet.

The evolution process should maintain a record of every transformation application.

\[
TA_i=
\langle
H_i,\tau_i,\theta_i,H'_i,e_i,v_i,d_i
\rangle
\]

where:

- \(H_i\) is the source harness.
- \(\tau_i\) is the applied transformation rule.
- \(\theta_i\) contains transformation parameters.
- \(H'_i\) is the candidate harness.
- \(e_i\) is the motivating evidence.
- \(v_i\) contains verification and evaluation results.
- \(d_i\) is the acceptance decision.

This provides traceability, reproducibility, and rollback.

# 14. Distinguishing runtime adaptation from harness evolution

I would also introduce this distinction explicitly in your formalization.

| Property | Runtime adaptation | Harness evolution |
|---|---|---|
| What changes? | Execution state | Harness model |
| Modelling level | M0 | M1 |
| Example | Retrying a failed patch | Introducing a retry policy |
| Memory example | Recording a failed attempt | Introducing failure memory |
| Context example | Selecting five relevant files | Changing the retrieval strategy |
| Workflow example | Following an existing branch | Introducing a new branch |
| Persistent model change | No | Yes |

For a runtime configuration \(\sigma\):

\[
\langle H,\sigma_i\rangle
\longrightarrow
\langle H,\sigma_{i+1}\rangle
\]

For harness evolution:

\[
H_i\xrightarrow{\tau}H_{i+1}
\]

This distinction prevents ordinary agent execution from being classified as harness evolution.

# 15. My recommendation for your MD-RHE research

I would organize the theoretical foundation around five contributions.

| Contribution | Purpose |
|---|---|
| **C1. Harness metamodel** | Represent the interconnected dimensions of AI agent harnesses |
| **C2. Execution semantics** | Define how harness models produce observable agent behaviour |
| **C3. Transformation language** | Define reusable and composable harness modifications |
| **C4. Verification framework** | Check structural, behavioural, resource and governance constraints |
| **C5. Evolution framework** | Support feedback-driven modification, evaluation, versioning and rollback |

The central research hypothesis at this stage could be:

> Representing AI agent harnesses as explicit, executable models and evolving them through verifiable model transformations enables more systematic, reliable, and traceable harness improvement.

This remains a hypothesis to evaluate empirically.

My strongest recommendation is to establish **harness engineering as an independent model-driven engineering problem**. Once this foundation is established, the creator and executor can both be represented as specializations of the same general harness metamodel. Recursive evolution can then build on a common transformation language, execution semantics, and verification framework.