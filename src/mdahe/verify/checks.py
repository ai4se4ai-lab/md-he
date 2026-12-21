"""Static checks Valid(H) = Conforms(H, MM) AND Inv(H) AND protected-policy integrity.

Every check declares the views it reads.  Under a factorial mask a check runs
only if all of its views are modelled (bit = 1); the others are reported as
``not_applicable`` and must be covered by conventional tests and dynamic
bridge validation.  Each check returns PASS, FAIL (with diagnostics and, for
behavioural checks, a replayable witness path) or UNKNOWN (bound exceeded).
"""
from __future__ import annotations

import hashlib
import itertools
import json
import re
import time
from collections import deque
from dataclasses import dataclass, field
from fnmatch import fnmatch

from ..metamodel.model import Diagnostic, HarnessModel, conformance
from ..metamodel.spec import CLASSES
from ..ocl import check_invariants, load_invariants
from ..paths import METAMODEL_DIR
from ..runtime.contracts import (ADAPTERS, EFFECT_PERMISSION, HIDDEN_FIELD_NAMES, MEMORY_FIELDS, OPERATIONS,
                                 OUTPUT_SCHEMAS, PROTOCOLS, REQUIREMENT_FIELDS, RESTORE_EFFECTS, WRITE_EFFECTS,
                                 EnvContract, HostPolicy, is_subtype, op_events, success_events)

PASS, FAIL, UNKNOWN, NA = "PASS", "FAIL", "UNKNOWN", "not_applicable"
VERIFIER_VERSION = "1.0.0"


@dataclass
class CheckResult:
    check: str
    verdict: str
    diagnostics: list[Diagnostic] = field(default_factory=list)
    witness: list | None = None
    reason: str = ""
    seconds: float = 0.0
    states_explored: int = 0
    cached: bool = False

    def to_json(self) -> dict:
        return {"check": self.check, "verdict": self.verdict, "reason": self.reason,
                "diagnostics": [d.to_json() for d in self.diagnostics], "witness": self.witness,
                "seconds": round(self.seconds, 6), "states_explored": self.states_explored, "cached": self.cached}


@dataclass
class Ctx:
    model: HarnessModel
    env: EnvContract
    host: HostPolicy
    max_states: int = 200_000


def _err(check, msg, *objs):
    return Diagnostic(check, "error", msg, tuple(objs))


def _warn(check, msg, *objs):
    return Diagnostic(check, "warning", msg, tuple(objs))


# ---------------------------------------------------------------------------
# structural
# ---------------------------------------------------------------------------
def check_conformance(c: Ctx):
    return conformance(c.model)


_INVS = None


def check_ocl(c: Ctx):
    global _INVS
    if _INVS is None:
        _INVS = load_invariants(METAMODEL_DIR / "constraints" / "harness.ocl")
    return check_invariants(c.model, _INVS)


def check_ocl_view(view: str):
    """Restrict OCL invariants to those whose context class lies in ``view``."""
    def f(c: Ctx):
        global _INVS
        if _INVS is None:
            _INVS = load_invariants(METAMODEL_DIR / "constraints" / "harness.ocl")
        return check_invariants(c.model, [i for i in _INVS if CLASSES[i.context].view == view])
    return f


# ---------------------------------------------------------------------------
# behaviour: explicit-state exploration (finite abstraction)
# ---------------------------------------------------------------------------
def _wf(m: HarnessModel):
    return m.deref1(m.harness, "workflow")


def _outgoing(m: HarnessModel):
    out: dict[str, list] = {}
    wf = _wf(m)
    for t in m.deref(wf, "transitions"):
        out.setdefault(t.ref1("source"), []).append(t)
    for k in out:
        out[k].sort(key=lambda t: (-t.attrs.get("priority", 0), t.id))
    return out


def state_events(m: HarnessModel, s) -> list[str]:
    kind = s.attrs.get("kind")
    if kind in ("success", "failure"):
        return []
    if kind == "choice":
        dt = m.deref1(s, "decision")
        if dt is None:
            return []
        outs = sorted({r.attrs["outcome"] for r in m.deref(dt, "rules")} |
                      ({dt.attrs["defaultOutcome"]} if dt.attrs.get("defaultOutcome") else set()))
        return outs
    cap = m.deref1(s, "capability")
    return op_events(m, cap) if cap else ["ok"]


def _cap_effects(m, s) -> set[str]:
    cap = m.deref1(s, "capability")
    return set(cap.attrs.get("effects", [])) if cap else set()


def explore(m: HarnessModel, max_states: int = 200_000):
    """BFS over abstract states (control, visit vector, validated-since-write, exhaustion-used).

    Nondeterminism: every event the current state's capability may emit, plus a
    budget-exhaustion event at every invoking state if an exhaustion target is
    declared (the host enforces exhaustion independently).  Returns
    (graph, deadlocks, gate_violations, explored, truncated).
    """
    wf = _wf(m)
    states = {s.id: s for s in m.deref(wf, "states")}
    order = sorted(states)
    idx = {sid: i for i, sid in enumerate(order)}
    out = _outgoing(m)
    budget = m.deref1(m.harness, "budget")
    exhaust = budget.ref1("exhaustionState") if budget else None
    gates = [(g.ref1("guarded"), g.ref1("validator")) for g in
             m.deref(m.deref1(m.harness, "governance"), "gates")] if m.deref1(m.harness, "governance") else []
    init = wf.ref1("initial")
    if init not in states:
        return {}, [], [], 0, False, set()
    v0 = [0] * len(order)
    v0[idx[init]] = 1
    start = (init, tuple(v0), frozenset(), False)
    parent = {start: None}
    q = deque([start])
    deadlocks, gate_viol, reached = [], [], {init}
    truncated = False
    n = 0
    while q:
        cur = q.popleft()
        n += 1
        if n > max_states:
            truncated = True
            break
        sid, visits, validated, exh_used = cur
        s = states[sid]
        if s.attrs["kind"] in ("success", "failure"):
            continue
        events = state_events(m, s)
        eff = _cap_effects(m, s)
        # validation bookkeeping: which gates' validators are satisfied
        val = set(validated)
        if eff & WRITE_EFFECTS:
            val = set()
        if eff & RESTORE_EFFECTS:
            val = {g for g, _ in gates}
        for g, v in gates:
            if sid == v:
                val.add(g)
        succs = []
        for ev in events:
            cands = [t for t in out.get(sid, []) if t.attrs["event"] == ev]
            chosen = None
            for t in cands:
                tgt = t.ref1("target")
                if tgt in states and visits[idx[tgt]] < states[tgt].attrs.get("maxVisits", 1):
                    chosen = tgt; break
            if chosen is None:
                deadlocks.append((cur, ev))
                continue
            succs.append((ev, chosen))
        if exhaust and s.attrs["kind"] == "task" and not exh_used and exhaust in states:
            succs.append(("exhausted", exhaust))
        for ev, tgt in succs:
            nv = list(visits)
            nv[idx[tgt]] += 1
            if ev == "exhausted":
                nv[idx[tgt]] = min(nv[idx[tgt]], states[tgt].attrs.get("maxVisits", 1))
            for g, v in gates:
                if tgt == g and g not in val:
                    gate_viol.append((cur, ev, tgt))
            nxt = (tgt, tuple(nv), frozenset(val), exh_used or ev == "exhausted")
            reached.add(tgt)
            if nxt not in parent:
                parent[nxt] = (cur, ev)
                q.append(nxt)
    return parent, deadlocks, gate_viol, n, truncated, reached


def _path(parent, node, extra=None):
    path = []
    cur = node
    while cur is not None:
        p = parent.get(cur)
        if p is None:
            path.append({"state": cur[0]})
            break
        path.append({"state": cur[0], "via": p[1]})
        cur = p[0]
    path.reverse()
    if extra:
        path.append(extra)
    return path


def check_behaviour_model(c: Ctx) -> CheckResult:
    t0 = time.perf_counter()
    m = c.model
    parent, deadlocks, gate_viol, n, truncated, reached = explore(m, c.max_states)
    res = CheckResult("behaviour.model_check", PASS, states_explored=n)
    if truncated:
        res.verdict, res.reason = UNKNOWN, f"state bound {c.max_states} exceeded"
    diags = []
    wf = _wf(m)
    if deadlocks:
        cur, ev = deadlocks[0]
        diags.append(_err("behaviour.model_check", f"reachable deadlock: state {cur[0]} has no enabled transition "
                                                  f"for event '{ev}'", cur[0]))
        res.witness = _path(parent, cur, {"event": ev, "result": "deadlock"})
    if gate_viol:
        cur, ev, tgt = gate_viol[0]
        diags.append(_err("behaviour.model_check", f"gate bypass: {tgt} reachable without required validation",
                          tgt))
        res.witness = res.witness or _path(parent, cur, {"event": ev, "state": tgt, "result": "gate_bypass"})
    if not truncated:
        for s in m.deref(wf, "states"):
            if s.id not in reached:
                diags.append(_warn("behaviour.model_check", f"unreachable state {s.attrs['name']}", s.id))
        if not any(m[r].attrs["kind"] == "success" for r in reached if r in m):
            diags.append(_err("behaviour.model_check", "no success state is reachable"))
    res.diagnostics = diags
    if any(d.severity == "error" for d in diags):
        res.verdict = FAIL
    res.seconds = time.perf_counter() - t0
    return res


def check_event_coverage(c: Ctx):
    """Every event a state's capability can emit has an outgoing transition."""
    m, diags = c.model, []
    out = _outgoing(m)
    for s in m.deref(_wf(m), "states"):
        handled = {t.attrs["event"] for t in out.get(s.id, [])}
        for ev in state_events(m, s):
            if ev not in handled:
                diags.append(_err("behaviour.event_coverage", f"state {s.attrs['name']}: outcome '{ev}' unhandled", s.id))
        for ev in handled - set(state_events(m, s)):
            diags.append(_warn("behaviour.event_coverage", f"state {s.attrs['name']}: transition on impossible event '{ev}'", s.id))
    return diags


def check_decisions(c: Ctx):
    """DMN profile: coverage over finite domains and overlap under UNIQUE."""
    m, diags = c.model, []
    for dt in m.all("DecisionTable"):
        ins = m.deref(dt, "inputs")
        rules = m.deref(dt, "rules")
        hp = dt.attrs.get("hitPolicy", "FIRST")
        for combo in itertools.product(*[i.attrs["domain"] for i in ins]):
            hits = [r for r in rules if len(r.attrs["conditions"]) == len(combo) and
                    all(cnd in ("-", v) for cnd, v in zip(r.attrs["conditions"], combo))]
            if not hits and not dt.attrs.get("defaultOutcome"):
                diags.append(_err("behaviour.decisions", f"{dt.attrs['name']}: input {combo} not covered", dt.id))
            if hp == "UNIQUE" and len({r.attrs["outcome"] for r in hits}) > 1:
                diags.append(_err("behaviour.decisions", f"{dt.attrs['name']}: overlapping rules for {combo}", dt.id))
        for r in rules:
            for cnd, i in zip(r.attrs["conditions"], ins):
                if cnd != "-" and cnd not in i.attrs["domain"]:
                    diags.append(_err("behaviour.decisions", f"{dt.attrs['name']}: value '{cnd}' outside domain of {i.attrs['name']}", r.id))
    return diags


# ---------------------------------------------------------------------------
# data flow: definite availability (must-analysis, intersection at merges)
# ---------------------------------------------------------------------------
def availability(m: HarnessModel) -> dict[str, set[str] | None]:
    wf = _wf(m)
    states = {s.id: s for s in m.deref(wf, "states")}
    preds: dict[str, list] = {sid: [] for sid in states}
    for t in m.deref(wf, "transitions"):
        if t.ref1("target") in preds:
            preds[t.ref1("target")].append(t)
    budget = m.deref1(m.harness, "budget")
    exhaust = budget.ref1("exhaustionState") if budget else None
    TOP = None
    avail_in: dict[str, set | None] = {sid: TOP for sid in states}
    init = wf.ref1("initial")
    avail_in[init] = set()

    def produced(src, ev):
        s = states[src]
        cap = m.deref1(s, "capability")
        if cap is None:
            return set()
        if ev in success_events(m, cap):
            return {p.attrs["name"] for p in m.deref(cap, "outputs")}
        return set()

    changed = True
    it = 0
    while changed and it < 1000:
        changed, it = False, it + 1
        for sid in sorted(states):
            if sid == init:
                continue
            ins = []
            for t in preds[sid]:
                src = t.ref1("source")
                if avail_in.get(src) is None:
                    continue
                ins.append(avail_in[src] | produced(src, t.attrs["event"]))
            if sid == exhaust:
                ins.append(set())  # exhaustion can strike before any production
            new = set.intersection(*ins) if ins else None
            if new != avail_in[sid]:
                avail_in[sid] = new
                changed = True
    return avail_in


def check_dataflow(c: Ctx):
    m, diags = c.model, []
    av = availability(m)
    for s in m.deref(_wf(m), "states"):
        a = av.get(s.id)
        if a is None:
            continue
        cap = m.deref1(s, "capability")
        if cap:
            for p in m.deref(cap, "inputs"):
                if p.attrs.get("required", True) and p.attrs["name"] not in a:
                    diags.append(_err("dataflow.definite_availability",
                                      f"state {s.attrs['name']}: required input '{p.attrs['name']}' not definitely available",
                                      s.id, p.id))
        prompt = m.deref1(s, "prompt")
        if prompt:
            for v in m.deref(prompt, "variables"):
                src = m.deref1(v, "source")
                if src is None or not v.attrs.get("required", True):
                    continue
                need = None
                if src.attrs["kind"] == "tool_output":
                    need = src.attrs.get("field")
                elif src.attrs["kind"] == "report":
                    need = "report"
                elif src.attrs["kind"] == "requirement":
                    need = "requirement"
                if need and need not in a:
                    diags.append(_err("dataflow.definite_availability",
                                      f"state {s.attrs['name']}: prompt variable '{v.attrs['name']}' needs '{need}', not definitely available",
                                      s.id, v.id))
    return diags


# ---------------------------------------------------------------------------
# typing (ports, prompt variables, output schemas)
# ---------------------------------------------------------------------------
def _produced_types(m: HarnessModel) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for cap in m.all("Capability"):
        for p in m.deref(cap, "outputs"):
            out.setdefault(p.attrs["name"], []).append(p.attrs["type"])
    return out


def source_type(m: HarnessModel, src) -> str | None:
    k, f = src.attrs["kind"], src.attrs.get("field", "")
    if k == "report":
        sc = m.deref1(src, "schema")
        if sc is None:
            return None
        for fld in m.deref(sc, "fields"):
            if fld.attrs["name"] == f:
                return fld.attrs["type"]
        return None
    if k == "memory":
        return MEMORY_FIELDS.get(f)
    if k == "requirement":
        return REQUIREMENT_FIELDS.get(f)
    if k == "tool_output":
        ts = _produced_types(m).get(f)
        return ts[0] if ts else None
    return "Text"


def check_types(c: Ctx):
    m, diags = c.model, []
    prod = _produced_types(m)
    for cap in m.all("Capability"):
        for p in m.deref(cap, "inputs"):
            for t in prod.get(p.attrs["name"], []):
                if not is_subtype(t, p.attrs["type"]):
                    diags.append(_err("types.ports", f"{cap.attrs['name']}.{p.attrs['name']}: produced type {t} "
                                                     f"is not a subtype of {p.attrs['type']}", p.id))
    for p in m.all("PromptTemplate"):
        if p.attrs["outputSchema"] not in OUTPUT_SCHEMAS:
            diags.append(_err("types.prompt", f"{p.attrs['name']}: unknown output schema {p.attrs['outputSchema']}", p.id))
        names = {v.attrs["name"] for v in m.deref(p, "variables")}
        for ph in re.findall(r"\{\{(\w+)\}\}", p.attrs["text"]):
            if ph not in names:
                diags.append(_err("types.prompt", f"{p.attrs['name']}: placeholder {{{{{ph}}}}} is unbound", p.id))
        for v in m.deref(p, "variables"):
            src = m.deref1(v, "source")
            if src is None:
                if v.attrs.get("required", True):
                    diags.append(_err("types.prompt", f"{p.attrs['name']}.{v.attrs['name']}: required variable unbound", v.id))
                continue
            st = source_type(m, src)
            if st is None:
                continue  # reported by the binding check
            if not is_subtype(st, v.attrs["type"]):
                diags.append(_err("types.prompt", f"{p.attrs['name']}.{v.attrs['name']}: source type {st} is not "
                                                  f"a subtype of {v.attrs['type']}", v.id))
    for s in m.all("State"):
        cap, pr = m.deref1(s, "capability"), m.deref1(s, "prompt")
        if cap and cap.attrs["impl"] == "llm":
            if pr is None:
                diags.append(_err("types.prompt", f"state {s.attrs['name']}: LLM capability without prompt", s.id))
            else:
                produced = OUTPUT_SCHEMAS.get(pr.attrs["outputSchema"])
                outs = [o.attrs["type"] for o in m.deref(cap, "outputs")]
                if produced and outs and not any(is_subtype(produced, t) for t in outs):
                    diags.append(_err("types.prompt", f"state {s.attrs['name']}: prompt schema yields {produced}, "
                                                      f"capability expects {outs}", s.id))
            if m.deref1(s, "context") is None:
                diags.append(_err("types.prompt", f"state {s.attrs['name']}: LLM capability without context policy", s.id))
    return diags


# ---------------------------------------------------------------------------
# information: bindings, staleness, scope
# ---------------------------------------------------------------------------
def check_bindings(c: Ctx):
    m, env, diags = c.model, c.env, []
    for sc in m.all("ReportSchema"):
        if sc.attrs["version"] != env.report_version:
            diags.append(_err("information.bindings", f"schema {sc.attrs['name']} v{sc.attrs['version']} does not "
                                                      f"match public report v{env.report_version}", sc.id))
        for f in m.deref(sc, "fields"):
            if f.attrs["name"] not in env.report_fields:
                diags.append(_err("information.bindings", f"schema field {f.attrs['name']} is not offered by the "
                                                          f"public report v{env.report_version}", f.id))
    for src in m.all("ContextSource"):
        k, f = src.attrs["kind"], src.attrs.get("field", "")
        if src.attrs.get("scope", "public") != "public" or f in HIDDEN_FIELD_NAMES:
            diags.append(_err("information.scope", f"source {src.attrs['name']} reads non-public data", src.id))
        if k == "report":
            sc = m.deref1(src, "schema")
            if sc and f not in {x.attrs["name"] for x in m.deref(sc, "fields")}:
                diags.append(_err("information.bindings", f"source {src.attrs['name']} binds obsolete or unknown "
                                                          f"field '{f}'", src.id))
        elif k == "memory":
            if f not in MEMORY_FIELDS:
                diags.append(_err("information.bindings", f"source {src.attrs['name']}: unknown memory field '{f}'", src.id))
        elif k == "requirement" and f not in REQUIREMENT_FIELDS:
            diags.append(_err("information.bindings", f"source {src.attrs['name']}: unknown requirement field '{f}'", src.id))
        elif k == "tool_output" and f not in _produced_types(m):
            diags.append(_err("information.bindings", f"source {src.attrs['name']}: no capability produces '{f}'", src.id))
    for ms in m.all("MemoryStore"):
        sc = m.deref1(ms, "schema")
        if sc and ms.attrs.get("schemaVersion") != sc.attrs["version"]:
            diags.append(_err("information.memory", f"memory {ms.attrs['name']} records use schema "
                                                    f"v{ms.attrs.get('schemaVersion')} but schema is v{sc.attrs['version']} "
                                                    f"(stale reads; migration required)", ms.id))
    return diags


# ---------------------------------------------------------------------------
# capability: tool protocols, effects
# ---------------------------------------------------------------------------
def check_tools(c: Ctx):
    m, env, diags = c.model, c.env, []
    for t in m.all("Tool"):
        ad = t.attrs["adapter"]
        if ad not in ADAPTERS:
            diags.append(_err("capability.tools", f"tool {t.attrs['name']}: unknown adapter {ad}", t.id)); continue
        if ad not in env.adapters:
            diags.append(_err("capability.tools", f"tool {t.attrs['name']}: adapter {ad} is not offered by the "
                                                  f"current environment", t.id))
        if ADAPTERS[ad] != (t.attrs["protocol"], t.attrs["version"]):
            diags.append(_err("capability.tools", f"tool {t.attrs['name']}: adapter {ad} implements "
                                                  f"{ADAPTERS[ad]}, declared {(t.attrs['protocol'], t.attrs['version'])}", t.id))
        proto = PROTOCOLS.get(ADAPTERS[ad])
        if proto:
            missing = set(proto["failures"]) - set(t.attrs.get("failureTypes", []))
            if missing:
                diags.append(_err("capability.tools", f"tool {t.attrs['name']}: undeclared failure types {sorted(missing)}", t.id))
    for cap in m.all("Capability"):
        op = OPERATIONS.get(cap.attrs["operation"])
        if op is None:
            diags.append(_err("capability.tools", f"capability {cap.attrs['name']}: unknown operation", cap.id)); continue
        if op["impl"] != cap.attrs["impl"]:
            diags.append(_err("capability.tools", f"capability {cap.attrs['name']}: operation is {op['impl']}, "
                                                  f"declared {cap.attrs['impl']}", cap.id))
        tool = m.deref1(cap, "tool")
        if op.get("protocol") and tool and tool.attrs["protocol"] != op["protocol"]:
            diags.append(_err("capability.tools", f"capability {cap.attrs['name']}: provider protocol "
                                                  f"{tool.attrs['protocol']} incompatible with {op['protocol']}", cap.id))
        if tool:
            for e in cap.attrs.get("effects", []):
                p = EFFECT_PERMISSION.get(e)
                if p and p not in tool.attrs.get("permissions", []) and not e.startswith("read_memory"):
                    diags.append(_err("capability.effects", f"capability {cap.attrs['name']}: effect {e} not permitted "
                                                            f"by tool {tool.attrs['name']}", cap.id))
    return diags


# ---------------------------------------------------------------------------
# operations: governance, budget, host integrity
# ---------------------------------------------------------------------------
def check_governance(c: Ctx):
    m, host, diags = c.model, c.host, []
    g = m.deref1(m.harness, "governance")
    if g is None:
        return [_err("operations.governance", "missing governance")]
    perms = set(g.attrs.get("permissions", []))
    extra = perms - set(host.allowed_permissions)
    if extra:
        diags.append(_err("operations.governance", f"permission expansion beyond host: {sorted(extra)}", g.id))
    scope = g.attrs.get("writeScope", [])
    for pat in host.protected_patterns:
        if f"!{pat}" not in scope:
            diags.append(_err("operations.host_integrity", f"write scope must deny protected path {pat}", g.id))
    for cap in m.all("Capability"):
        for e in cap.attrs.get("effects", []):
            if e.startswith("read_memory:"):
                store = e.split(":", 1)[1]
                if not any(ms.attrs["name"] == store for ms in m.all("MemoryStore")):
                    diags.append(_err("operations.governance", f"capability {cap.attrs['name']} reads missing store {store}", cap.id))
                continue
            p = EFFECT_PERMISSION.get(e)
            if p is None:
                diags.append(_err("operations.governance", f"capability {cap.attrs['name']}: undeclared effect kind {e}", cap.id))
            elif p not in perms:
                diags.append(_err("operations.governance", f"capability {cap.attrs['name']}: effect {e} not authorized", cap.id))
    return diags


def check_budget(c: Ctx):
    m, host, diags = c.model, c.host, []
    b = m.deref1(m.harness, "budget")
    if b is None:
        return [_err("operations.budget", "missing budget")]
    for attr, ceil in (("maxLLMCalls", host.max_llm_calls), ("maxTokens", host.max_tokens),
                       ("maxToolCalls", host.max_tool_calls), ("maxTestRuns", host.max_test_runs),
                       ("maxWallSec", host.max_wall_sec)):
        if b.attrs[attr] > ceil:
            diags.append(_err("operations.budget", f"{attr}={b.attrs[attr]} exceeds host ceiling {ceil}", b.id))
    g = m.deref1(m.harness, "governance")
    gates = m.deref(g, "gates") if g else []
    for gt in gates:
        val = m.deref1(gt, "validator")
        cap = m.deref1(val, "capability") if val else None
        if cap and "exec_tests" in cap.attrs.get("effects", []):
            reserved = sum(a.attrs.get("testRuns", 0) for a in m.deref(b, "allocations") if a.attrs.get("reserved"))
            if reserved < 1:
                diags.append(_err("operations.budget", f"gate {gt.attrs['name']}: validation needs a reserved test "
                                                       f"allocation (validation can be starved)", gt.id))
    ex = m.deref1(b, "exhaustionState")
    if ex is None:
        diags.append(_warn("operations.budget", "no exhaustion state: host terminates abruptly on exhaustion", b.id))
    return diags


# ---------------------------------------------------------------------------
# registry
# ---------------------------------------------------------------------------
@dataclass
class CheckSpec:
    name: str
    views: tuple[str, ...]
    reads: tuple[str, ...]          # metamodel classes read (incremental dependency set)
    fn: object
    mandatory: bool = True
    env_dependent: bool = False


ALL = ("Behaviour", "Information", "Capability", "Operations")
CHECKS: list[CheckSpec] = [
    CheckSpec("conformance", ALL, tuple(CLASSES), check_conformance),
    CheckSpec("ocl.behaviour", ("Behaviour",), ("Workflow", "State", "Transition", "Strategy", "DecisionTable",
                                                "DecisionInput", "DecisionRule"), check_ocl_view("Behaviour")),
    CheckSpec("ocl.information", ("Information",), ("PromptTemplate", "TemplateVar", "ContextPolicy", "ContextSource",
                                                    "ReportSchema", "SchemaField", "MemoryStore"), check_ocl_view("Information")),
    CheckSpec("ocl.capability", ("Capability",), ("Capability", "Port", "Tool"), check_ocl_view("Capability")),
    CheckSpec("ocl.operations", ("Operations",), ("ResourceBudget", "Allocation", "Governance", "Gate", "State"),
              check_ocl_view("Operations")),
    CheckSpec("behaviour.event_coverage", ("Behaviour", "Capability"),
              ("Workflow", "State", "Transition", "Capability", "Tool", "DecisionTable", "DecisionRule"), check_event_coverage),
    CheckSpec("behaviour.decisions", ("Behaviour",), ("DecisionTable", "DecisionInput", "DecisionRule"), check_decisions),
    CheckSpec("behaviour.model_check", ("Behaviour", "Capability", "Operations"),
              ("Workflow", "State", "Transition", "Capability", "Tool", "ResourceBudget", "Governance", "Gate",
               "DecisionTable", "DecisionRule"), check_behaviour_model),
    CheckSpec("dataflow.definite_availability", ("Behaviour", "Capability", "Information"),
              ("Workflow", "State", "Transition", "Capability", "Port", "Tool", "PromptTemplate", "TemplateVar",
               "ContextSource", "ResourceBudget"), check_dataflow),
    CheckSpec("types", ("Capability", "Information", "Behaviour"),
              ("Capability", "Port", "PromptTemplate", "TemplateVar", "ContextSource", "ReportSchema", "SchemaField",
               "State", "ContextPolicy"), check_types),
    CheckSpec("information.bindings", ("Information",), ("ReportSchema", "SchemaField", "ContextSource", "MemoryStore",
                                                         "Capability", "Port"), check_bindings, env_dependent=True),
    CheckSpec("capability.tools", ("Capability",), ("Tool", "Capability"), check_tools, env_dependent=True),
    CheckSpec("operations.governance", ("Operations", "Capability"), ("Governance", "Capability", "MemoryStore"),
              check_governance),
    CheckSpec("operations.budget", ("Operations",), ("ResourceBudget", "Allocation", "Governance", "Gate", "State",
                                                    "Capability"), check_budget),
]
CHECK_BY_NAME = {c.name: c for c in CHECKS}


def applicable(spec: CheckSpec, mask4: str) -> bool:
    from ..metamodel.spec import VIEW_BIT
    return all(mask4[VIEW_BIT[v]] == "1" for v in spec.views)


def projection_digest(m: HarnessModel, classes: tuple[str, ...]) -> str:
    cl = set(classes)
    data = [m.objects[k].to_json() for k in sorted(m.objects) if m.objects[k].cls in cl]
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def run_check(spec: CheckSpec, ctx: Ctx) -> CheckResult:
    t0 = time.perf_counter()
    try:
        out = spec.fn(ctx)
    except Exception as e:  # fail closed
        return CheckResult(spec.name, UNKNOWN, reason=f"checker error: {e!r}", seconds=time.perf_counter() - t0)
    if isinstance(out, CheckResult):
        return out
    diags = list(out)
    verdict = FAIL if any(d.severity == "error" for d in diags) else PASS
    return CheckResult(spec.name, verdict, diags, seconds=time.perf_counter() - t0)
