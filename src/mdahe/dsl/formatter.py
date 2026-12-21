"""Deterministic serializer: model -> canonical DSL text (one file per view).

``compile(format(m)) == m`` up to canonical JSON (tested in tests/unit).
Ordering is by stable ID, except workflow states keep declaration order of
the containment list, which is itself part of the model.
"""
from __future__ import annotations

import json

from ..metamodel.model import HarnessModel, Obj


def _q(s: str) -> str:
    return json.dumps(s)


def _nm(m: HarnessModel, oid: str | None) -> str:
    return m[oid].attrs["name"] if oid else ""


def _names(xs) -> str:
    return "[" + ", ".join(xs) + "]"


def fmt_behaviour(m: HarnessModel) -> str:
    h = m.harness
    out = [f"harness {h.attrs['name']} version {h.attrs.get('version', 0)}", ""]
    wf = m.deref1(h, "workflow")
    out.append(f"workflow {wf.attrs['name']} initial {_nm(m, wf.ref1('initial'))} {{")
    for s in m.deref(wf, "states"):
        parts = [f"  state {s.attrs['name']} {s.attrs['kind']}"]
        for ref, kw in (("capability", "cap"), ("prompt", "prompt"), ("context", "context"),
                        ("strategy", "strategy"), ("decision", "decision")):
            if s.ref1(ref):
                parts.append(f"{kw} {_nm(m, s.ref1(ref))}")
        if s.attrs.get("maxVisits", 1) != 1:
            parts.append(f"visits {s.attrs['maxVisits']}")
        if s.attrs.get("joinPolicy", "none") != "none":
            parts.append(f"joinpolicy {s.attrs['joinPolicy']}")
        out.append(" ".join(parts))
    for t in m.deref(wf, "transitions"):
        line = f"  {_nm(m, t.ref1('source'))} --{t.attrs['event']}--> {_nm(m, t.ref1('target'))}"
        if t.attrs.get("priority", 0):
            line += f" priority {t.attrs['priority']}"
        out.append(line)
    out.append("}")
    for st in m.deref(h, "strategies"):
        line = f"strategy {st.attrs['name']} kind {st.attrs['kind']}"
        if st.attrs.get("candidates", 1) != 1:
            line += f" candidates {st.attrs['candidates']}"
        if st.attrs.get("selection", "first") != "first":
            line += f" selection {_q(st.attrs['selection'])}"
        out += ["", line]
    for dt in m.deref(h, "decisions"):
        line = f"decision {dt.attrs['name']} hit {dt.attrs['hitPolicy']}"
        if dt.attrs.get("defaultOutcome"):
            line += f" default {dt.attrs['defaultOutcome']}"
        out += ["", line + " {"]
        for i in m.deref(dt, "inputs"):
            out.append(f"  input {i.attrs['name']} from {_q(i.attrs['source'])} : " + " | ".join(i.attrs["domain"]))
        for r in m.deref(dt, "rules"):
            rname = r.id.split(".")[-1]
            line = f"  rule {rname} [" + ", ".join(r.attrs["conditions"]) + f"] -> {r.attrs['outcome']}"
            if r.attrs.get("priority", 0):
                line += f" priority {r.attrs['priority']}"
            out.append(line)
        out.append("}")
    return "\n".join(out) + "\n"


def fmt_information(m: HarnessModel) -> str:
    h = m.harness
    out: list[str] = []
    for sc in m.deref(h, "schemas"):
        out.append(f"schema {sc.attrs['name']} version {sc.attrs['version']} {{")
        for f in m.deref(sc, "fields"):
            out.append(f"  field {f.attrs['name']} : {f.attrs['type']} at {_q(f.attrs['path'])}")
        out += ["}", ""]
    for mem in m.deref(h, "memories"):
        line = (f"memory {mem.attrs['name']} scope {mem.attrs['scope']} key {_q(mem.attrs['keyField'])} "
                f"retain {mem.attrs['retention']}")
        if mem.attrs.get("expiryEpochs", 0):
            line += f" expiry {mem.attrs['expiryEpochs']}"
        line += " dedup" if mem.attrs.get("dedup", True) else " nodedup"
        line += f" update {mem.attrs.get('updatePolicy', 'upsert')}"
        if mem.ref1("schema"):
            line += f" schema {_nm(m, mem.ref1('schema'))} version {mem.attrs.get('schemaVersion', 1)}"
        line += f" writeOn {_names(mem.attrs.get('writeOn', []))}"
        out += [line, ""]
    for c in m.deref(h, "contexts"):
        line = f"context {c.attrs['name']} limit {c.attrs['tokenLimit']}"
        if c.attrs.get("reserveTokens", 0):
            line += f" reserve {c.attrs['reserveTokens']}"
        line += f" rank {c.attrs.get('ranking', 'priority')} truncate {c.attrs.get('truncation', 'tail')}"
        out.append(line + " {")
        for s in m.deref(c, "sources"):
            line = f"  source {s.attrs['name']} : {s.attrs['kind']}"
            if s.attrs.get("field"):
                line += f" field {_q(s.attrs['field'])}"
            if s.ref1("schema"):
                line += f" schema {_nm(m, s.ref1('schema'))}"
            if s.ref1("memory"):
                line += f" store {_nm(m, s.ref1('memory'))}"
            if s.attrs.get("priority", 0):
                line += f" priority {s.attrs['priority']}"
            if s.attrs.get("scope", "public") != "public":
                line += f" scope {s.attrs['scope']}"
            out.append(line)
        out += ["}", ""]
    for p in m.deref(h, "prompts"):
        out.append(f"prompt {p.attrs['name']} role {_q(p.attrs['role'])} version {p.attrs['version']} "
                   f"output {p.attrs['outputSchema']} {{")
        for v in m.deref(p, "variables"):
            line = f"  var {v.attrs['name']} : {v.attrs['type']}"
            if not v.attrs.get("required", True):
                line += " optional"
            src = m.get(v.ref1("source"))
            if src:
                ctx = m.container_of(src.id)[0]
                line += f" from {m[ctx].attrs['name']}.{src.attrs['name']}"
            out.append(line)
        out += [f"  text {_q(p.attrs['text'])}", "}", ""]
    return "\n".join(out)


def fmt_capability(m: HarnessModel) -> str:
    h = m.harness
    out: list[str] = []
    for t in m.deref(h, "tools"):
        line = (f"tool {t.attrs['name']} protocol {_q(t.attrs['protocol'])} version {t.attrs['version']} "
                f"adapter {_q(t.attrs['adapter'])} timeout {t.attrs.get('timeoutSec', 600)} "
                f"failures {_names(t.attrs.get('failureTypes', []))} permissions {_names(t.attrs.get('permissions', []))}")
        if t.attrs.get("deprecated"):
            line += " deprecated"
        out += [line, ""]
    for c in m.deref(h, "capabilities"):
        line = f"capability {c.attrs['name']} op {_q(c.attrs['operation'])} {c.attrs['impl']}"
        if c.ref1("tool"):
            line += f" uses {_nm(m, c.ref1('tool'))}"
        line += f" effects {_names(c.attrs.get('effects', []))}"
        if c.attrs.get("pre", "true") != "true":
            line += f" pre {_q(c.attrs['pre'])}"
        if c.attrs.get("post", "true") != "true":
            line += f" post {_q(c.attrs['post'])}"
        out.append(line + " {")
        for feat, kw in (("inputs", "in"), ("outputs", "out")):
            for p in m.deref(c, feat):
                out.append(f"  {kw} {p.attrs['name']} : {p.attrs['type']}" + ("" if p.attrs.get("required", True) else " optional"))
        out += ["}", ""]
    return "\n".join(out)


def fmt_operations(m: HarnessModel) -> str:
    h = m.harness
    b = m.deref1(h, "budget")
    a = b.attrs
    line = (f"budget llm {a['maxLLMCalls']} tokens {a['maxTokens']} tools {a['maxToolCalls']} "
            f"tests {a['maxTestRuns']} wall {a['maxWallSec']}")
    if b.ref1("exhaustionState"):
        line += f" exhaust {_nm(m, b.ref1('exhaustionState'))}"
    out = [line + " {"]
    for al in m.deref(b, "allocations"):
        line = f"  alloc {al.attrs['phase']}"
        if al.attrs.get("llmCalls", 0):
            line += f" llm {al.attrs['llmCalls']}"
        if al.attrs.get("testRuns", 0):
            line += f" tests {al.attrs['testRuns']}"
        if al.attrs.get("reserved"):
            line += " reserved"
        out.append(line)
    out += ["}", ""]
    g = m.deref1(h, "governance")
    line = (f"governance permissions {_names(g.attrs.get('permissions', []))} scope "
            "[" + ", ".join(_q(s) for s in g.attrs.get("writeScope", [])) + "]")
    if not g.attrs.get("audit", True):
        line += " noaudit"
    out.append(line + " {")
    for gt in m.deref(g, "gates"):
        out.append(f"  gate {gt.attrs['name']} {gt.attrs['kind']} guard {_nm(m, gt.ref1('guarded'))} "
                   f"via {_nm(m, gt.ref1('validator'))}")
    out.append("}")
    return "\n".join(out) + "\n"


FORMATTERS = {"Behaviour": fmt_behaviour, "Information": fmt_information,
              "Capability": fmt_capability, "Operations": fmt_operations}


def format_model(m: HarnessModel) -> dict[str, str]:
    return {v: f(m) for v, f in FORMATTERS.items()}
