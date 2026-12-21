"""Single source of truth for the fixed harness metamodel MM.

The specification below is turned into Ecore packages (see ``ecore.py``) and is
also used directly by the conformance checker.  Every class belongs to exactly
one of the ten harness dimensions W,C,R,P,X,K,U,D,B,G and therefore to one of
the four views (Behaviour, Information, Capability, Operations).

Notation follows the paper: H = (W,C,R,P,X,K,U,D,B,G).  In code we use the
qualified view names ``Behaviour``/``Information``/``Capability``/``Operations``
and ``ResourceBudget`` for B to avoid the B (behaviour) / B (budget) ambiguity.
"""
from __future__ import annotations

from dataclasses import dataclass, field

MM_NAME = "harness"
MM_VERSION = "1.0"
MM_NSURI = f"http://mdahe.org/harness/{MM_VERSION}"

UNBOUNDED = -1

# dimension -> view
DIMENSION_VIEW = {
    "W": "Behaviour", "R": "Behaviour", "D": "Behaviour",
    "P": "Information", "X": "Information", "K": "Information",
    "C": "Capability", "U": "Capability",
    "B": "Operations", "G": "Operations",
}
VIEWS = ("Behaviour", "Information", "Capability", "Operations")  # BICO order
VIEW_BIT = {v: i for i, v in enumerate(VIEWS)}
DIMENSIONS_10 = ("W", "C", "R", "P", "X", "K", "U", "D", "B", "G")  # ten-bit order


@dataclass(frozen=True)
class Attr:
    type: str               # EString | EInt | EBoolean | EDouble | enum name
    lower: int = 0
    upper: int = 1          # -1 = unbounded (multi-valued)
    default: object = None


@dataclass(frozen=True)
class Ref:
    target: str
    lower: int = 0
    upper: int = 1
    containment: bool = False


@dataclass(frozen=True)
class ClassSpec:
    name: str
    dimension: str | None   # None for the root
    attrs: dict[str, Attr] = field(default_factory=dict)
    refs: dict[str, Ref] = field(default_factory=dict)
    doc: str = ""

    @property
    def view(self) -> str | None:
        return DIMENSION_VIEW.get(self.dimension) if self.dimension else None


ENUMS: dict[str, tuple[str, ...]] = {
    "StateKind": ("task", "choice", "success", "failure", "fork", "join"),
    "JoinPolicy": ("none", "all", "any"),
    "StrategyKind": ("direct", "plan_execute", "react", "reflection",
                     "multi_candidate", "evidence_based", "plan_review"),
    "HitPolicy": ("UNIQUE", "FIRST", "PRIORITY"),
    "Ranking": ("fifo", "recency", "priority", "newly_lost_first"),
    "Truncation": ("head", "tail", "middle"),
    "SourceKind": ("requirement", "report", "memory", "file", "tool_output", "doc"),
    "MemoryScope": ("epoch", "trajectory"),
    "UpdatePolicy": ("append", "replace", "upsert"),
    "Impl": ("llm", "tool", "builtin"),
    "GateKind": ("require_validation", "approval", "monitor"),
}

S, I, Bo = "EString", "EInt", "EBoolean"

CLASSES: dict[str, ClassSpec] = {c.name: c for c in [
    ClassSpec("Harness", None, {
        "name": Attr(S, 1), "version": Attr(I, 1, default=0),
    }, {
        "workflow": Ref("Workflow", 1, 1, True),
        "strategies": Ref("Strategy", 0, UNBOUNDED, True),
        "decisions": Ref("DecisionTable", 0, UNBOUNDED, True),
        "prompts": Ref("PromptTemplate", 0, UNBOUNDED, True),
        "contexts": Ref("ContextPolicy", 0, UNBOUNDED, True),
        "memories": Ref("MemoryStore", 0, UNBOUNDED, True),
        "schemas": Ref("ReportSchema", 0, UNBOUNDED, True),
        "capabilities": Ref("Capability", 1, UNBOUNDED, True),
        "tools": Ref("Tool", 0, UNBOUNDED, True),
        "budget": Ref("ResourceBudget", 1, 1, True),
        "governance": Ref("Governance", 1, 1, True),
    }, "Root of one harness version H."),
    # ---------------- Behaviour: W ----------------
    ClassSpec("Workflow", "W", {"name": Attr(S, 1)}, {
        "states": Ref("State", 1, UNBOUNDED, True),
        "transitions": Ref("Transition", 0, UNBOUNDED, True),
        "initial": Ref("State", 1, 1),
    }, "Finite control (restricted SCXML profile)."),
    ClassSpec("State", "W", {
        "name": Attr(S, 1), "kind": Attr("StateKind", 1, default="task"),
        "maxVisits": Attr(I, 0, default=1), "joinPolicy": Attr("JoinPolicy", 0, default="none"),
    }, {
        "capability": Ref("Capability"), "prompt": Ref("PromptTemplate"),
        "context": Ref("ContextPolicy"), "strategy": Ref("Strategy"),
        "decision": Ref("DecisionTable"),
    }),
    ClassSpec("Transition", "W", {"event": Attr(S, 1), "priority": Attr(I, 0, default=0)}, {
        "source": Ref("State", 1, 1), "target": Ref("State", 1, 1),
    }),
    # ---------------- Behaviour: R ----------------
    ClassSpec("Strategy", "R", {
        "name": Attr(S, 1), "kind": Attr("StrategyKind", 1, default="direct"),
        "candidates": Attr(I, 0, default=1), "selection": Attr(S, 0, default="first"),
    }, {}, "Observable strategy: only actions and records, never private reasoning."),
    # ---------------- Behaviour: D ----------------
    ClassSpec("DecisionTable", "D", {
        "name": Attr(S, 1), "hitPolicy": Attr("HitPolicy", 1, default="FIRST"),
        "defaultOutcome": Attr(S, 0),
    }, {
        "inputs": Ref("DecisionInput", 1, UNBOUNDED, True),
        "rules": Ref("DecisionRule", 1, UNBOUNDED, True),
    }, "DMN 1.5 decision-table profile with finite domains and explicit unknowns."),
    ClassSpec("DecisionInput", "D", {
        "name": Attr(S, 1), "source": Attr(S, 1), "domain": Attr(S, 1, UNBOUNDED),
    }),
    ClassSpec("DecisionRule", "D", {
        "conditions": Attr(S, 1, UNBOUNDED), "outcome": Attr(S, 1), "priority": Attr(I, 0, default=0),
    }),
    # ---------------- Information: P ----------------
    ClassSpec("PromptTemplate", "P", {
        "name": Attr(S, 1), "role": Attr(S, 1), "version": Attr(I, 1, default=1),
        "text": Attr(S, 1), "outputSchema": Attr(S, 1),
    }, {"variables": Ref("TemplateVar", 0, UNBOUNDED, True)}),
    ClassSpec("TemplateVar", "P", {
        "name": Attr(S, 1), "type": Attr(S, 1), "required": Attr(Bo, 0, default=True),
    }, {"source": Ref("ContextSource")}),
    # ---------------- Information: X ----------------
    ClassSpec("ContextPolicy", "X", {
        "name": Attr(S, 1), "tokenLimit": Attr(I, 1), "reserveTokens": Attr(I, 0, default=0),
        "ranking": Attr("Ranking", 0, default="priority"), "truncation": Attr("Truncation", 0, default="tail"),
    }, {"sources": Ref("ContextSource", 0, UNBOUNDED, True)}),
    ClassSpec("ContextSource", "X", {
        "name": Attr(S, 1), "kind": Attr("SourceKind", 1), "field": Attr(S, 0, default=""),
        "priority": Attr(I, 0, default=0), "scope": Attr(S, 0, default="public"),
    }, {"schema": Ref("ReportSchema"), "memory": Ref("MemoryStore")}),
    ClassSpec("ReportSchema", "X", {"name": Attr(S, 1), "version": Attr(I, 1, default=1)}, {
        "fields": Ref("SchemaField", 1, UNBOUNDED, True),
    }, "Versioned public interface consumed by context sources and memory."),
    ClassSpec("SchemaField", "X", {"name": Attr(S, 1), "type": Attr(S, 1), "path": Attr(S, 1)}),
    # ---------------- Information: K ----------------
    ClassSpec("MemoryStore", "K", {
        "name": Attr(S, 1), "scope": Attr("MemoryScope", 1, default="trajectory"),
        "keyField": Attr(S, 1), "retention": Attr(I, 1, default=100),
        "expiryEpochs": Attr(I, 0, default=0), "dedup": Attr(Bo, 0, default=True),
        "updatePolicy": Attr("UpdatePolicy", 0, default="upsert"),
        "schemaVersion": Attr(I, 1, default=1), "writeOn": Attr(S, 0, UNBOUNDED),
    }, {"schema": Ref("ReportSchema")}),
    # ---------------- Capability: C ----------------
    ClassSpec("Capability", "C", {
        "name": Attr(S, 1), "impl": Attr("Impl", 1), "effects": Attr(S, 0, UNBOUNDED),
        "pre": Attr(S, 0, default="true"), "post": Attr(S, 0, default="true"),
        "operation": Attr(S, 1),
    }, {
        "inputs": Ref("Port", 0, UNBOUNDED, True), "outputs": Ref("Port", 0, UNBOUNDED, True),
        "tool": Ref("Tool"),
    }),
    ClassSpec("Port", "C", {"name": Attr(S, 1), "type": Attr(S, 1), "required": Attr(Bo, 0, default=True)}),
    # ---------------- Capability: U ----------------
    ClassSpec("Tool", "U", {
        "name": Attr(S, 1), "protocol": Attr(S, 1), "version": Attr(I, 1, default=1),
        "adapter": Attr(S, 1), "timeoutSec": Attr(I, 0, default=600),
        "failureTypes": Attr(S, 0, UNBOUNDED), "permissions": Attr(S, 0, UNBOUNDED),
        "deprecated": Attr(Bo, 0, default=False),
    }),
    # ---------------- Operations: B ----------------
    ClassSpec("ResourceBudget", "B", {
        "maxLLMCalls": Attr(I, 1), "maxTokens": Attr(I, 1), "maxToolCalls": Attr(I, 1),
        "maxTestRuns": Attr(I, 1), "maxWallSec": Attr(I, 1),
    }, {
        "allocations": Ref("Allocation", 0, UNBOUNDED, True),
        "exhaustionState": Ref("State"),
    }),
    ClassSpec("Allocation", "B", {
        "phase": Attr(S, 1), "llmCalls": Attr(I, 0, default=0), "testRuns": Attr(I, 0, default=0),
        "reserved": Attr(Bo, 0, default=False),
    }),
    # ---------------- Operations: G ----------------
    ClassSpec("Governance", "G", {
        "permissions": Attr(S, 0, UNBOUNDED), "writeScope": Attr(S, 0, UNBOUNDED),
        "audit": Attr(Bo, 0, default=True),
    }, {"gates": Ref("Gate", 0, UNBOUNDED, True)}),
    ClassSpec("Gate", "G", {"name": Attr(S, 1), "kind": Attr("GateKind", 1)}, {
        "guarded": Ref("State", 1, 1), "validator": Ref("State", 1, 1),
    }, "Mandatory gate: every path into `guarded` must visit `validator`."),
]}


def classes_of_view(view: str) -> list[str]:
    return [c.name for c in CLASSES.values() if c.view == view]


def classes_of_dimension(dim: str) -> list[str]:
    return [c.name for c in CLASSES.values() if c.dimension == dim]


def mask4_to_mask10(mask4: str) -> str:
    """Map a BICO bit string to the W,C,R,P,X,K,U,D,B,G ten-bit string."""
    assert len(mask4) == 4 and set(mask4) <= {"0", "1"}
    bit = {v: mask4[VIEW_BIT[v]] for v in VIEWS}
    return "".join(bit[DIMENSION_VIEW[d]] for d in DIMENSIONS_10)


def mask10_dims(mask10: str) -> set[str]:
    return {d for d, b in zip(DIMENSIONS_10, mask10) if b == "1"}
