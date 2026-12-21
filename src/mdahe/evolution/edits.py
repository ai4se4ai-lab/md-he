"""Edit representations for the three edit-capable arm families.

* M2M (bit 1 views, arm 1111): rule applications ``[{rule, params}]``.
* TYPED: direct typed graph operations on the same model, no reusable rules.
* Direct (bit 0 views, arm 0000): text edits of the conventional Python config.

Mixed masks realize one intent with rule steps for modelled views and text
edits for conventional views; the whole change commits or rejects as a unit.
"""
from __future__ import annotations

import copy
import difflib
import json

from ..harness import HarnessArtifact
from ..metamodel.model import HarnessModel, Obj
from ..metamodel.spec import CLASSES, VIEW_BIT, VIEWS


class EditError(Exception):
    def __init__(self, kind: str, msg: str):
        self.kind = kind
        super().__init__(f"{kind}: {msg}")


# ---------------------------------------------------------------------------
# typed graph operations
# ---------------------------------------------------------------------------
def graph_diff(a: HarnessModel, b: HarnessModel) -> list[dict]:
    ops: list[dict] = []
    for oid in sorted(set(a.objects) - set(b.objects)):
        ops.append({"op": "delete", "id": oid})
    for oid in sorted(set(b.objects) - set(a.objects)):
        o = b.objects[oid]
        cont = b.container_of(oid)
        ops.append({"op": "create", "id": oid, "cls": o.cls, "attrs": copy.deepcopy(o.attrs),
                    "container": cont[0] if cont else None, "feature": cont[1] if cont else None})
    for oid in sorted(set(a.objects) & set(b.objects)):
        oa, ob = a.objects[oid], b.objects[oid]
        for k in sorted(set(oa.attrs) | set(ob.attrs)):
            if oa.attrs.get(k) != ob.attrs.get(k):
                ops.append({"op": "set", "id": oid, "attr": k, "value": copy.deepcopy(ob.attrs.get(k))})
    for oid in sorted(b.objects):
        ob = b.objects[oid]
        oa = a.objects.get(oid)
        spec = CLASSES[ob.cls]
        for f, rs in spec.refs.items():
            new = ob.refs.get(f, [])
            old = oa.refs.get(f, []) if oa else []
            if rs.containment:
                continue  # containment handled by create
            for t in new:
                if t not in old:
                    ops.append({"op": "link", "src": oid, "feature": f, "tgt": t})
            for t in old:
                if t not in new and t in b.objects:
                    ops.append({"op": "unlink", "src": oid, "feature": f, "tgt": t})
    return ops


def apply_typed_ops(m: HarnessModel, ops: list[dict]) -> HarnessModel:
    """Apply typed operations.  Only the operation shape is checked here;
    validity is established afterwards by the full verifier."""
    h = m.copy()
    for op in ops:
        k = op.get("op")
        try:
            if k == "create":
                if op["cls"] not in CLASSES:
                    raise EditError("type", f"unknown class {op['cls']}")
                h.add(Obj(op["id"], op["cls"], dict(op.get("attrs", {})), {}),
                      op.get("container"), op.get("feature"))
            elif k == "delete":
                if op["id"] not in h:
                    raise EditError("missing", op["id"])
                h.delete(op["id"])
            elif k == "set":
                if op["id"] not in h:
                    raise EditError("missing", op["id"])
                h.objects[op["id"]].attrs[op["attr"]] = op["value"]
            elif k == "link":
                if op["src"] not in h:
                    raise EditError("missing", op["src"])
                h.objects[op["src"]].refs.setdefault(op["feature"], [])
                if op["tgt"] not in h.objects[op["src"]].refs[op["feature"]]:
                    h.objects[op["src"]].refs[op["feature"]].append(op["tgt"])
            elif k == "unlink":
                if op["src"] in h:
                    h.objects[op["src"]].refs[op["feature"]] = [
                        x for x in h.objects[op["src"]].refs.get(op["feature"], []) if x != op["tgt"]]
            else:
                raise EditError("op", f"unknown op {k}")
        except KeyError as e:
            raise EditError("shape", f"missing key {e} in {op}") from None
        except ValueError as e:
            raise EditError("identity", str(e)) from None
    return h


# ---------------------------------------------------------------------------
# text edits on conventional files
# ---------------------------------------------------------------------------
def text_diff(a: HarnessArtifact, b: HarnessArtifact) -> dict[str, str]:
    out = {}
    for v in VIEWS:
        if a.files[v] != b.files[v]:
            out[v] = "".join(difflib.unified_diff(a.files[v].splitlines(True), b.files[v].splitlines(True),
                                                  a.filename(v), b.filename(v)))
    return out


def apply_search_replace(text: str, edits: list[dict]) -> str:
    for e in edits:
        if e["search"] not in text:
            raise EditError("search_not_found", e["search"][:80])
        text = text.replace(e["search"], e["replace"], 1)
    return text
