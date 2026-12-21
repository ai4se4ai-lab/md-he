"""Conventional (direct-edit) representation for views whose mask bit is 0.

A disabled view keeps the same capability, but it is maintained as ordinary
Python configuration (dict/list literals) with conventional checks:
syntax, a shape/type check (TypedDict-style key and type assertions) and the
harness test suite (dynamic smoke replay).  The text is parsed with
``ast.literal_eval`` per assignment, never executed.  The cross-view static
analyses of :mod:`mdahe.verify` are not applied to it.

The bridge lowers configuration to the same typed-graph objects as the DSL so
that one runtime executes every mask; this lowering performs no name
resolution or typing, so inconsistencies surface only dynamically.
"""
from __future__ import annotations

import ast
import pprint

from ..dsl.compiler import ROOT, Decls
from ..metamodel.model import HarnessModel, Obj, make_id

VIEW_MODULE = {"Behaviour": "behaviour.py", "Information": "information.py",
               "Capability": "capability.py", "Operations": "operations.py"}

HEADER = '''"""Harness configuration ({view} view) -- conventional representation.

Edit as ordinary Python literals.  Checked by `python -m mdahe check --conventional`
(syntax + shape) and by the harness test suite.
"""
'''


def _fmt(name: str, value) -> str:
    return f"{name} = " + pprint.pformat(value, width=100, sort_dicts=False) + "\n"


# ---------------------------------------------------------------------------
# model -> python
# ---------------------------------------------------------------------------
def to_python(m: HarnessModel, view: str) -> str:
    h = m.harness
    n = lambda oid: m[oid].attrs["name"] if oid else None
    out = [HEADER.format(view=view)]
    if view == "Behaviour":
        wf = m.deref1(h, "workflow")
        out.append(_fmt("HARNESS", {"name": h.attrs["name"], "version": h.attrs.get("version", 0)}))
        states = []
        for s in m.deref(wf, "states"):
            d = {"name": s.attrs["name"], "kind": s.attrs["kind"]}
            for r, k in (("capability", "cap"), ("prompt", "prompt"), ("context", "context"),
                         ("strategy", "strategy"), ("decision", "decision")):
                if s.ref1(r):
                    d[k] = n(s.ref1(r))
            if s.attrs.get("maxVisits", 1) != 1:
                d["visits"] = s.attrs["maxVisits"]
            if s.attrs.get("joinPolicy", "none") != "none":
                d["join"] = s.attrs["joinPolicy"]
            states.append(d)
        trans = []
        for t in m.deref(wf, "transitions"):
            row = [n(t.ref1("source")), t.attrs["event"], n(t.ref1("target"))]
            if t.attrs.get("priority", 0):
                row.append(t.attrs["priority"])
            trans.append(tuple(row))
        out.append(_fmt("WORKFLOW", {"name": wf.attrs["name"], "initial": n(wf.ref1("initial")),
                                     "states": states, "transitions": trans}))
        out.append(_fmt("STRATEGIES", [{"name": s.attrs["name"], "kind": s.attrs["kind"],
                                        "candidates": s.attrs.get("candidates", 1),
                                        "selection": s.attrs.get("selection", "first")}
                                       for s in m.deref(h, "strategies")]))
        out.append(_fmt("DECISIONS", [{"name": d.attrs["name"], "hit": d.attrs["hitPolicy"],
                                       "default": d.attrs.get("defaultOutcome"),
                                       "inputs": [{"name": i.attrs["name"], "source": i.attrs["source"],
                                                   "domain": list(i.attrs["domain"])} for i in m.deref(d, "inputs")],
                                       "rules": [{"name": r.id.split(".")[-1], "when": list(r.attrs["conditions"]),
                                                  "then": r.attrs["outcome"], "priority": r.attrs.get("priority", 0)}
                                                 for r in m.deref(d, "rules")]}
                                      for d in m.deref(h, "decisions")]))
    elif view == "Information":
        out.append(_fmt("SCHEMAS", [{"name": s.attrs["name"], "version": s.attrs["version"],
                                     "fields": [{"name": f.attrs["name"], "type": f.attrs["type"], "path": f.attrs["path"]}
                                                for f in m.deref(s, "fields")]} for s in m.deref(h, "schemas")]))
        out.append(_fmt("MEMORIES", [{"name": x.attrs["name"], "scope": x.attrs["scope"], "key": x.attrs["keyField"],
                                      "retention": x.attrs["retention"], "expiry": x.attrs.get("expiryEpochs", 0),
                                      "dedup": x.attrs.get("dedup", True), "update": x.attrs.get("updatePolicy", "upsert"),
                                      "schema": n(x.ref1("schema")), "schema_version": x.attrs.get("schemaVersion", 1),
                                      "write_on": list(x.attrs.get("writeOn", []))} for x in m.deref(h, "memories")]))
        ctxs = []
        for c in m.deref(h, "contexts"):
            srcs = []
            for s in m.deref(c, "sources"):
                d = {"name": s.attrs["name"], "kind": s.attrs["kind"], "field": s.attrs.get("field", ""),
                     "priority": s.attrs.get("priority", 0)}
                if s.ref1("schema"):
                    d["schema"] = n(s.ref1("schema"))
                if s.ref1("memory"):
                    d["store"] = n(s.ref1("memory"))
                if s.attrs.get("scope", "public") != "public":
                    d["scope"] = s.attrs["scope"]
                srcs.append(d)
            ctxs.append({"name": c.attrs["name"], "token_limit": c.attrs["tokenLimit"],
                         "reserve": c.attrs.get("reserveTokens", 0), "ranking": c.attrs.get("ranking", "priority"),
                         "truncation": c.attrs.get("truncation", "tail"), "sources": srcs})
        out.append(_fmt("CONTEXTS", ctxs))
        prompts = []
        for p in m.deref(h, "prompts"):
            vs = []
            for v in m.deref(p, "variables"):
                d = {"name": v.attrs["name"], "type": v.attrs["type"], "required": v.attrs.get("required", True)}
                src = m.get(v.ref1("source"))
                if src:
                    d["from"] = f"{m[m.container_of(src.id)[0]].attrs['name']}.{src.attrs['name']}"
                vs.append(d)
            prompts.append({"name": p.attrs["name"], "role": p.attrs["role"], "version": p.attrs["version"],
                            "output": p.attrs["outputSchema"], "variables": vs, "text": p.attrs["text"]})
        out.append(_fmt("PROMPTS", prompts))
    elif view == "Capability":
        out.append(_fmt("TOOLS", [{"name": t.attrs["name"], "protocol": t.attrs["protocol"], "version": t.attrs["version"],
                                   "adapter": t.attrs["adapter"], "timeout": t.attrs.get("timeoutSec", 600),
                                   "failures": list(t.attrs.get("failureTypes", [])),
                                   "permissions": list(t.attrs.get("permissions", [])),
                                   "deprecated": t.attrs.get("deprecated", False)} for t in m.deref(h, "tools")]))
        caps = []
        for c in m.deref(h, "capabilities"):
            d = {"name": c.attrs["name"], "op": c.attrs["operation"], "impl": c.attrs["impl"],
                 "effects": list(c.attrs.get("effects", [])),
                 "inputs": [(p.attrs["name"], p.attrs["type"], p.attrs.get("required", True)) for p in m.deref(c, "inputs")],
                 "outputs": [(p.attrs["name"], p.attrs["type"], p.attrs.get("required", True)) for p in m.deref(c, "outputs")]}
            if c.ref1("tool"):
                d["tool"] = n(c.ref1("tool"))
            caps.append(d)
        out.append(_fmt("CAPABILITIES", caps))
    elif view == "Operations":
        b = m.deref1(h, "budget")
        out.append(_fmt("BUDGET", {"llm_calls": b.attrs["maxLLMCalls"], "tokens": b.attrs["maxTokens"],
                                   "tool_calls": b.attrs["maxToolCalls"], "test_runs": b.attrs["maxTestRuns"],
                                   "wall_sec": b.attrs["maxWallSec"], "exhaust": n(b.ref1("exhaustionState")),
                                   "allocations": [{"phase": a.attrs["phase"], "llm_calls": a.attrs.get("llmCalls", 0),
                                                    "test_runs": a.attrs.get("testRuns", 0),
                                                    "reserved": a.attrs.get("reserved", False)}
                                                   for a in m.deref(b, "allocations")]}))
        g = m.deref1(h, "governance")
        out.append(_fmt("GOVERNANCE", {"permissions": list(g.attrs.get("permissions", [])),
                                       "write_scope": list(g.attrs.get("writeScope", [])),
                                       "audit": g.attrs.get("audit", True),
                                       "gates": [{"name": x.attrs["name"], "kind": x.attrs["kind"],
                                                  "guard": n(x.ref1("guarded")), "via": n(x.ref1("validator"))}
                                                 for x in m.deref(g, "gates")]}))
    return "\n".join(out)


# ---------------------------------------------------------------------------
# python -> decls (no execution)
# ---------------------------------------------------------------------------
class ConfigError(Exception):
    pass


def parse_literals(text: str) -> dict:
    try:
        tree = ast.parse(text)
    except SyntaxError as e:
        raise ConfigError(f"syntax error line {e.lineno}: {e.msg}") from None
    env = {}
    for node in tree.body:
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            continue  # docstring
        if not (isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)):
            raise ConfigError(f"line {node.lineno}: only NAME = <literal> assignments are allowed")
        try:
            env[node.targets[0].id] = ast.literal_eval(node.value)
        except ValueError:
            raise ConfigError(f"line {node.lineno}: value of {node.targets[0].id} is not a literal") from None
    return env


SHAPES = {
    "Behaviour": {"HARNESS": dict, "WORKFLOW": dict, "STRATEGIES": list, "DECISIONS": list},
    "Information": {"SCHEMAS": list, "MEMORIES": list, "CONTEXTS": list, "PROMPTS": list},
    "Capability": {"TOOLS": list, "CAPABILITIES": list},
    "Operations": {"BUDGET": dict, "GOVERNANCE": dict},
}
REQUIRED_KEYS = {
    "state": {"name", "kind"}, "context": {"name", "token_limit", "sources"}, "source": {"name", "kind"},
    "prompt": {"name", "role", "version", "output", "variables", "text"}, "tool": {"name", "protocol", "version", "adapter"},
    "cap": {"name", "op", "impl", "inputs", "outputs"},
}


def shape_check(view: str, env: dict) -> list[str]:
    """Conventional type/shape checks (what a TypedDict + mypy setup would catch)."""
    errs = []
    for k, t in SHAPES[view].items():
        if k not in env:
            errs.append(f"missing {k}")
        elif not isinstance(env[k], t):
            errs.append(f"{k} must be {t.__name__}")
    if errs:
        return errs
    if view == "Behaviour":
        for s in env["WORKFLOW"].get("states", []):
            if not isinstance(s, dict) or not REQUIRED_KEYS["state"] <= set(s):
                errs.append(f"state entry malformed: {s!r}"[:120])
        for t in env["WORKFLOW"].get("transitions", []):
            if not isinstance(t, (tuple, list)) or len(t) not in (3, 4):
                errs.append(f"transition malformed: {t!r}"[:120])
    if view == "Information":
        for c in env["CONTEXTS"]:
            if not REQUIRED_KEYS["context"] <= set(c):
                errs.append(f"context malformed: {c.get('name')}")
            for s in c.get("sources", []):
                if not REQUIRED_KEYS["source"] <= set(s):
                    errs.append(f"source malformed in {c.get('name')}")
        for p in env["PROMPTS"]:
            if not REQUIRED_KEYS["prompt"] <= set(p):
                errs.append(f"prompt malformed: {p.get('name')}")
    if view == "Capability":
        for t in env["TOOLS"]:
            if not REQUIRED_KEYS["tool"] <= set(t):
                errs.append(f"tool malformed: {t.get('name')}")
        for c in env["CAPABILITIES"]:
            if not REQUIRED_KEYS["cap"] <= set(c):
                errs.append(f"capability malformed: {c.get('name')}")
    return errs


def from_python(view: str, text: str) -> Decls:
    env = parse_literals(text)
    errs = shape_check(view, env)
    if errs:
        raise ConfigError("; ".join(errs[:5]))
    d = Decls()
    if view == "Behaviour":
        d.harness_name = env["HARNESS"].get("name")
        d.harness_version = env["HARNESS"].get("version", 0)
        wf = env["WORKFLOW"]
        wid = make_id("Workflow", wf["name"])
        d.add(Obj(wid, "Workflow", {"name": wf["name"]}, {"initial": [make_id("State", wf["initial"])]}), ROOT, "workflow")
        for s in wf["states"]:
            o = Obj(make_id("State", s["name"]), "State", {"name": s["name"], "kind": s["kind"]}, {})
            for k, (r, c) in {"cap": ("capability", "Capability"), "prompt": ("prompt", "PromptTemplate"),
                              "context": ("context", "ContextPolicy"), "strategy": ("strategy", "Strategy"),
                              "decision": ("decision", "DecisionTable")}.items():
                if s.get(k):
                    o.refs[r] = [make_id(c, s[k])]
            if "visits" in s:
                o.attrs["maxVisits"] = s["visits"]
            if "join" in s:
                o.attrs["joinPolicy"] = s["join"]
            d.add(o, wid, "states")
        for t in wf["transitions"]:
            src, ev, tgt = t[:3]
            attrs = {"event": ev}
            if len(t) > 3:
                attrs["priority"] = t[3]
            d.add(Obj(make_id("Transition", src, ev, tgt), "Transition", attrs,
                      {"source": [make_id("State", src)], "target": [make_id("State", tgt)]}), wid, "transitions")
        for s in env["STRATEGIES"]:
            d.add(Obj(make_id("Strategy", s["name"]), "Strategy",
                      {"name": s["name"], "kind": s["kind"], "candidates": s.get("candidates", 1),
                       "selection": s.get("selection", "first")}, {}), ROOT, "strategies")
        for t in env["DECISIONS"]:
            tid = make_id("DecisionTable", t["name"])
            attrs = {"name": t["name"], "hitPolicy": t.get("hit", "FIRST")}
            if t.get("default"):
                attrs["defaultOutcome"] = t["default"]
            d.add(Obj(tid, "DecisionTable", attrs, {}), ROOT, "decisions")
            for i in t["inputs"]:
                d.add(Obj(make_id("DecisionInput", t["name"], i["name"]), "DecisionInput",
                          {"name": i["name"], "source": i["source"], "domain": list(i["domain"])}, {}), tid, "inputs")
            for r in t["rules"]:
                d.add(Obj(make_id("DecisionRule", t["name"], r["name"]), "DecisionRule",
                          {"conditions": list(r["when"]), "outcome": r["then"], "priority": r.get("priority", 0)}, {}),
                      tid, "rules")
    elif view == "Information":
        for s in env["SCHEMAS"]:
            sid = make_id("ReportSchema", s["name"])
            d.add(Obj(sid, "ReportSchema", {"name": s["name"], "version": s["version"]}, {}), ROOT, "schemas")
            for f in s["fields"]:
                d.add(Obj(make_id("SchemaField", s["name"], f["name"]), "SchemaField",
                          {"name": f["name"], "type": f["type"], "path": f["path"]}, {}), sid, "fields")
        for x in env["MEMORIES"]:
            o = Obj(make_id("MemoryStore", x["name"]), "MemoryStore",
                    {"name": x["name"], "scope": x["scope"], "keyField": x["key"], "retention": x["retention"],
                     "expiryEpochs": x.get("expiry", 0), "dedup": x.get("dedup", True),
                     "updatePolicy": x.get("update", "upsert"), "schemaVersion": x.get("schema_version", 1),
                     "writeOn": list(x.get("write_on", []))}, {})
            if x.get("schema"):
                o.refs["schema"] = [make_id("ReportSchema", x["schema"])]
            d.add(o, ROOT, "memories")
        for c in env["CONTEXTS"]:
            cid = make_id("ContextPolicy", c["name"])
            d.add(Obj(cid, "ContextPolicy", {"name": c["name"], "tokenLimit": c["token_limit"],
                                             "reserveTokens": c.get("reserve", 0), "ranking": c.get("ranking", "priority"),
                                             "truncation": c.get("truncation", "tail")}, {}), ROOT, "contexts")
            for s in c["sources"]:
                o = Obj(make_id("ContextSource", c["name"], s["name"]), "ContextSource",
                        {"name": s["name"], "kind": s["kind"], "field": s.get("field", ""),
                         "priority": s.get("priority", 0), "scope": s.get("scope", "public")}, {})
                if s.get("schema"):
                    o.refs["schema"] = [make_id("ReportSchema", s["schema"])]
                if s.get("store"):
                    o.refs["memory"] = [make_id("MemoryStore", s["store"])]
                d.add(o, cid, "sources")
        for p in env["PROMPTS"]:
            pid = make_id("PromptTemplate", p["name"])
            d.add(Obj(pid, "PromptTemplate", {"name": p["name"], "role": p["role"], "version": p["version"],
                                              "outputSchema": p["output"], "text": p["text"]}, {}), ROOT, "prompts")
            for v in p["variables"]:
                o = Obj(make_id("TemplateVar", p["name"], v["name"]), "TemplateVar",
                        {"name": v["name"], "type": v["type"], "required": v.get("required", True)}, {})
                if v.get("from"):
                    ctx, src = v["from"].split(".", 1)
                    o.refs["source"] = [make_id("ContextSource", ctx, src)]
                d.add(o, pid, "variables")
    elif view == "Capability":
        for t in env["TOOLS"]:
            d.add(Obj(make_id("Tool", t["name"]), "Tool",
                      {"name": t["name"], "protocol": t["protocol"], "version": t["version"], "adapter": t["adapter"],
                       "timeoutSec": t.get("timeout", 600), "failureTypes": list(t.get("failures", [])),
                       "permissions": list(t.get("permissions", [])), "deprecated": t.get("deprecated", False)}, {}),
                  ROOT, "tools")
        for c in env["CAPABILITIES"]:
            cid = make_id("Capability", c["name"])
            o = Obj(cid, "Capability", {"name": c["name"], "operation": c["op"], "impl": c["impl"],
                                        "effects": list(c.get("effects", []))}, {})
            if c.get("tool"):
                o.refs["tool"] = [make_id("Tool", c["tool"])]
            d.add(o, ROOT, "capabilities")
            for feat, key, direction in (("inputs", "inputs", "in"), ("outputs", "outputs", "out")):
                for row in c[key]:
                    name, typ = row[0], row[1]
                    req = row[2] if len(row) > 2 else True
                    d.add(Obj(make_id("Port", c["name"], direction, name), "Port",
                              {"name": name, "type": typ, "required": req}, {}), cid, feat)
    elif view == "Operations":
        b = env["BUDGET"]
        bo = Obj("ResourceBudget:budget", "ResourceBudget",
                 {"maxLLMCalls": b["llm_calls"], "maxTokens": b["tokens"], "maxToolCalls": b["tool_calls"],
                  "maxTestRuns": b["test_runs"], "maxWallSec": b["wall_sec"]}, {})
        if b.get("exhaust"):
            bo.refs["exhaustionState"] = [make_id("State", b["exhaust"])]
        d.add(bo, ROOT, "budget")
        for a in b.get("allocations", []):
            d.add(Obj(make_id("Allocation", a["phase"]), "Allocation",
                      {"phase": a["phase"], "llmCalls": a.get("llm_calls", 0), "testRuns": a.get("test_runs", 0),
                       "reserved": a.get("reserved", False)}, {}), bo.id, "allocations")
        g = env["GOVERNANCE"]
        go = Obj("Governance:governance", "Governance",
                 {"permissions": list(g.get("permissions", [])), "writeScope": list(g.get("write_scope", [])),
                  "audit": g.get("audit", True)}, {})
        d.add(go, ROOT, "governance")
        for x in g.get("gates", []):
            d.add(Obj(make_id("Gate", x["name"]), "Gate", {"name": x["name"], "kind": x["kind"]},
                      {"guarded": [make_id("State", x["guard"])], "validator": [make_id("State", x["via"])]}),
                  go.id, "gates")
    return d
