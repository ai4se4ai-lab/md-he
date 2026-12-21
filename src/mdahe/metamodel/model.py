"""Typed attributed graph representation of a harness model (M1 level).

A model is a set of objects with stable global IDs.  Each object has a class
from the fixed metamodel, attribute values, and references (lists of target
IDs).  Containment references form a spanning tree rooted at the ``Harness``
object.  This graph is the carrier for DPO rewriting and static analysis; it
round-trips to Ecore/XMI via :mod:`mdahe.metamodel.ecore`.
"""
from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass, field
from typing import Iterable, Iterator

from .spec import CLASSES, ENUMS, UNBOUNDED, ClassSpec


@dataclass
class Obj:
    id: str
    cls: str
    attrs: dict = field(default_factory=dict)
    refs: dict = field(default_factory=dict)   # name -> list[str]

    def ref1(self, name: str) -> str | None:
        v = self.refs.get(name) or []
        return v[0] if v else None

    def to_json(self) -> dict:
        return {"id": self.id, "cls": self.cls,
                "attrs": {k: self.attrs[k] for k in sorted(self.attrs)},
                "refs": {k: list(self.refs[k]) for k in sorted(self.refs) if self.refs[k]}}


class HarnessModel:
    """Mutable container; treat as a value by calling :meth:`copy` before edits."""

    def __init__(self, objects: dict[str, Obj] | None = None, root: str | None = None):
        self.objects: dict[str, Obj] = objects or {}
        self.root = root

    # ----- basic access -----
    def __contains__(self, oid: str) -> bool:
        return oid in self.objects

    def __getitem__(self, oid: str) -> Obj:
        return self.objects[oid]

    def get(self, oid: str | None) -> Obj | None:
        return self.objects.get(oid) if oid else None

    def all(self, cls: str | None = None) -> Iterator[Obj]:
        for oid in sorted(self.objects):
            o = self.objects[oid]
            if cls is None or o.cls == cls:
                yield o

    def by_name(self, cls: str, name: str) -> Obj | None:
        for o in self.all(cls):
            if o.attrs.get("name") == name:
                return o
        return None

    def deref(self, obj: Obj, ref: str) -> list[Obj]:
        return [self.objects[t] for t in obj.refs.get(ref, []) if t in self.objects]

    def deref1(self, obj: Obj, ref: str) -> Obj | None:
        r = self.deref(obj, ref)
        return r[0] if r else None

    @property
    def harness(self) -> Obj:
        return self.objects[self.root]

    # ----- mutation -----
    def add(self, obj: Obj, container: str | None = None, feature: str | None = None) -> Obj:
        if obj.id in self.objects:
            raise ValueError(f"duplicate id {obj.id}")
        spec = CLASSES[obj.cls]
        for a, s in spec.attrs.items():
            if a not in obj.attrs and s.default is not None:
                obj.attrs[a] = s.default
        self.objects[obj.id] = obj
        if container is not None:
            self.objects[container].refs.setdefault(feature, []).append(obj.id)
        return obj

    def copy(self) -> "HarnessModel":
        return HarnessModel(copy.deepcopy(self.objects), self.root)

    def container_of(self, oid: str) -> tuple[str, str] | None:
        for o in self.objects.values():
            spec = CLASSES[o.cls]
            for r, rs in spec.refs.items():
                if rs.containment and oid in o.refs.get(r, []):
                    return o.id, r
        return None

    def contents_closure(self, oid: str) -> list[str]:
        out, stack = [], [oid]
        while stack:
            cur = stack.pop()
            out.append(cur)
            o = self.objects[cur]
            for r, rs in CLASSES[o.cls].refs.items():
                if rs.containment:
                    stack.extend(o.refs.get(r, []))
        return out

    def incoming(self, oid: str) -> list[tuple[str, str]]:
        """All (source id, feature) pairs referencing ``oid`` (containment or not)."""
        res = []
        for o in self.objects.values():
            for r, ts in o.refs.items():
                if oid in ts:
                    res.append((o.id, r))
        return res

    def delete(self, oid: str, *, cascade: bool = True) -> None:
        ids = self.contents_closure(oid) if cascade else [oid]
        for d in ids:
            self.objects.pop(d, None)
        for o in self.objects.values():
            for r in list(o.refs):
                o.refs[r] = [t for t in o.refs[r] if t not in ids]

    # ----- serialization -----
    def to_json(self) -> dict:
        return {"root": self.root, "objects": [self.objects[k].to_json() for k in sorted(self.objects)]}

    def canonical(self) -> str:
        return json.dumps(self.to_json(), sort_keys=True, separators=(",", ":"))

    def digest(self) -> str:
        return hashlib.sha256(self.canonical().encode()).hexdigest()

    @classmethod
    def from_json(cls, data: dict) -> "HarnessModel":
        objs = {d["id"]: Obj(d["id"], d["cls"], dict(d.get("attrs", {})),
                            {k: list(v) for k, v in d.get("refs", {}).items()})
                for d in data["objects"]}
        return cls(objs, data["root"])

    # ----- views -----
    def view_objects(self, view: str) -> list[Obj]:
        return [o for o in self.all() if CLASSES[o.cls].view == view]

    def dimension_objects(self, dim: str) -> list[Obj]:
        return [o for o in self.all() if CLASSES[o.cls].dimension == dim]


# ---------------------------------------------------------------------------
# Conformance: Conforms(H, MM)
# ---------------------------------------------------------------------------
@dataclass
class Diagnostic:
    check: str
    severity: str           # error | warning
    message: str
    objects: tuple = ()

    def to_json(self) -> dict:
        return {"check": self.check, "severity": self.severity, "message": self.message,
                "objects": list(self.objects)}


_PY_TYPES = {"EString": str, "EInt": int, "EBoolean": bool, "EDouble": (int, float)}


def _check_value(spec_type: str, v) -> bool:
    if spec_type in ENUMS:
        return isinstance(v, str) and v in ENUMS[spec_type]
    t = _PY_TYPES[spec_type]
    if spec_type == "EInt" and isinstance(v, bool):
        return False
    return isinstance(v, t)


def _allowed(t: str) -> str:
    """Actionable diagnostic: list the legal literals of an enumeration type."""
    return f" (allowed: {', '.join(ENUMS[t])})" if t in ENUMS else ""


def conformance(model: HarnessModel) -> list[Diagnostic]:
    """Check typing, multiplicities, dangling references and the containment tree."""
    diags: list[Diagnostic] = []
    add = lambda m, *o: diags.append(Diagnostic("conformance", "error", m, tuple(o)))
    if model.root not in model.objects or model.objects[model.root].cls != "Harness":
        add("root must be a Harness object", model.root)
        return diags
    containers: dict[str, list[str]] = {}
    for o in model.all():
        spec: ClassSpec | None = CLASSES.get(o.cls)
        if spec is None:
            add(f"unknown class {o.cls}", o.id); continue
        for a in o.attrs:
            if a not in spec.attrs:
                add(f"{o.cls}.{a} is not a feature", o.id)
        for a, s in spec.attrs.items():
            v = o.attrs.get(a)
            if s.upper == UNBOUNDED or s.upper > 1:
                vals = v if isinstance(v, list) else ([] if v is None else None)
                if vals is None:
                    add(f"{o.cls}.{a} must be a list", o.id); continue
                if len(vals) < s.lower:
                    add(f"{o.cls}.{a} needs >= {s.lower} values", o.id)
                for x in vals:
                    if not _check_value(s.type, x):
                        add(f"{o.cls}.{a} value {x!r} is not {s.type}{_allowed(s.type)}", o.id)
            else:
                if v is None:
                    if s.lower >= 1:
                        add(f"{o.cls}.{a} is required", o.id)
                elif not _check_value(s.type, v):
                    add(f"{o.cls}.{a} value {v!r} is not {s.type}{_allowed(s.type)}", o.id)
        for r in o.refs:
            if r not in spec.refs:
                add(f"{o.cls}.{r} is not a reference", o.id)
        for r, rs in spec.refs.items():
            ts = o.refs.get(r, [])
            if len(ts) < rs.lower:
                add(f"{o.cls}.{r} needs >= {rs.lower} targets", o.id)
            if rs.upper != UNBOUNDED and len(ts) > rs.upper:
                add(f"{o.cls}.{r} allows <= {rs.upper} targets", o.id)
            if len(set(ts)) != len(ts):
                add(f"{o.cls}.{r} has duplicate targets", o.id)
            for t in ts:
                tgt = model.objects.get(t)
                if tgt is None:
                    add(f"{o.cls}.{r} references missing object {t}", o.id, t)
                elif tgt.cls != rs.target:
                    add(f"{o.cls}.{r} expects {rs.target}, got {tgt.cls}", o.id, t)
                elif rs.containment:
                    containers.setdefault(t, []).append(o.id)
    for o in model.all():
        if o.id == model.root:
            if o.id in containers:
                add("root must not be contained", o.id)
            continue
        c = containers.get(o.id, [])
        if len(c) != 1:
            add(f"object must have exactly one container (has {len(c)})", o.id)
    # containment must be acyclic and reach the root
    for o in model.all():
        seen, cur = set(), o.id
        while cur != model.root:
            if cur in seen or cur not in containers or not containers[cur]:
                add("object is not reachable from root via containment", o.id); break
            seen.add(cur)
            cur = containers[cur][0]
    return diags


def make_id(cls: str, *parts: str) -> str:
    """Stable, qualified global identifiers, e.g. ``State:Localize``."""
    return f"{cls}:{'.'.join(parts)}"


def iter_refs(model: HarnessModel) -> Iterable[tuple[str, str, str]]:
    for o in model.all():
        for r, ts in o.refs.items():
            for t in ts:
                yield o.id, r, t
