"""Bridge between the metamodel specification and EMF Ecore (via PyEcore).

* :func:`build_epackage` constructs the Ecore package ``harness`` (nsURI
  versioned) with the four view sub-packages.
* :func:`save_ecore` writes ``metamodel/harness.ecore``.
* :func:`to_xmi` / :func:`from_xmi` serialize M1 models as XMI that conform to
  the generated Ecore package, so models can be opened in Eclipse EMF tools.
"""
from __future__ import annotations

from pathlib import Path

from pyecore.ecore import (EAttribute, EBoolean, EClass, EDouble, EEnum, EInt,
                           EPackage, EReference, EString)
from pyecore.resources import URI, ResourceSet

from .model import HarnessModel, Obj
from .spec import CLASSES, ENUMS, MM_NAME, MM_NSURI, UNBOUNDED, VIEWS

_PRIM = {"EString": EString, "EInt": EInt, "EBoolean": EBoolean, "EDouble": EDouble}
_CACHE: dict[str, object] = {}


def build_epackage() -> EPackage:
    if "pkg" in _CACHE:
        return _CACHE["pkg"]
    root = EPackage(MM_NAME, nsURI=MM_NSURI, nsPrefix=MM_NAME)
    subs = {}
    for v in VIEWS:
        sp = EPackage(v.lower(), nsURI=f"{MM_NSURI}/{v.lower()}", nsPrefix=v.lower()[:4])
        root.eSubpackages.append(sp)
        subs[v] = sp
    enums = {}
    for en, lits in ENUMS.items():
        e = EEnum(en, literals=list(lits))
        root.eClassifiers.append(e)
        enums[en] = e
    eclasses = {}
    for name, spec in CLASSES.items():
        ec = EClass(name)
        eclasses[name] = ec
        (subs[spec.view] if spec.view else root).eClassifiers.append(ec)
    # id attribute shared by all classes (stable global identity)
    for name, spec in CLASSES.items():
        ec = eclasses[name]
        ec.eStructuralFeatures.append(EAttribute("gid", EString, iD=True, lower=1))
        for a, s in spec.attrs.items():
            t = enums[s.type] if s.type in enums else _PRIM[s.type]
            ec.eStructuralFeatures.append(EAttribute(a, t, lower=s.lower, upper=s.upper))
        for r, rs in spec.refs.items():
            ec.eStructuralFeatures.append(
                EReference(r, eclasses[rs.target], lower=rs.lower, upper=rs.upper,
                           containment=rs.containment))
    _CACHE["pkg"], _CACHE["classes"] = root, eclasses
    return root


def save_ecore(path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    rset = ResourceSet()
    res = rset.create_resource(URI(str(path)))
    res.append(build_epackage())
    res.save()
    return path


def _eclass(name: str) -> EClass:
    build_epackage()
    return _CACHE["classes"][name]


def to_eobjects(model: HarnessModel):
    build_epackage()
    eobjs = {}
    for o in model.all():
        eo = _eclass(o.cls)()
        eo.gid = o.id
        spec = CLASSES[o.cls]
        for a, s in spec.attrs.items():
            v = o.attrs.get(a)
            if v is None:
                continue
            if s.upper == UNBOUNDED or s.upper > 1:
                getattr(eo, a).extend(v)
            elif s.type in ENUMS:
                setattr(eo, a, _CACHE["pkg"].getEClassifier(s.type).getEEnumLiteral(v))
            else:
                setattr(eo, a, v)
        eobjs[o.id] = eo
    # containment first so that XMI paths are stable
    for o in model.all():
        spec = CLASSES[o.cls]
        for r, rs in sorted(spec.refs.items(), key=lambda kv: not kv[1].containment):
            for t in o.refs.get(r, []):
                if t not in eobjs:
                    continue
                if rs.upper == UNBOUNDED or rs.upper > 1:
                    getattr(eobjs[o.id], r).append(eobjs[t])
                else:
                    setattr(eobjs[o.id], r, eobjs[t])
    return eobjs[model.root]


def to_xmi(model: HarnessModel, path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    rset = ResourceSet()
    pkg = build_epackage()
    rset.metamodel_registry[pkg.nsURI] = pkg
    for sp in pkg.eSubpackages:
        rset.metamodel_registry[sp.nsURI] = sp
    res = rset.create_resource(URI(str(path)))
    res.append(to_eobjects(model))
    res.save()
    # Workaround (PyEcore 0.15.2): empty many-valued EAttributes are written
    # as the literal string "EOrderedSet()".  Remove them so that the XMI is
    # valid for EMF and round-trips (tested in tests/unit/test_metamodel.py).
    import re as _re
    txt = path.read_text()
    path.write_text(_re.sub(r'\s\w+="EOrderedSet\(\)"', "", txt))
    return path


def from_xmi(path: str | Path) -> HarnessModel:
    rset = ResourceSet()
    pkg = build_epackage()
    rset.metamodel_registry[pkg.nsURI] = pkg
    for sp in pkg.eSubpackages:
        rset.metamodel_registry[sp.nsURI] = sp
    res = rset.get_resource(URI(str(path)))
    root = res.contents[0]
    objs: dict[str, Obj] = {}
    allobjs = [root] + list(root.eAllContents())
    for eo in allobjs:
        name = eo.eClass.name
        spec = CLASSES[name]
        attrs = {}
        for a, s in spec.attrs.items():
            v = getattr(eo, a)
            if s.upper == UNBOUNDED or s.upper > 1:
                attrs[a] = [x for x in v if x != "EOrderedSet()"]
            elif v is not None:
                attrs[a] = v.name if s.type in ENUMS else v
        objs[eo.gid] = Obj(eo.gid, name, attrs, {})
    for eo in allobjs:
        spec = CLASSES[eo.eClass.name]
        refs = {}
        for r, rs in spec.refs.items():
            v = getattr(eo, r)
            if rs.upper == UNBOUNDED or rs.upper > 1:
                ts = [x.gid for x in v]
            else:
                ts = [v.gid] if v is not None else []
            if ts:
                refs[r] = ts
        objs[eo.gid].refs = refs
    return HarnessModel(objs, root.gid)
