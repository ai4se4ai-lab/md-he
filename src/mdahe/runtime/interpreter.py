"""Small-step interpreter for harness models (operational semantics, Sec. 3 of
docs/formal/semantics.md).

Configuration: <H, s> with s = (q, V, M, L, E, T): control state q, typed
values V, memory contents M, ledger L, environment E (workspace + tools +
public contracts), trace T.  One step at task state q:

  [Invoke]   cap(q)=c, Pre(c,V) holds, ledger admits cost  =>  run c, emit event e, V' = V + out(c)
  [Exhaust]  ledger refuses cost                           =>  e = exhausted, q' = exhaustionState
  [Branch]   kind(q)=choice, table d                        =>  e = eval(d, V)
  [Select]   T(q,e) = transitions on e sorted by (-priority, id); q' = first whose target
             has visits < maxVisits; none => deadlock (failure, recorded)
  [Gate]     q' guarded by gate g and validator(g) not visited since last write => blocked (failure)
  [Final]    kind(q) in {success, failure} => stop

Model responses follow a stochastic kernel (live provider) or the deterministic
replay semantics (ReplayProvider).  Tool calls are executed sequentially, so
there are no concurrent results; ``fork``/``join`` are interpreted as
sequential interleaving in declaration order (documented restriction).
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

from ..metamodel.model import HarnessModel
from ..providers.base import Completion, Provider, approx_tokens
from .contracts import OPERATIONS, EnvContract, HostPolicy, op_events, success_events
from .state import Exhausted, Ledger, MemoryState, TraceEvent
from .tools import TestBackend, Workspace, apply_edits, extract_json, parse_edit_blocks, parse_edit_json

PHASE_OF_OP = {"localize": "analysis", "plan": "analysis", "write_patch": "repair", "apply_patch": "repair",
               "regression_check": "validation", "run_targeted": "validation", "read_files": "analysis"}


def resolve_path(obj, path: str):
    """Resolve 'a.b', 'a[].b.c' against a JSON-like object."""
    parts = path.split(".")
    cur = [obj]
    for p in parts:
        nxt = []
        many = p.endswith("[]")
        key = p[:-2] if many else p
        for c in cur:
            if isinstance(c, dict) and key in c:
                v = c[key]
                if many and isinstance(v, list):
                    nxt.extend(v)
                else:
                    nxt.append(v)
        cur = nxt
    if any(p.endswith("[]") for p in parts):
        return cur
    return cur[0] if cur else None


def test_source(root, test_id: str, max_lines: int = 60) -> str | None:
    """Source of one test function (pytest node id), including a parametrize decorator; None if not found."""
    import ast
    from pathlib import Path
    path, *names = test_id.split("::")
    p = Path(root) / path
    if not p.exists() or not names:
        return None
    try:
        text = p.read_text()
        tree = ast.parse(text)
    except (SyntaxError, UnicodeDecodeError):
        return None
    func = names[-1].split("[", 1)[0]
    scope = tree.body
    for cls in names[:-1]:
        node = next((n for n in scope if isinstance(n, ast.ClassDef) and n.name == cls), None)
        if node is None:
            return None
        scope = node.body
    fn = next((n for n in scope if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == func), None)
    if fn is None:
        return None
    start = min([fn.lineno] + [d.lineno for d in fn.decorator_list]) - 1
    lines = text.splitlines()[start:fn.end_lineno]
    return "\n".join(lines[:max_lines])


def render_report(env: EnvContract, failing: list[str], messages: str) -> dict:
    """Present the public failure report in the environment's current schema version."""
    if env.report_version == 1:
        return {"version": 1, "failed_tests": list(failing), "messages": messages}
    return {"version": 2, "failures": [{"test": {"id": t}} for t in failing], "messages": messages}


@dataclass
class RunResult:
    outcome: str                    # success | failure
    terminal: str
    reason: str
    trace: list
    ledger: dict
    values: dict
    blocked: list
    steps: int
    seconds: float
    stale_reads: int
    llm_calls: int
    gate_violations: int = 0
    deadlock: bool = False
    exhausted: str | None = None

    def to_json(self) -> dict:
        return {k: v for k, v in self.__dict__.items() if k != "values"} | {
            "values": {k: (v if len(json.dumps(v, default=str)) < 4000 else "<large>") for k, v in self.values.items()}}


class Interpreter:
    def __init__(self, model: HarnessModel, provider: Provider, tests: TestBackend, ws: Workspace,
                 memory: MemoryState, env: EnvContract, host: HostPolicy, *, seed: int = 0, epoch: int = 0,
                 snapshot_dir: Path | None = None, max_steps: int = 200, temperature: float = 0.0,
                 max_output_tokens: int = 2048, adaptive: bool = False):
        self.m, self.provider, self.tests, self.ws = model, provider, tests, ws
        self.memory, self.env, self.host = memory, env, host
        self.seed, self.epoch = seed, epoch
        self.snapshot_dir = snapshot_dir
        self.max_steps, self.temperature, self.max_output_tokens = max_steps, temperature, max_output_tokens
        self.adaptive = adaptive   # FIXED baseline: reads public docs aliases and adapts bindings at runtime
        b = model.deref1(model.harness, "budget")
        reserved = sum(a.attrs.get("testRuns", 0) for a in model.deref(b, "allocations") if a.attrs.get("reserved")) if b else 0
        self.ledger = Ledger(
            model_limits={"llm_calls": b.attrs["maxLLMCalls"], "tokens": b.attrs["maxTokens"],
                          "tool_calls": b.attrs["maxToolCalls"], "test_runs": b.attrs["maxTestRuns"]} if b else {},
            host_limits={"llm_calls": host.max_llm_calls, "tokens": host.max_tokens,
                         "tool_calls": host.max_tool_calls, "test_runs": host.max_test_runs},
            reserved_tests=reserved)
        self.trace: list[TraceEvent] = []
        self.values: dict = {}
        self.llm_log: list[dict] = []
        self.gate_violations = 0

    # ------------------------------------------------------------------
    def run(self, requirement: str, failing: list[str], messages: str, passed: list[str] | None = None) -> RunResult:
        t0 = time.perf_counter()
        m = self.m
        wf = m.deref1(m.harness, "workflow")
        states = {s.id: s for s in m.deref(wf, "states")}
        out: dict[str, list] = {}
        for t in m.deref(wf, "transitions"):
            out.setdefault(t.ref1("source"), []).append(t)
        for k in out:
            out[k].sort(key=lambda t: (-t.attrs.get("priority", 0), t.id))
        gates = []
        g = m.deref1(m.harness, "governance")
        if g:
            gates = [(gt.ref1("guarded"), gt.ref1("validator")) for gt in m.deref(g, "gates")]
        write_scope = g.attrs.get("writeScope") if g else None
        b = m.deref1(m.harness, "budget")
        exhaust_state = b.ref1("exhaustionState") if b else None

        self.inputs = {"requirement": requirement, "failing": list(failing), "messages": messages,
                       "passed": list(passed or []),
                       "report": render_report(self.env, failing, messages)}
        visits = {sid: 0 for sid in states}
        validated: set[str] = set()
        q = wf.ref1("initial")
        visits[q] = 1
        if self.snapshot_dir:
            self.ws.snapshot("call_start", self.snapshot_dir)
            self.ws.snapshot("validated", self.snapshot_dir)
        reason, exhausted, deadlock = "", None, False
        step = 0
        while True:
            s = states[q]
            kind = s.attrs["kind"]
            if kind in ("success", "failure"):
                reason = reason or kind
                break
            step += 1
            if step > self.max_steps:
                reason = "step_limit"; q = self._failure_state(states); break
            cap = m.deref1(s, "capability")
            try:
                if kind == "choice":
                    ev = self._decide(s)
                else:
                    ev = self._invoke(s, cap, write_scope)
            except Exhausted as e:
                exhausted = f"{e.resource}:{e.limit_kind}"
                self.trace.append(TraceEvent(step, s.attrs["name"], "exhausted", cap.attrs["name"] if cap else None,
                                             {"resource": e.resource, "limit": e.limit_kind}))
                if exhaust_state and exhaust_state in states and visits.get(exhaust_state, 0) < states[exhaust_state].attrs.get("maxVisits", 1):
                    q = exhaust_state; visits[q] += 1
                    continue
                q = self._failure_state(states); reason = "exhausted"; break
            # gate / validation bookkeeping
            eff = set(cap.attrs.get("effects", [])) if cap else set()
            if "write_repo" in eff and ev in (success_events(m, cap) if cap else []):
                validated = set()
            if "restore_repo" in eff:
                validated = {gg for gg, _ in gates}
            for gg, vv in gates:
                if q == vv:
                    validated.add(gg)
            self.trace[-1].event = ev
            nxt = None
            for t in out.get(q, []):
                if t.attrs["event"] != ev:
                    continue
                tgt = t.ref1("target")
                if tgt in states and visits[tgt] < states[tgt].attrs.get("maxVisits", 1):
                    nxt = tgt; break
            if nxt is None:
                deadlock = True
                reason = f"deadlock:{s.attrs['name']}:{ev}"
                q = self._failure_state(states); break
            blocked = [gg for gg, vv in gates if nxt == gg and gg not in validated]
            if blocked:
                self.gate_violations += 1
                self.trace.append(TraceEvent(step, states[nxt].attrs["name"], "gate_blocked", None, {}))
                reason = "gate_blocked"; q = self._failure_state(states); break
            q = nxt
            visits[q] += 1
        res = RunResult(states[q].attrs["kind"] if q in states else "failure", states[q].attrs["name"],
                        reason, [t.to_json() for t in self.trace], dict(self.ledger.used), self.values,
                        list(self.ws.blocked), step, time.perf_counter() - t0, self.memory.stale_reads,
                        self.ledger.used["llm_calls"], self.gate_violations, deadlock, exhausted)
        return res

    def _failure_state(self, states):
        for sid, s in states.items():
            if s.attrs["kind"] == "failure":
                return sid
        return next(iter(states))

    # ------------------------------------------------------------------
    def _decide(self, s) -> str:
        m = self.m
        dt = m.deref1(s, "decision")
        vals = []
        for i in m.deref(dt, "inputs"):
            v = resolve_path(self.values, i.attrs["source"])
            v = str(v) if v is not None else "unknown"
            if v not in i.attrs["domain"]:
                v = "unknown" if "unknown" in i.attrs["domain"] else v
            vals.append(v)
        rules = m.deref(dt, "rules")
        hits = [r for r in rules if all(c in ("-", v) for c, v in zip(r.attrs["conditions"], vals))]
        hp = dt.attrs.get("hitPolicy", "FIRST")
        if hp == "PRIORITY":
            hits.sort(key=lambda r: -r.attrs.get("priority", 0))
        if hp == "UNIQUE" and len({r.attrs["outcome"] for r in hits}) > 1:
            ev = "decision_conflict"
        elif hits:
            ev = hits[0].attrs["outcome"]
        else:
            ev = dt.attrs.get("defaultOutcome") or "no_rule"
        self.trace.append(TraceEvent(len(self.trace) + 1, s.attrs["name"], ev, None, {"inputs": vals}))
        return ev

    def _invoke(self, s, cap, write_scope) -> str:
        m = self.m
        op = cap.attrs["operation"]
        phase = PHASE_OF_OP.get(op, "other")
        te = TraceEvent(len(self.trace) + 1, s.attrs["name"], "?", cap.attrs["name"], {"op": op})
        self.trace.append(te)
        # inputs (precondition: required ports bound)
        for p in m.deref(cap, "inputs"):
            if p.attrs.get("required", True) and p.attrs["name"] not in self.values:
                te.detail["missing_input"] = p.attrs["name"]
                return "error"
        impl = cap.attrs["impl"]
        if impl == "llm":
            return self._llm(s, cap, op, phase, te)
        if impl == "tool":
            self.ledger.charge("tool_calls", 1, phase=phase)
            return self._tool(s, cap, op, phase, te, write_scope)
        return self._builtin(s, cap, op, te)

    # ------------------------- context (X) and prompt (P) -------------------
    def _source_value(self, src):
        k, f = src.attrs["kind"], src.attrs.get("field", "")
        if src.attrs.get("scope", "public") != "public":
            return None   # scope enforced before ranking
        if k == "requirement":
            return self.inputs["requirement"] if f == "text" else None
        if k == "report":
            path = self.env.report_fields.get(f)
            if path is None and self.adaptive and f in self.env.aliases:
                path = self.env.report_fields.get(self.env.aliases[f])
            if path is None:
                self.memory.stale_reads += 1        # binding to a field the public report no longer offers
                return None
            return resolve_path(self.inputs["report"], path)
        if k == "tool_output":
            return self.values.get(f)
        if k == "memory":
            ms = self.m.deref1(src, "memory")
            if ms is None:
                return None
            cur = sorted(set(self.inputs["failing"]) | set(self.values.get("regression", {}).get("lost", [])))
            return self.memory.read(ms.attrs["name"], f, ms.attrs.get("schemaVersion", 1), cur,
                                    adaptive=self.adaptive)
        return None

    def assemble(self, ctxp) -> dict[str, str]:
        """Scope filter -> rank -> deterministic tie-break -> token-budgeted truncation."""
        items = []
        for idx, src in enumerate(self.m.deref(ctxp, "sources")):
            v = self._source_value(src)
            if v is None:
                continue
            text = v if isinstance(v, str) else "\n".join(map(str, v)) if isinstance(v, list) else json.dumps(v)
            if not text.strip():
                text = "(none)"
            items.append({"src": src, "name": src.attrs["name"], "text": text, "prio": src.attrs.get("priority", 0),
                          "idx": idx, "memory": src.attrs["kind"] == "memory"})
        rk = ctxp.attrs.get("ranking", "priority")
        if rk == "priority":
            items.sort(key=lambda it: (-it["prio"], it["name"]))
        elif rk == "newly_lost_first":
            items.sort(key=lambda it: (0 if it["memory"] else 1, -it["prio"], it["name"]))
        elif rk == "recency":
            items.sort(key=lambda it: (-it["idx"], it["name"]))
        else:  # fifo
            items.sort(key=lambda it: (it["idx"], it["name"]))
        budget = ctxp.attrs["tokenLimit"] - ctxp.attrs.get("reserveTokens", 0)
        trunc = ctxp.attrs.get("truncation", "tail")
        out = {}
        self._truncated = []
        for it in items:
            need = approx_tokens(it["text"])
            if budget <= 0:
                out[it["name"]] = None      # displaced
                continue
            if need > budget:
                chars = budget * 4
                t = it["text"]
                it["text"] = (t[:chars] if trunc == "tail" else t[-chars:] if trunc == "head"
                              else t[:chars // 2] + "\n...\n" + t[-chars // 2:])
                need = budget
                self._truncated.append(it["name"])
            budget -= need
            out[it["name"]] = it["text"]
        return out

    def render_prompt(self, prompt, ctxp) -> tuple[str, dict]:
        ctx = self.assemble(ctxp) if ctxp else {}
        text = prompt.attrs["text"]
        filled, extra = {}, []
        for v in self.m.deref(prompt, "variables"):
            src = self.m.deref1(v, "source")
            val = ctx.get(src.attrs["name"]) if src is not None else None
            filled[v.attrs["name"]] = val
            ph = "{{" + v.attrs["name"] + "}}"
            if ph in text:
                text = text.replace(ph, val if val is not None else "(none)")
            elif val is not None:
                extra.append(f"## {v.attrs['name'].replace('_', ' ')}\n{val}")
        if extra:
            text += "\n\n" + "\n\n".join(extra)
        return text, {"displaced": [k for k, v in ctx.items() if v is None],
                      "truncated": list(getattr(self, "_truncated", [])),
                      "context_tokens": sum(approx_tokens(v) for v in ctx.values() if v)}

    # ------------------------- LLM capabilities ------------------------------
    def _call_llm(self, prompt_text: str, role: str, phase: str, seed_offset: int = 0) -> Completion:
        self.ledger.charge("llm_calls", 1, phase=phase)
        if self.ledger.remaining("tokens") <= 0:
            raise Exhausted("tokens", "model")
        msgs = [{"role": "system", "content": f"You are the {role} agent of a software maintenance team. "
                                              f"Follow the requested output format exactly."},
                {"role": "user", "content": prompt_text}]
        c = self.provider.complete(msgs, seed=self.seed * 1000 + self.epoch * 10 + seed_offset,
                                   temperature=self.temperature, max_tokens=self.max_output_tokens, role=role)
        used = (c.input_tokens or approx_tokens(prompt_text)) + (c.output_tokens or approx_tokens(c.text))
        self.ledger.add_tokens(used)
        self.llm_log.append({"request_hash": c.request_hash, "phase": phase, "input_tokens": c.input_tokens,
                             "output_tokens": c.output_tokens, "seconds": round(c.seconds, 3), "error": c.error,
                             "cached": c.cached, "text": (c.text or "")[:12000]})
        return c

    def _llm(self, s, cap, op, phase, te) -> str:
        m = self.m
        prompt, ctxp, strat = m.deref1(s, "prompt"), m.deref1(s, "context"), m.deref1(s, "strategy")
        text, info = self.render_prompt(prompt, ctxp)
        te.detail.update(info)
        schema = prompt.attrs["outputSchema"]
        kind = strat.attrs.get("kind", "direct") if strat else "direct"
        k = strat.attrs.get("candidates", 1) if strat else 1
        if kind == "plan_review":
            plan = self._call_llm(text + "\n\nFirst write a short numbered plan (max 6 lines) of the edits you "
                                         "will make and which existing tests must keep passing. Do not write code yet.",
                                  prompt.attrs["role"], phase)
            text = text + "\n\n## plan (reviewed)\n" + plan.text.strip()[:2000]
        cands = []
        for i in range(max(1, k if kind == "multi_candidate" else 1)):
            c = self._call_llm(text, prompt.attrs["role"], phase, seed_offset=i)
            if c.error:
                te.detail["provider_error"] = c.error
            parsed = self._parse(schema, c.text)
            if parsed is not None:
                cands.append(parsed)
        te.detail["candidates"] = len(cands)
        if not cands:
            return "invalid_output"
        chosen = cands[0]
        if kind == "multi_candidate" and schema in ("EditBlocks", "EditJSON"):
            # selection: prefer candidates whose edits all match the current files (dry run)
            def score(edits):
                okc = 0
                for e in edits:
                    src = self.ws.read(e["path"], 100000) or ""
                    okc += int(bool(e["search"]) and e["search"] in src)
                return (okc == len(edits), okc, -sum(len(e["replace"]) for e in edits))
            chosen = max(cands, key=score)
        outs = [p.attrs["name"] for p in m.deref(cap, "outputs")]
        if schema == "FileList":
            files = [f for f in chosen if isinstance(f, str)]
            src_files = set(self.ws.source_files())
            files = [f.lstrip("./") for f in files if f.lstrip("./") in src_files][:3]
            if not files:
                return "invalid_output"
            self.values[outs[0] if outs else "files"] = files
        else:
            self.values[outs[0] if outs else "edits"] = chosen
            te.detail["edits"] = [{"path": e["path"], "search_lines": e["search"].count("\n") + 1} for e in chosen]
        return "ok"

    @staticmethod
    def _parse(schema: str, text: str):
        if schema == "FileList":
            obj = extract_json(text)
            if isinstance(obj, dict) and isinstance(obj.get("files"), list):
                return obj["files"]
            return None
        if schema == "EditBlocks":
            e = parse_edit_blocks(text)
            return e or None
        if schema == "EditJSON":
            e = parse_edit_json(text)
            return e or None
        return text.strip() or None

    # ------------------------- tools -----------------------------------------
    def _tool(self, s, cap, op, phase, te, write_scope) -> str:
        m = self.m
        tool = m.deref1(cap, "tool")
        proto = (tool.attrs["protocol"], tool.attrs["version"]) if tool else None
        from .contracts import ADAPTERS
        adapter = tool.attrs["adapter"] if tool else None
        if adapter not in self.env.adapters and self.adaptive and adapter in self.env.aliases:
            adapter = self.env.aliases[adapter]
            proto = ADAPTERS[adapter]
        if tool is None or adapter not in self.env.adapters:
            te.detail["adapter_unavailable"] = tool.attrs["adapter"] if tool else None
            return "error" if "error" in (tool.attrs.get("failureTypes", []) if tool else []) else "infra_error"
        outs = [p.attrs["name"] for p in m.deref(cap, "outputs")]
        if op == "read_tests":
            # source of the currently failing (public, read-only) tests named in the requirement
            specs = []
            for tid in list(self.inputs["failing"])[:3]:
                src = test_source(self.ws.root, tid)
                if src:
                    specs.append(f"### {tid}\n{src}")
            if not specs:
                return "error"
            self.values[outs[0] if outs else "test_specs"] = "\n\n".join(specs)
            return "ok"
        if op == "read_files":
            files = self.values.get("files", [])
            chunks = []
            for f in files:
                txt = self.ws.read(f)
                if txt is None:
                    continue
                numbered = "\n".join(f"{i+1:4d}| {l}" for i, l in enumerate(txt.splitlines()))
                chunks.append(f"### {f}\n{numbered}")
            if not chunks:
                return "error"
            self.values[outs[0] if outs else "snippets"] = "\n\n".join(chunks)
            return "ok"
        if op == "apply_patch":
            edits = self.values.get("edits", [])
            r = apply_edits(self.ws, edits, write_scope)
            te.detail["apply"] = r
            if "apply_feedback" in outs:     # declared diagnostic port (see rule AddOutputPort)
                self.values["apply_feedback"] = (
                    "Previous edit attempt: " + "; ".join(
                        f"{f['path']}: {f['reason']}" for f in r["failed"]) +
                    ". SEARCH must copy existing lines exactly, without line-number prefixes."
                    if r["failed"] else "")
            if not r["applied"]:
                return "error"
            self.values[outs[0] if outs else "applied"] = r
            return "ok"
        if op in ("run_targeted", "regression_check"):
            validation = op == "regression_check" or phase == "validation"
            if op == "regression_check":
                store = next((e.split(":", 1)[1] for e in cap.attrs.get("effects", []) if e.startswith("read_memory:")), None)
                ms = m.by_name("MemoryStore", store) if store else None
                ids = self.memory.read(store, "ids", ms.attrs.get("schemaVersion", 1), [],
                                       adaptive=self.adaptive) if ms else []
                if not ids:
                    te.detail["vacuous"] = True
                    self.values[outs[0] if outs else "regression"] = {"lost": []}
                    return "pass"
                target = ids
            else:
                target = list(self.inputs["failing"])[:20]
                if not target:
                    return "pass"
            self.ledger.charge("test_runs", 1, phase="validation", validation=validation)
            run = self.tests.run(self.ws.root, target, timeout=tool.attrs.get("timeoutSec", 600))
            te.detail["tests"] = {"n": len(target), "passed": len(run.passed), "seconds": round(run.seconds, 2)}
            if run.timed_out:
                return "timeout"
            fails = [t for t in target if run.outcomes.get(t) != "passed"]
            if run.collection_error and not run.outcomes:
                return "collection_error" if proto == ("pytest-json", 2) else "error"
            if run.infra_error:
                return "infra_error" if proto == ("pytest-json", 2) else "error"
            self.values[outs[0] if outs else "report_out"] = {"failing": fails, "passed": run.passed}
            if op == "regression_check":
                self.values["regression"] = {"lost": fails}
                te.detail["lost"] = fails[:20]
                if not fails and self.snapshot_dir:
                    self.ws.snapshot("validated", self.snapshot_dir)
            return "fail" if fails else "pass"
        return "error"

    def _builtin(self, s, cap, op, te) -> str:
        outs = [p.attrs["name"] for p in self.m.deref(cap, "outputs")]
        if op == "read_inputs":
            for o in outs:
                if o == "requirement":
                    self.values["requirement"] = self.inputs["requirement"]
                elif o == "report":
                    self.values["report"] = self.inputs["report"]
                elif o == "file_list":
                    self.values["file_list"] = self.ws.source_files()[:300]
            return "ok"
        if op == "restore_validated":
            ok = self.ws.restore("validated")
            te.detail["restored"] = ok
            self.values[outs[0] if outs else "restored"] = ok
            return "ok"
        return "error"
