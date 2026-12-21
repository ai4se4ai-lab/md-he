"""Parser-to-model compiler for the four harness DSL profiles.

Each view file is parsed with its Lark grammar (``languages/<view>/<view>.lark``)
and lowered into typed-graph objects with stable qualified IDs.  Cross-view
references are expressed by name and resolved by the linker; an unresolved or
ill-typed reference is a compile error (never silently dropped).
"""
from __future__ import annotations

import ast
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from lark import Lark, Token, Tree
from lark.exceptions import LarkError

from ..metamodel.model import HarnessModel, Obj, conformance, make_id
from ..paths import LANG_DIR

VIEW_FILES = {"Behaviour": "behaviour.hb", "Information": "information.hi",
              "Capability": "capability.hc", "Operations": "operations.ho"}


class DSLError(Exception):
    def __init__(self, view: str, message: str, line: int | None = None):
        self.view, self.line = view, line
        super().__init__(f"[{view}{':' + str(line) if line else ''}] {message}")


@lru_cache(maxsize=None)
def parser(view: str) -> Lark:
    g = (LANG_DIR / view.lower() / f"{view.lower()}.lark").read_text()
    return Lark(g, start="start", parser="lalr", propagate_positions=True)


def _s(tok: Token) -> str:
    return ast.literal_eval(str(tok))


def _type(t: Tree) -> str:
    name = str(t.children[0])
    args = [c for c in t.children[1:] if isinstance(c, Tree)]
    return name if not args else f"{name}<{','.join(_type(a) for a in args)}>"


def _names(t: Tree) -> list[str]:
    return [str(c) for c in t.children if isinstance(c, Token)]


def _strs(t: Tree) -> list[str]:
    return [_s(c) for c in t.children if isinstance(c, Token)]


@dataclass
class Decls:
    """Objects produced by one view, with containment edges into the root."""
    objects: list[tuple[Obj, str | None, str | None]] = field(default_factory=list)
    harness_name: str | None = None
    harness_version: int | None = None

    def add(self, o: Obj, container: str | None, feature: str | None) -> Obj:
        self.objects.append((o, container, feature))
        return o


ROOT = "__ROOT__"


# ---------------------------------------------------------------------------
# view lowerings
# ---------------------------------------------------------------------------
def lower_behaviour(tree: Tree) -> Decls:
    d = Decls()
    for item in tree.children:
        if item.data == "header":
            d.harness_name, d.harness_version = str(item.children[0]), int(item.children[1])
        elif item.data == "workflow":
            wname, init = str(item.children[0]), str(item.children[1])
            wid = make_id("Workflow", wname)
            d.add(Obj(wid, "Workflow", {"name": wname}, {"initial": [make_id("State", init)]}), ROOT, "workflow")
            for it in item.children[2:]:
                if it.data == "state":
                    sname, kind = str(it.children[0]), str(it.children[1])
                    o = Obj(make_id("State", sname), "State", {"name": sname, "kind": kind}, {})
                    for opt in it.children[2:]:
                        v = opt.children[0]
                        m = {"opt_cap": ("capability", "Capability"), "opt_prompt": ("prompt", "PromptTemplate"),
                             "opt_context": ("context", "ContextPolicy"), "opt_strategy": ("strategy", "Strategy"),
                             "opt_decision": ("decision", "DecisionTable")}
                        if opt.data in m:
                            r, c = m[opt.data]
                            o.refs[r] = [make_id(c, str(v))]
                        elif opt.data == "opt_visits":
                            o.attrs["maxVisits"] = int(v)
                        elif opt.data == "opt_join":
                            o.attrs["joinPolicy"] = str(v)
                    d.add(o, wid, "states")
                else:  # transition
                    src, ev, tgt = (str(x) for x in it.children[:3])
                    attrs = {"event": ev}
                    if len(it.children) > 3:
                        attrs["priority"] = int(it.children[3])
                    d.add(Obj(make_id("Transition", src, ev, tgt), "Transition", attrs,
                              {"source": [make_id("State", src)], "target": [make_id("State", tgt)]}), wid, "transitions")
        elif item.data == "strategy":
            name, kind = str(item.children[0]), str(item.children[1])
            o = Obj(make_id("Strategy", name), "Strategy", {"name": name, "kind": kind}, {})
            for opt in item.children[2:]:
                if opt.data == "opt_candidates":
                    o.attrs["candidates"] = int(opt.children[0])
                else:
                    o.attrs["selection"] = _s(opt.children[0])
            d.add(o, ROOT, "strategies")
        elif item.data == "decision":
            ch = item.children
            name, hit = str(ch[0]), str(ch[1])
            rest = ch[2:]
            attrs = {"name": name, "hitPolicy": hit}
            if rest and isinstance(rest[0], Token):
                attrs["defaultOutcome"] = str(rest[0]); rest = rest[1:]
            tid = make_id("DecisionTable", name)
            d.add(Obj(tid, "DecisionTable", attrs, {}), ROOT, "decisions")
            for r in rest:
                if r.data == "dinput":
                    iname, src = str(r.children[0]), _s(r.children[1])
                    dom = [str(x) for x in r.children[2:]]
                    d.add(Obj(make_id("DecisionInput", name, iname), "DecisionInput",
                              {"name": iname, "source": src, "domain": dom}, {}), tid, "inputs")
                else:
                    rname = str(r.children[0])
                    conds, outcome, prio = [], None, 0
                    for c in r.children[1:]:
                        if isinstance(c, Tree) and c.data == "cond":
                            conds.append(str(c.children[0]))
                        elif outcome is None:
                            outcome = str(c)
                        else:
                            prio = int(c)
                    d.add(Obj(make_id("DecisionRule", name, rname), "DecisionRule",
                              {"conditions": conds, "outcome": outcome, "priority": prio}, {}), tid, "rules")
    return d


def lower_information(tree: Tree) -> Decls:
    d = Decls()
    for item in tree.children:
        if item.data == "schema":
            name, ver = str(item.children[0]), int(item.children[1])
            sid = make_id("ReportSchema", name)
            d.add(Obj(sid, "ReportSchema", {"name": name, "version": ver}, {}), ROOT, "schemas")
            for f in item.children[2:]:
                fname, ftype, path = str(f.children[0]), _type(f.children[1]), _s(f.children[2])
                d.add(Obj(make_id("SchemaField", name, fname), "SchemaField",
                          {"name": fname, "type": ftype, "path": path}, {}), sid, "fields")
        elif item.data == "context":
            name, limit = str(item.children[0]), int(item.children[1])
            cid = make_id("ContextPolicy", name)
            o = Obj(cid, "ContextPolicy", {"name": name, "tokenLimit": limit}, {})
            d.add(o, ROOT, "contexts")
            for c in item.children[2:]:
                if c.data == "opt_reserve":
                    o.attrs["reserveTokens"] = int(c.children[0])
                elif c.data == "opt_rank":
                    o.attrs["ranking"] = str(c.children[0])
                elif c.data == "opt_truncate":
                    o.attrs["truncation"] = str(c.children[0])
                elif c.data == "csource":
                    sname, kind = str(c.children[0]), str(c.children[1])
                    so = Obj(make_id("ContextSource", name, sname), "ContextSource", {"name": sname, "kind": kind}, {})
                    for opt in c.children[2:]:
                        v = opt.children[0]
                        if opt.data == "opt_field":
                            so.attrs["field"] = _s(v)
                        elif opt.data == "opt_schema":
                            so.refs["schema"] = [make_id("ReportSchema", str(v))]
                        elif opt.data == "opt_store":
                            so.refs["memory"] = [make_id("MemoryStore", str(v))]
                        elif opt.data == "opt_priority":
                            so.attrs["priority"] = int(v)
                        elif opt.data == "opt_scope":
                            so.attrs["scope"] = str(v)
                    d.add(so, cid, "sources")
        elif item.data == "memory":
            name, scope, key, ret = str(item.children[0]), str(item.children[1]), _s(item.children[2]), int(item.children[3])
            o = Obj(make_id("MemoryStore", name), "MemoryStore",
                    {"name": name, "scope": scope, "keyField": key, "retention": ret, "writeOn": []}, {})
            for opt in item.children[4:]:
                if opt.data == "opt_expiry":
                    o.attrs["expiryEpochs"] = int(opt.children[0])
                elif opt.data == "opt_dedup":
                    o.attrs["dedup"] = True
                elif opt.data == "opt_nodedup":
                    o.attrs["dedup"] = False
                elif opt.data == "opt_update":
                    o.attrs["updatePolicy"] = str(opt.children[0])
                elif opt.data == "opt_mschema":
                    o.refs["schema"] = [make_id("ReportSchema", str(opt.children[0]))]
                    o.attrs["schemaVersion"] = int(opt.children[1])
                elif opt.data == "opt_writeon":
                    o.attrs["writeOn"] = _names(opt.children[0])
            d.add(o, ROOT, "memories")
        elif item.data == "prompt":
            ch = item.children
            name, role, ver, out = str(ch[0]), _s(ch[1]), int(ch[2]), str(ch[3])
            text = _s(ch[-1])
            pid = make_id("PromptTemplate", name)
            d.add(Obj(pid, "PromptTemplate", {"name": name, "role": role, "version": ver,
                                               "outputSchema": out, "text": text}, {}), ROOT, "prompts")
            for v in ch[4:-1]:
                vname, vtype = str(v.children[0]), _type(v.children[1])
                rest = v.children[2:]
                req = True
                if rest and isinstance(rest[0], Token) and rest[0].type == "OPTIONAL":
                    req = False; rest = rest[1:]
                vo = Obj(make_id("TemplateVar", name, vname), "TemplateVar",
                         {"name": vname, "type": vtype, "required": req}, {})
                if rest:
                    vo.refs["source"] = [make_id("ContextSource", str(rest[0]), str(rest[1]))]
                d.add(vo, pid, "variables")
    return d


def lower_capability(tree: Tree) -> Decls:
    d = Decls()
    for item in tree.children:
        if item.data == "tool":
            ch = item.children
            name, proto, ver, adapter = str(ch[0]), _s(ch[1]), int(ch[2]), _s(ch[3])
            o = Obj(make_id("Tool", name), "Tool", {"name": name, "protocol": proto, "version": ver,
                                                   "adapter": adapter, "failureTypes": [], "permissions": []}, {})
            for opt in ch[4:]:
                if opt.data == "opt_timeout":
                    o.attrs["timeoutSec"] = int(opt.children[0])
                elif opt.data == "opt_failures":
                    o.attrs["failureTypes"] = _names(opt.children[0])
                elif opt.data == "opt_permissions":
                    o.attrs["permissions"] = _names(opt.children[0])
                elif opt.data == "opt_deprecated":
                    o.attrs["deprecated"] = True
            d.add(o, ROOT, "tools")
        else:
            ch = item.children
            name, op, impl = str(ch[0]), _s(ch[1]), str(ch[2])
            cid = make_id("Capability", name)
            o = Obj(cid, "Capability", {"name": name, "operation": op, "impl": impl, "effects": []}, {})
            d.add(o, ROOT, "capabilities")
            for c in ch[3:]:
                if c.data == "opt_uses":
                    o.refs["tool"] = [make_id("Tool", str(c.children[0]))]
                elif c.data == "opt_effects":
                    o.attrs["effects"] = [":".join(str(t) for t in e.children) for e in c.children[0].children]
                elif c.data == "opt_pre":
                    o.attrs["pre"] = _s(c.children[0])
                elif c.data == "opt_post":
                    o.attrs["post"] = _s(c.children[0])
                elif c.data == "port":
                    direction, pname, ptype = str(c.children[0]), str(c.children[1]), _type(c.children[2])
                    req = not (len(c.children) > 3)
                    feat = "inputs" if direction == "in" else "outputs"
                    d.add(Obj(make_id("Port", name, direction, pname), "Port",
                              {"name": pname, "type": ptype, "required": req}, {}), cid, feat)
    return d


def lower_operations(tree: Tree) -> Decls:
    d = Decls()
    b, g = tree.children
    llm, tokens, tools, tests, wall = (int(x) for x in b.children[:5])
    rest = b.children[5:]
    bo = Obj("ResourceBudget:budget", "ResourceBudget",
             {"maxLLMCalls": llm, "maxTokens": tokens, "maxToolCalls": tools, "maxTestRuns": tests, "maxWallSec": wall}, {})
    if rest and isinstance(rest[0], Token):
        bo.refs["exhaustionState"] = [make_id("State", str(rest[0]))]; rest = rest[1:]
    d.add(bo, ROOT, "budget")
    for a in rest:
        phase = str(a.children[0])
        ao = Obj(make_id("Allocation", phase), "Allocation", {"phase": phase}, {})
        for opt in a.children[1:]:
            if opt.data == "opt_llm":
                ao.attrs["llmCalls"] = int(opt.children[0])
            elif opt.data == "opt_tests":
                ao.attrs["testRuns"] = int(opt.children[0])
            else:
                ao.attrs["reserved"] = True
        d.add(ao, bo.id, "allocations")
    perms, scope = _names(g.children[0]), _strs(g.children[1])
    rest = g.children[2:]
    audit = True
    if rest and isinstance(rest[0], Token):
        audit = False; rest = rest[1:]
    go = Obj("Governance:governance", "Governance", {"permissions": perms, "writeScope": scope, "audit": audit}, {})
    d.add(go, ROOT, "governance")
    for gt in rest:
        name, kind, guard, via = (str(x) for x in gt.children)
        d.add(Obj(make_id("Gate", name), "Gate", {"name": name, "kind": kind},
                  {"guarded": [make_id("State", guard)], "validator": [make_id("State", via)]}), go.id, "gates")
    return d


LOWER = {"Behaviour": lower_behaviour, "Information": lower_information,
         "Capability": lower_capability, "Operations": lower_operations}


def parse_view(view: str, text: str) -> Decls:
    try:
        tree = parser(view).parse(text)
    except LarkError as e:
        line = getattr(e, "line", None)
        raise DSLError(view, f"syntax error: {str(e).splitlines()[0]}", line) from None
    return LOWER[view](tree)


def link(decls: dict[str, Decls], *, check: bool = True) -> HarnessModel:
    """Combine per-view declarations into one model and resolve names."""
    beh = decls.get("Behaviour")
    name = (beh.harness_name if beh else None) or "Programmer"
    version = (beh.harness_version if beh else None) or 0
    root = make_id("Harness", name)
    m = HarnessModel({}, root)
    m.add(Obj(root, "Harness", {"name": name, "version": version}, {}))
    for view in ("Behaviour", "Information", "Capability", "Operations"):
        if view not in decls:
            continue
        for o, cont, feat in decls[view].objects:
            if o.id in m:
                raise DSLError(view, f"duplicate declaration {o.id}")
            m.add(o, root if cont == ROOT else cont, feat)
    if check:
        unresolved = [(s, r, t) for s_obj in m.all() for r, ts in s_obj.refs.items()
                      for t in ts for s in [s_obj.id] if t not in m]
        if unresolved:
            s, r, t = unresolved[0]
            raise DSLError("link", f"unresolved reference {s}.{r} -> {t}"
                           + (f" (+{len(unresolved) - 1} more)" if len(unresolved) > 1 else ""))
    return m


def compile_texts(texts: dict[str, str], *, check: bool = True) -> HarnessModel:
    return link({v: parse_view(v, t) for v, t in texts.items()}, check=check)


def load_dir(path: str | Path, *, check: bool = True) -> HarnessModel:
    path = Path(path)
    texts = {v: (path / f).read_text() for v, f in VIEW_FILES.items() if (path / f).exists()}
    return compile_texts(texts, check=check)


def compile_and_conform(texts: dict[str, str]) -> tuple[HarnessModel, list]:
    m = compile_texts(texts)
    return m, conformance(m)
