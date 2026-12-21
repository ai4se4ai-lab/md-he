"""Typed attributed graph rewriting in the double-pushout (DPO) style.

A rule is a span L <- K -> R of typed graphs whose nodes are model objects
and whose edges are reference links ``(src, feature, tgt)``.  K is given as
the set of *preserved* L-nodes (``interface``); K's edges are the L-edges
between preserved nodes that also appear in R.  Both morphisms K->L and K->R
are inclusions, hence injective.

Application of rule r at an injective typed match m: L -> G
  1. NACs: no injective extension of m to any NAC graph may exist.
  2. Dangling condition: every node in m(L \\ K) has no incident edge in G
     outside m(L).  Otherwise the pushout complement does not exist -> reject.
  3. Identification condition: holds trivially because matches are injective.
  4. Delete m(L \\ K) nodes and m(L-edges \\ K-edges) -> context graph D.
  5. Add R \\ K nodes with deterministic IDs and the R-edges -> result H.
  6. Attribute computations on preserved nodes (``set``) are applied after the
     structural step (Henshin-style attributed rewriting; formally this is DPO
     over attributed graphs where an attribute change replaces a value node).
  7. Frame check: every object outside m(L) u new(R) is unchanged.

Model-to-code generation is NOT performed here; see :mod:`mdahe.runtime`.
"""
from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from ..metamodel.model import HarnessModel, Obj
from ..metamodel.spec import CLASSES, UNBOUNDED

PARAM = re.compile(r"\$([A-Za-z_][A-Za-z0-9_]*)")


class RuleError(Exception):
    """Precondition failure: no match, ambiguous match, NAC hit or dangling edge."""

    def __init__(self, kind: str, message: str):
        self.kind = kind
        super().__init__(f"{kind}: {message}")


def subst(v: Any, params: dict) -> Any:
    if isinstance(v, str):
        whole = PARAM.fullmatch(v)
        if whole:
            return params[whole.group(1)]
        return PARAM.sub(lambda m: str(params[m.group(1)]), v)
    if isinstance(v, list):
        return [subst(x, params) for x in v]
    if isinstance(v, dict):
        return {k: subst(x, params) for k, x in v.items()}
    return v


@dataclass
class PatNode:
    name: str
    cls: str
    where: dict = field(default_factory=dict)     # attr -> value (or {"contains": v})
    id: str | None = None                         # optional stable-ID constraint


@dataclass
class Rule:
    id: str
    version: int
    dimensions: list[str]
    params: dict
    lhs_nodes: dict[str, PatNode]
    lhs_edges: list[tuple[str, str, str]]
    interface: list[str]
    rhs_nodes: dict[str, dict]                    # name -> {cls, id, attrs}
    rhs_edges: list[tuple[str, str, str]]
    sets: dict[str, dict]                         # preserved node -> attr updates
    appends: dict[str, dict]                      # preserved node -> {attr: values to append}
    nacs: list[dict]
    motivation: str = ""
    read_set: list[str] = field(default_factory=list)
    write_set: list[str] = field(default_factory=list)
    pre: str = "true"
    post: str = "true"
    migration: dict | None = None
    inverse: str | None = None
    cost: int = 1
    tests: list[str] = field(default_factory=list)
    source_file: str = ""

    @property
    def deleted_nodes(self) -> list[str]:
        return [n for n in self.lhs_nodes if n not in self.interface]

    explicit_deleted_edges: list = field(default_factory=list)

    @property
    def deleted_edges(self) -> list[tuple[str, str, str]]:
        """L-edges incident to a deleted node, plus explicitly deleted K-node edges.

        K's edges are all L-edges between interface nodes except those listed
        in ``delete_edges``; this keeps rules short and makes deletion explicit.
        """
        dn = set(self.deleted_nodes)
        out = [e for e in self.lhs_edges if e[0] in dn or e[2] in dn]
        return out + [e for e in self.explicit_deleted_edges if e not in out]

    @property
    def created_edges(self) -> list[tuple[str, str, str]]:
        l = set(self.lhs_edges)
        return [e for e in self.rhs_edges if e not in l]

    def views(self) -> set[str]:
        from ..metamodel.spec import DIMENSION_VIEW
        return {DIMENSION_VIEW[d] for d in self.dimensions}


def _edges(raw) -> list[tuple[str, str, str]]:
    return [tuple(e) for e in (raw or [])]


def load_rule(path: str | Path) -> Rule:
    d = yaml.safe_load(Path(path).read_text())
    lhs = d.get("lhs", {}) or {}
    rhs = d.get("rhs", {}) or {}
    nodes = {n: PatNode(n, spec["cls"], spec.get("where", {}) or {}, (d.get("where_id") or {}).get(n))
             for n, spec in (lhs.get("nodes") or {}).items()}
    r = Rule(
        id=d["id"], version=int(d.get("version", 1)), dimensions=list(d["dimensions"]),
        params=d.get("params", {}) or {}, lhs_nodes=nodes, lhs_edges=_edges(lhs.get("edges")),
        interface=list(d.get("interface", list(nodes))),
        rhs_nodes=rhs.get("nodes", {}) or {}, rhs_edges=_edges(rhs.get("edges")),
        sets=d.get("set", {}) or {}, appends=d.get("append", {}) or {}, nacs=d.get("nacs", []) or [],
        motivation=d.get("motivation", ""), read_set=d.get("read_set", []), write_set=d.get("write_set", []),
        pre=d.get("pre", "true"), post=d.get("post", "true"), migration=d.get("migration"),
        inverse=d.get("inverse"), cost=int(d.get("cost", 1)), tests=d.get("tests", []), source_file=str(path),
        explicit_deleted_edges=_edges(d.get("delete_edges")))
    validate_rule(r)
    return r


def validate_rule(r: Rule) -> None:
    """Static well-formedness of the span (types, edge features, injectivity)."""
    for n in r.interface:
        if n not in r.lhs_nodes:
            raise RuleError("malformed", f"{r.id}: interface node {n} not in L")
    allnodes = {**{k: v.cls for k, v in r.lhs_nodes.items()}, **{k: v["cls"] for k, v in r.rhs_nodes.items()}}
    for k in r.rhs_nodes:
        if k in r.lhs_nodes:
            raise RuleError("malformed", f"{r.id}: R-node {k} clashes with L-node")
        if r.rhs_nodes[k]["cls"] not in CLASSES:
            raise RuleError("malformed", f"{r.id}: unknown class {r.rhs_nodes[k]['cls']}")
    for side, edges in (("L", r.lhs_edges), ("R", r.rhs_edges)):
        for s, f, t in edges:
            if s not in allnodes or t not in allnodes:
                raise RuleError("malformed", f"{r.id}: {side}-edge {s}.{f}->{t} uses unknown node")
            spec = CLASSES[allnodes[s]].refs.get(f)
            if spec is None or spec.target != allnodes[t]:
                raise RuleError("malformed", f"{r.id}: {side}-edge {s}.{f}->{t} ill-typed")
            if side == "R" and (s in r.deleted_nodes or t in r.deleted_nodes):
                raise RuleError("malformed", f"{r.id}: R-edge touches deleted node")
    for e in r.explicit_deleted_edges:
        if e not in r.lhs_edges or e[0] not in r.interface or e[2] not in r.interface:
            raise RuleError("malformed", f"{r.id}: delete_edges entry {e} must be an L-edge between K-nodes")
    for n in r.sets:
        if n not in r.interface:
            raise RuleError("malformed", f"{r.id}: set on non-preserved node {n}")


# ---------------------------------------------------------------------------
# matching
# ---------------------------------------------------------------------------
def _node_ok(o: Obj, pn: "PatNode", params: dict) -> bool:
    if pn.id is not None and o.id != subst(pn.id, params):
        return False
    return _attr_ok(o, pn.where, params)


def _attr_ok(o: Obj, where: dict, params: dict) -> bool:
    for a, v in where.items():
        v = subst(v, params)
        cur = o.attrs.get(a, CLASSES[o.cls].attrs[a].default if a in CLASSES[o.cls].attrs else None)
        if isinstance(v, dict) and "contains" in v:
            if v["contains"] not in (cur or []):
                return False
        elif isinstance(v, dict) and "not" in v:
            if cur == v["not"]:
                return False
        elif cur != v:
            return False
    return True


def _has_edge(g: HarnessModel, s: str, f: str, t: str) -> bool:
    return t in g.objects[s].refs.get(f, [])


def find_matches(g: HarnessModel, nodes: dict[str, PatNode], edges, params: dict,
                 fixed: dict[str, str] | None = None, limit: int = 1000) -> list[dict[str, str]]:
    order = list(nodes)
    # put nodes with attribute constraints first for pruning
    order.sort(key=lambda n: (0 if (fixed and n in fixed) else 1, -len(nodes[n].where)))
    cands = {n: [o.id for o in g.all(nodes[n].cls) if _node_ok(o, nodes[n], params)] for n in order}
    results: list[dict[str, str]] = []

    def consistent(m: dict) -> bool:
        for s, f, t in edges:
            if s in m and t in m and not _has_edge(g, m[s], f, m[t]):
                return False
        return True

    def bt(i: int, m: dict):
        if len(results) >= limit:
            return
        if i == len(order):
            results.append(dict(m)); return
        n = order[i]
        pool = [fixed[n]] if fixed and n in fixed else cands[n]
        used = set(m.values())
        for oid in pool:
            if oid in used or oid not in g.objects or g.objects[oid].cls != nodes[n].cls:
                continue
            if fixed and n in fixed and not _node_ok(g.objects[oid], nodes[n], params):
                continue
            m[n] = oid
            if consistent(m):
                bt(i + 1, m)
            del m[n]

    bt(0, {})
    return sorted(results, key=lambda mm: [mm[k] for k in sorted(mm)])


@dataclass
class Application:
    rule: str
    version: int
    params: dict
    match: dict[str, str]
    created: list[str]
    deleted: list[str]
    deleted_edges: list[tuple[str, str, str]]
    created_edges: list[tuple[str, str, str]]
    updated: dict[str, dict]
    parent_digest: str
    result_digest: str

    def to_json(self) -> dict:
        return {k: (v if not isinstance(v, list) or not v or not isinstance(v[0], tuple) else [list(x) for x in v])
                for k, v in self.__dict__.items()}


def _explain_no_match(g: HarnessModel, r: Rule, params: dict) -> str:
    """Actionable diagnostic: which pattern node has no candidate, and which objects of that class exist."""
    for n, pn in r.lhs_nodes.items():
        if not any(_node_ok(o, pn, params) for o in g.all(pn.cls)):
            where = {k: subst(v, params) for k, v in pn.where.items()}
            names = sorted(o.attrs.get("name", o.id) for o in g.all(pn.cls))[:15]
            return f"no {pn.cls} with {where}; existing {pn.cls} names: {names}"
    return "each pattern node has candidates, but the required references between them do not exist"


def apply_rule(g: HarnessModel, r: Rule, params: dict, *, match_policy: str = "unique") -> tuple[HarnessModel, Application]:
    missing = [p for p in r.params if p not in params and not (isinstance(r.params[p], dict) and "default" in r.params[p])]
    if missing:
        raise RuleError("precondition", f"{r.id}: missing parameters {missing}")
    params = {**{p: v["default"] for p, v in r.params.items() if isinstance(v, dict) and "default" in v}, **params}
    matches = find_matches(g, r.lhs_nodes, r.lhs_edges, params)
    # NACs
    ok = []
    for m in matches:
        blocked = False
        for nac in r.nacs:
            nn = {n: PatNode(n, s["cls"], s.get("where", {}) or {}) for n, s in (nac.get("nodes") or {}).items()}
            allnodes = {**{k: r.lhs_nodes[k] for k in m}, **nn}
            if _nac_extends(g, allnodes, _edges(nac.get("edges")) + r.lhs_edges, params, m):
                blocked = True; break
        if not blocked:
            ok.append(m)
    if not matches:
        raise RuleError("no_match", f"{r.id}: left-hand side does not match; {_explain_no_match(g, r, params)}")
    if not ok:
        raise RuleError("nac", f"{r.id}: negative application condition holds (the element it would create "
                               f"already exists or is forbidden; parameters {params})")
    if match_policy == "unique" and len(ok) > 1:
        raise RuleError("ambiguous", f"{r.id}: {len(ok)} matches")
    m = ok[0]
    h = g.copy()
    lhs_img = set(m.values())
    del_nodes = [m[n] for n in r.deleted_nodes]
    del_edges = [(m[s], f, m[t]) for s, f, t in r.deleted_edges]
    # dangling condition
    l_edges_img = {(m[s], f, m[t]) for s, f, t in r.lhs_edges}
    for d in del_nodes:
        for src, f in h.incoming(d):
            if (src, f, d) not in l_edges_img:
                raise RuleError("dangling", f"{r.id}: deleting {d} leaves edge {src}.{f}")
        for f, ts in h.objects[d].refs.items():
            for t in ts:
                if (d, f, t) not in l_edges_img:
                    raise RuleError("dangling", f"{r.id}: deleting {d} leaves edge {d}.{f}->{t}")
    # delete edges then nodes
    for s, f, t in del_edges:
        h.objects[s].refs[f] = [x for x in h.objects[s].refs.get(f, []) if x != t]
    for d in del_nodes:
        h.objects.pop(d)
        for o in h.objects.values():
            for f in list(o.refs):
                o.refs[f] = [x for x in o.refs[f] if x != d]
    # create nodes
    name2id = dict(m)
    created = []
    for n, spec in r.rhs_nodes.items():
        oid = subst(spec["id"], params)
        if oid in h.objects:
            raise RuleError("identity", f"{r.id}: created id {oid} already exists")
        attrs = subst(copy.deepcopy(spec.get("attrs", {}) or {}), params)
        h.add(Obj(oid, spec["cls"], attrs, {}))
        name2id[n] = oid
        created.append(oid)
    new_edges = []
    for s, f, t in r.rhs_edges:
        if (s, f, t) in set(r.lhs_edges):
            continue
        sid, tid = name2id[s], name2id[t]
        rs = CLASSES[h.objects[sid].cls].refs[f]
        cur = h.objects[sid].refs.setdefault(f, [])
        if rs.upper == 1 and cur:
            raise RuleError("multiplicity", f"{r.id}: {sid}.{f} already set")
        if tid not in cur:
            cur.append(tid)
        new_edges.append((sid, f, tid))
    updated = {}
    for n, upd in r.sets.items():
        upd = subst(copy.deepcopy(upd), params)
        h.objects[m[n]].attrs.update(upd)
        updated[m[n]] = upd
    for n, upd in r.appends.items():
        upd = subst(copy.deepcopy(upd), params)
        for a, vals in upd.items():
            cur = list(h.objects[m[n]].attrs.get(a, []) or [])
            for v in (vals if isinstance(vals, list) else [vals]):
                if v not in cur:
                    cur.append(v)
            h.objects[m[n]].attrs[a] = cur
        updated.setdefault(m[n], {}).update(upd)
    # frame condition: untouched objects identical
    touched = lhs_img | set(created) | {s for s, _, _ in new_edges} | {s for s, _, _ in del_edges}
    for oid, o in g.objects.items():
        if oid in touched or oid in del_nodes:
            continue
        o2 = h.objects.get(oid)
        if o2 is None:
            raise RuleError("frame", f"{r.id}: untouched {oid} vanished")
        # only reference lists may shrink because a deleted node disappeared
        if o2.attrs != o.attrs:
            raise RuleError("frame", f"{r.id}: untouched {oid} changed attributes")
    app = Application(r.id, r.version, params, m, created, del_nodes, del_edges, new_edges, updated,
                      g.digest(), h.digest())
    return h, app


def _nac_extends(g, allnodes, edges, params, m) -> bool:
    """Is there an injective extension of match m to the NAC graph?"""
    res = find_matches_fixed(g, allnodes, edges, params, m)
    return bool(res)


def find_matches_fixed(g, nodes, edges, params, fixed):
    order = [n for n in nodes if n not in fixed]
    cands = {n: [o.id for o in g.all(nodes[n].cls) if _node_ok(o, nodes[n], params)] for n in order}

    def consistent(mm):
        return all(_has_edge(g, mm[s], f, mm[t]) for s, f, t in edges if s in mm and t in mm)

    def bt(i, mm):
        if i == len(order):
            return consistent(mm)
        n = order[i]
        used = set(mm.values())
        for oid in cands[n]:
            if oid in used:
                continue
            mm[n] = oid
            if consistent(mm) and bt(i + 1, mm):
                return True
            del mm[n]
        return False

    return bt(0, dict(fixed))


# ---------------------------------------------------------------------------
# rule library
# ---------------------------------------------------------------------------
class RuleLibrary:
    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.rules: dict[str, Rule] = {}
        self.composites: dict[str, dict] = {}
        for p in sorted((self.root / "primitive").glob("*.yaml")):
            r = load_rule(p)
            if r.id in self.rules:
                raise RuleError("malformed", f"duplicate rule id {r.id}")
            self.rules[r.id] = r
        for p in sorted((self.root / "composite").glob("*.yaml")):
            c = yaml.safe_load(p.read_text())
            c["source_file"] = str(p)
            self.composites[c["id"]] = c

    def get(self, rid: str) -> Rule:
        return self.rules[rid]

    def dimensions_of(self, rid: str) -> set[str]:
        if rid in self.rules:
            return set(self.rules[rid].dimensions)
        return set().union(*(self.dimensions_of(s["rule"]) for s in self.composites[rid]["steps"]))


@dataclass
class TransactionResult:
    ok: bool
    model: HarnessModel
    applications: list[Application]
    error: str | None = None
    error_kind: str | None = None
    migrations: list[dict] = field(default_factory=list)


def apply_composite(g: HarnessModel, lib: RuleLibrary, cid: str, params: dict) -> TransactionResult:
    """Apply all steps on a private copy; the caller validates and commits.

    Intermediate models are never returned or executed: on any step failure the
    original model is returned unchanged together with the error.
    """
    comp = lib.composites[cid]
    params = {**{k: v["default"] for k, v in (comp.get("params") or {}).items()
                 if isinstance(v, dict) and "default" in v}, **params}
    cur = g
    apps, migs = [], []
    for step in comp["steps"]:
        p = subst(step.get("params", {}), params)
        try:
            if step["rule"] in lib.composites:
                sub = apply_composite(cur, lib, step["rule"], p)
                if not sub.ok:
                    return TransactionResult(False, g, apps, sub.error, sub.error_kind)
                cur, apps, migs = sub.model, apps + sub.applications, migs + sub.migrations
            else:
                r = lib.get(step["rule"])
                try:
                    cur, app = apply_rule(cur, r, p)
                except RuleError as e:
                    if step.get("optional") and e.kind in ("no_match", "nac"):
                        continue
                    raise
                apps.append(app)
                if r.migration:
                    migs.append(subst(r.migration, {**{k: v.get("default") for k, v in r.params.items()
                                                      if isinstance(v, dict) and "default" in v}, **p}))
        except RuleError as e:
            return TransactionResult(False, g, apps, str(e), e.kind)
    return TransactionResult(True, cur, apps, None, None, migs)


def apply_steps(g: HarnessModel, lib: RuleLibrary, steps: list[dict]) -> TransactionResult:
    """Apply a list of {rule, params} (primitive or composite) transactionally."""
    cur, apps, migs = g, [], []
    for step in steps:
        rid, p = step["rule"], step.get("params", {})
        if rid in lib.composites:
            res = apply_composite(cur, lib, rid, p)
            if not res.ok:
                return TransactionResult(False, g, apps, res.error, res.error_kind)
            cur, apps, migs = res.model, apps + res.applications, migs + res.migrations
        elif rid in lib.rules:
            try:
                r = lib.get(rid)
                cur, app = apply_rule(cur, r, p)
                apps.append(app)
                if r.migration:
                    migs.append(subst(r.migration, {**{k: v.get("default") for k, v in r.params.items()
                                                      if isinstance(v, dict) and "default" in v}, **p}))
            except RuleError as e:
                return TransactionResult(False, g, apps, str(e), e.kind)
        else:
            return TransactionResult(False, g, apps, f"unknown rule {rid}", "unknown_rule")
    return TransactionResult(True, cur, apps, None, None, migs)
