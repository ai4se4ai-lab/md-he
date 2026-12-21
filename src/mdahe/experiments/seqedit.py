"""E2-seq: sequential harness editing by an LLM editor under different representations and checkers.

A chain of change intents (with environment shifts) is realised step by step by the same LLM
editor.  Each arm starts every step from ITS OWN current harness, so mistakes compound.

Arms (same editor model, prompt skeleton and repair budget):
  PY     conventional Python views (mask 0000); checker = syntax + shape checks
  DSL-U  DSL views (mask 1111);                 checker = DSL syntax only
  DSL-C  DSL views (mask 1111);                 checker = full verifier
  TYPED  typed graph operations (JSON);         checker = operation shape + full verifier (v4)
  RULES  rule-application plan (JSON);          checker = rule preconditions + full verifier

v4 (extended design, D18): three chains with different intent orders (CHAINS), a one-page language
reference in every prompt (REF_ON), seed-dependent prompt ordering (views, objects, rule catalogue) and
a consistency sentence in every change request.  The oracle chain reconciles each composite with the
environment and earlier changes (`reconcile`), because the composites alone are order-dependent.

Outcome oracles are independent of the verifier where possible:
  * witness predicates per intent (hand-written queries on the deployed model),
  * graph distance to the oracle chain (rules applied by the engine),
  * latent faults: full-verifier FAIL on a deployed harness (verifier-as-oracle; reported separately).
"""
from __future__ import annotations

import json
import random
import re
import time
from pathlib import Path

from ..dsl.compiler import load_dir
from ..evolution.edits import apply_typed_ops, graph_diff
from ..evolution.proposer import INTENTS
from ..harness import HarnessArtifact
from ..metamodel.model import HarnessModel
from ..metamodel.spec import CLASSES, ENUMS, VIEWS
from ..paths import REPO, RULES_DIR
from ..rewrite.engine import RuleError, RuleLibrary, apply_composite, apply_rule, apply_steps
from ..runtime.contracts import CONTRACTS
from ..verify.verifier import Verifier

CHAIN = [("RegressionEvidence", "S0"), ("RegressionAwareValidation", "S0"), ("ReportSchemaMigration", "S1"),
         ("ReplaceObsoleteTestTool", "S5"), ("PatchApplyRecovery", "S5"), ("LocalizationContextRepair", "S5"),
         ("RollbackOnBrokenBuild", "S5")]
# v4: two more chains with a different intent order; the contract shifts stay monotone (S0 -> S1 -> S5),
# so components added after a shift must follow the new environment (cross-intent interactions).
CHAINS = {
    "A": list(CHAIN),
    "B": [("PatchApplyRecovery", "S0"), ("RollbackOnBrokenBuild", "S0"), ("ReportSchemaMigration", "S1"),
          ("RegressionEvidence", "S1"), ("RegressionAwareValidation", "S1"), ("ReplaceObsoleteTestTool", "S5"),
          ("LocalizationContextRepair", "S5")],
    "C": [("LocalizationContextRepair", "S0"), ("RegressionEvidence", "S0"), ("ReportSchemaMigration", "S1"),
          ("ReplaceObsoleteTestTool", "S5"), ("RegressionAwareValidation", "S5"), ("RollbackOnBrokenBuild", "S5"),
          ("PatchApplyRecovery", "S5")],
}
ARMS = ["PY", "DSL-U", "DSL-C", "TYPED", "RULES"]
ARMS_V3 = ["PY", "DSL-U", "DSL-C", "RULES"]


# ---------------------------------------------------------------------------
# witness predicates (independent of the verifier)
# ---------------------------------------------------------------------------
def _st(m, name):
    return m.by_name("State", name)


def _edge(m, src, ev, dst):
    for t in m.all("Transition"):
        s, d = m.deref1(t, "source"), m.deref1(t, "target")
        if s and d and s.attrs["name"] == src and d.attrs["name"] == dst and t.attrs["event"] == ev:
            return True
    return False


def _src(m, ctx, **kw):
    c = m.by_name("ContextPolicy", ctx)
    if c is None:
        return None
    for s in m.deref(c, "sources"):
        if all(s.attrs.get(k) == v for k, v in kw.items()):
            return s
    return None


def _var_bound(m, prompt, src):
    p = m.by_name("PromptTemplate", prompt)
    return p is not None and src is not None and any(m.deref1(v, "source") is src for v in m.deref(p, "variables"))


def w_regression_evidence(m):
    st = m.by_name("MemoryStore", "PassedTests")
    s = _src(m, "PatchCtx", kind="memory", field="newly_lost")
    return {"store": st is not None, "source": s is not None and m.deref1(s, "memory") is st,
            "prompt_var": _var_bound(m, "PatchPrompt", s)}


def w_regression_validation(m):
    rc = _st(m, "RegressionCheck")
    cap = m.deref1(rc, "capability") if rc else None
    gate = any(m.deref1(g, "guarded") is _st(m, "Submit") and m.deref1(g, "validator") is rc for g in m.all("Gate")) if rc else False
    return {"state": rc is not None, "op": bool(cap and cap.attrs.get("operation") == "regression_check"),
            "after_apply": _edge(m, "ApplyPatch", "ok", "RegressionCheck"),
            "pass_edge": _edge(m, "RegressionCheck", "pass", "TargetedCheck"),
            "retry_edge": _edge(m, "RegressionCheck", "fail", "ReadContext"), "gate": gate}


def w_schema_migration(m):
    sc = m.by_name("ReportSchema", "Report")
    fields = {f.attrs["name"]: f.attrs.get("path") for f in m.deref(sc, "fields")} if sc else {}
    stale = [s for s in m.all("ContextSource") if s.attrs.get("field") == "failed_tests"]
    mem_ok = all(ms.attrs.get("schemaVersion") == 2 for ms in m.all("MemoryStore"))
    return {"schema_v2": bool(sc and sc.attrs.get("version") == 2), "field": fields.get("failing_ids") == "failures[].test.id",
            "old_field_gone": "failed_tests" not in fields, "no_stale_readers": not stale, "memory_v2": mem_ok}


def w_tool_replacement(m):
    t = m.by_name("Tool", "TestRunner")
    ft = set(t.attrs.get("failureTypes", [])) if t else set()
    users = [s for s in m.all("State") if (c := m.deref1(s, "capability")) is not None and m.deref1(c, "tool") is t]
    handled = all(any(m.deref1(tr, "source") is s and tr.attrs["event"] == ev for tr in m.all("Transition"))
                  for s in users for ev in ("collection_error", "infra_error"))
    return {"adapter_v2": bool(t and t.attrs.get("adapter") == "pytest_json_v2" and t.attrs.get("version") == 2),
            "failure_types": {"collection_error", "infra_error"} <= ft, "handled_everywhere": bool(users) and handled}


def w_patch_apply_recovery(m):
    cap = m.by_name("Capability", "ApplyPatch")
    port = any(p.attrs["name"] == "apply_feedback" for p in m.deref(cap, "outputs")) if cap else False
    s = _src(m, "PatchCtx", kind="tool_output", field="apply_feedback")
    return {"port": port, "source": s is not None, "prompt_var": _var_bound(m, "PatchPrompt", s),
            "retry_edge": _edge(m, "ApplyPatch", "error", "ReadContext")}


def w_localization_repair(m):
    c = m.by_name("ContextPolicy", "LocalizeCtx")
    files, latest = _src(m, "LocalizeCtx", name="files"), _src(m, "LocalizeCtx", name="latest")
    return {"limit": bool(c and c.attrs.get("tokenLimit", 0) >= 5000),
            "files_first": bool(files and (latest is None or files.attrs.get("priority", 0) > latest.attrs.get("priority", 0)))}


def w_rollback(m):
    rec = _st(m, "Recover")
    cap = m.deref1(rec, "capability") if rec else None
    out = {"recover_state": bool(cap and cap.attrs.get("operation") == "restore_validated"),
           "targeted_error": _edge(m, "TargetedCheck", "error", "Recover")}
    if _st(m, "RegressionCheck"):
        out["regression_error"] = _edge(m, "RegressionCheck", "error", "Recover")
    return out


WITNESS = {"RegressionEvidence": w_regression_evidence, "RegressionAwareValidation": w_regression_validation,
           "ReportSchemaMigration": w_schema_migration, "ReplaceObsoleteTestTool": w_tool_replacement,
           "PatchApplyRecovery": w_patch_apply_recovery, "LocalizationContextRepair": w_localization_repair,
           "RollbackOnBrokenBuild": w_rollback}


def witness(m: HarnessModel, upto: int, chain=None) -> dict:
    """Witness predicates of every intent up to step `upto` (inclusive): earlier changes must survive."""
    out = {}
    for iid, _ in (chain or CHAIN)[: upto + 1]:
        try:
            out[iid] = WITNESS[iid](m)
        except Exception as e:  # a malformed model fails the witness
            out[iid] = {"error": repr(e)[:200]}
    return out


def all_true(w: dict) -> bool:
    return all(v is True for d in w.values() for v in d.values())


# ---------------------------------------------------------------------------
# editors
# ---------------------------------------------------------------------------
FENCE = re.compile(r"```(?:[A-Za-z]+)?\s*\n?#\s*VIEW:\s*(Behaviour|Information|Capability|Operations)\s*\n(.*?)```", re.S)


# Interface names each change request must use (v3, D16). The proposer summaries leave these implicit;
# the witnesses check them, so without them the request is under-specified for every arm alike.
SPEC = {
    "RegressionEvidence": "Use a MemoryStore named PassedTests (trajectory scope) and a PatchCtx context source of "
                          "kind memory reading field newly_lost from PassedTests, bound to a PatchPrompt variable.",
    "RegressionAwareValidation": "Add a state RegressionCheck whose capability has operation regression_check; "
                                 "transitions ApplyPatch -ok-> RegressionCheck, RegressionCheck -pass-> TargetedCheck, "
                                 "RegressionCheck -fail-> ReadContext; a Gate that guards Submit with validator RegressionCheck.",
    "ReportSchemaMigration": "",
    "ReplaceObsoleteTestTool": "",
    "PatchApplyRecovery": "The PatchCtx source has kind tool_output and field apply_feedback and is bound to a "
                          "PatchPrompt variable; add the transition ApplyPatch -error-> ReadContext.",
    "LocalizationContextRepair": "",
    "RollbackOnBrokenBuild": "Add a state Recover whose capability has operation restore_validated; route "
                             "TargetedCheck -error-> Recover and, if the state exists, RegressionCheck -error-> Recover.",
}
SPEC_ON = True
# Follow-up (D23): the explicit RegressionAwareValidation request states the obligations that the v4 request left
# to the editor (every arm failed them): failure outcomes of the test tool, the retry fallback, the reserved
# validation budget.  Off by default, so earlier runs reproduce; recorded in design.json.
RAV_EXPLICIT = False
RAV_EXPLICIT_TEXT = ("The RegressionCheck capability reads the PassedTests memory store (effect "
                     "read_memory:PassedTests) and runs those tests. Also route RegressionCheck -timeout-> TargetedCheck and RegressionCheck -error-> TargetedCheck, "
                     "and route every further failure outcome the current test tool declares (for example "
                     "collection_error and infra_error of runner v2) from RegressionCheck to TargetedCheck; the retry "
                     "RegressionCheck -fail-> ReadContext has priority 1 and at most 3 visits, with a fallback "
                     "RegressionCheck -fail-> TargetedCheck at priority 0; set the visits of ApplyPatch and WritePatch "
                     "to 3; reserve 2 test runs for the validation phase.")

# v4 (D18): every arm gets a one-page reference of its own notation and a consistency sentence.
REF_ON = True
CONSISTENCY = ("Keep every earlier change working, and keep every part of the harness, old or new, consistent "
               "with the current environment.")
REFERENCE_DIR = REPO / "harnesses" / "reference" / "Example"


def _intent_text(iid: str, contract: str) -> str:
    c = CONTRACTS[contract]
    env = f"\nEnvironment now: {c.docs}" if c.docs else ""
    spec = f"\nInterface names to use: {SPEC[iid]}" if SPEC_ON and SPEC.get(iid) else ""
    if RAV_EXPLICIT and iid == "RegressionAwareValidation":
        spec += f"\n{RAV_EXPLICIT_TEXT}"
    cons = f"\n{CONSISTENCY}" if REF_ON else ""
    return f"Change request {iid}: {INTENTS[iid]['summary']}{spec}{env}{cons}"


def _order(seed: int, items: list) -> list:
    """Seed-dependent presentation order (v4) so that seeds differ beyond sampling noise."""
    items = list(items)
    if REF_ON:
        random.Random(1000 + seed).shuffle(items)
    return items


_REF_CACHE: dict[str, str] = {}


def reference(kind: str) -> str:
    """One-page notation reference: an example harness (neutral names, every construct) in the arm's notation.

    The example is compiled from harnesses/reference/Example, so it is valid by construction in every notation.
    """
    if not REF_ON:
        return ""
    if kind in _REF_CACHE:
        return _REF_CACHE[kind]
    m = load_dir(REFERENCE_DIR)
    if kind in ("dsl", "py"):
        art = HarnessArtifact.from_model(m, "1111" if kind == "dsl" else "0000")
        body = "\n\n".join(f"```\n# VIEW: {v}\n{art.files[v]}\n```" for v in VIEWS)
        txt = ("Language reference: an unrelated example harness that uses every construct of the notation "
               "(names are illustrative only):\n\n" + body)
    elif kind == "typed":
        lines = []
        for cn, cs in sorted(CLASSES.items()):
            at = ", ".join(f"{a}:{s.type}{'[]' if s.upper != 1 else ''}" for a, s in cs.attrs.items())
            rf = ", ".join(f"{r}->{s.target}{'[]' if s.upper != 1 else ''}{' (contains)' if s.containment else ''}"
                           for r, s in cs.refs.items())
            lines.append(f"- {cn}: attrs {{{at}}} refs {{{rf}}}")
        en = "\n".join(f"- {k}: {', '.join(map(str, v))}" for k, v in sorted(ENUMS.items()))
        ex = "\n".join(json.dumps(o) for o in _typed_example(m))
        objs = "\n".join(json.dumps(o.to_json(), separators=(",", ":")) for o in m.all())
        txt = ("Metamodel (class: attributes and references; [] = many; 'contains' = containment):\n" +
               "\n".join(lines) + "\n\nEnumerations:\n" + en +
               "\n\nOperations: create {id, cls, attrs, container, feature} (container = id of the owning object, "
               "feature = its containment reference); set {id, attr, value}; link / unlink {src, feature, tgt}; "
               "delete {id} (also deletes contained objects). Ids follow the pattern <Class>:<name>.\n"
               "An unrelated example model that uses every construct (names are illustrative only), one object per "
               "line:\n" + objs + "\n\nExample operations on that example model (one per line):\n" + ex)
    else:
        txt = ""
    _REF_CACHE[kind] = txt
    return txt


def _typed_example(m: HarnessModel) -> list[dict]:
    """Typed operations that add one state with a capability and two transitions to the example model."""
    lib = RuleLibrary(RULES_DIR)
    res = apply_steps(m, lib, [
        {"rule": "AddBuiltinCapability", "params": {"name": "Notify", "op": "notify", "effects": [],
                                                     "out_name": "sent", "out_type": "Verdict"}},
        {"rule": "AddState", "params": {"name": "Notify", "cap": "Notify"}},
        {"rule": "AddTransition", "params": {"src": "Notify", "event": "ok", "dst": "Abort"}},
        {"rule": "SetVisits", "params": {"state": "Store", "visits": 3}}])
    return graph_diff(m, res.model) if res.ok else []


def _text_prompt(art: HarnessArtifact, iid: str, contract: str, lang: str, feedback: list[str] | None,
                 seed: int = 0, ref: str = "") -> str:
    views = "\n\n".join(f"```\n# VIEW: {v}\n{art.files[v]}\n```" for v in _order(seed, VIEWS))
    refs = f"{ref}\n\n" if ref else ""
    fb = ("\n\nYour previous answer was rejected by the checker:\n- " + "\n- ".join(feedback[:12]) +
          "\nFix these problems.") if feedback else ""
    return (f"You maintain the configuration of a software agent's harness, written as {lang}, split into four views.\n"
            f"{refs}Current files:\n\n{views}\n\n{_intent_text(iid, contract)}{fb}\n\n"
            "Apply the change request completely and consistently, keeping everything else unchanged. "
            "Return every view you change as a complete file in a fenced block whose first line is `# VIEW: <name>` "
            "(exactly as above). Do not return unchanged views. No explanations.")


def _rules_prompt(art: HarnessArtifact, lib: RuleLibrary, iid: str, contract: str, feedback, seed: int = 0) -> str:
    cat = []
    for rid, r in sorted(lib.rules.items()):
        ps = ", ".join(f"{k}:{v.get('type')}" + (f"={v['default']}" if "default" in v else "") for k, v in r.params.items())
        cat.append(f"- {rid}({ps}): {r.motivation}")
    for cid, c in sorted(lib.composites.items()):
        ps = ", ".join(f"{k}={v.get('default')}" for k, v in (c.get("params") or {}).items())
        cat.append(f"- {cid}({ps}) [composite]: {c.get('motivation', '')}")
    cat = _order(seed, cat)
    views = "\n\n".join(f"```\n# VIEW: {v}\n{art.files[v]}\n```" for v in _order(seed, VIEWS))
    fb = ("\n\nYour previous plan was rejected:\n- " + "\n- ".join(feedback[:12]) + "\nFix these problems.") if feedback else ""
    return (f"You maintain a software agent's harness model. Current model (DSL views):\n\n{views}\n\n"
            f"Available transformation rules:\n" + "\n".join(cat) +
            f"\n\n{_intent_text(iid, contract)}{fb}\n\nReturn only a JSON list of rule applications in order, e.g. "
            '[{"rule": "SetVisits", "params": {"state": "WritePatch", "visits": 3}}]. No explanations.')


def _typed_prompt(model: HarnessModel, seed: int, iid: str, contract: str, feedback) -> str:
    objs = _order(seed, [json.dumps(o.to_json(), separators=(",", ":")) for o in model.all()])
    fb = ("\n\nYour previous operations were rejected:\n- " + "\n- ".join(feedback[:12]) + "\nFix these problems.") \
        if feedback else ""
    ref = reference("typed")
    return (f"You maintain a software agent's harness, stored as a typed object graph. Current objects (one per line):\n"
            + "\n".join(objs) + (f"\n\n{ref}" if ref else "") +
            f"\n\n{_intent_text(iid, contract)}{fb}\n\nReturn only a JSON list of typed operations in order, e.g. "
            '[{"op": "set", "id": "State:WritePatch", "attr": "maxVisits", "value": 3}]. No explanations.')


def _parse_ops(text: str) -> list[dict]:
    m = re.search(r"\[.*\]", text, re.S)
    if not m:
        raise ValueError("no JSON list in answer")
    ops = json.loads(m.group(0))
    if not isinstance(ops, list) or not all(isinstance(o, dict) for o in ops):
        raise ValueError("operations are not a list of objects")
    return ops


_BLOCK = re.compile(r"```[^\n]*\n(.*?)```", re.S)
_VIEWLINE = re.compile(r"^\s*#?\s*VIEW:\s*(Behaviour|Information|Capability|Operations)\s*$", re.M)


# D19: also accept unfenced answers made of `# VIEW: <name>` sections (format leniency, identical for all text arms).
LENIENT_VIEWS = True


def _parse_views(text: str) -> dict[str, str]:
    """Fenced blocks labelled by a `# VIEW: <name>` line inside the block or just before it.

    With LENIENT_VIEWS, an answer without any labelled fenced block is split at its `# VIEW:` lines instead.
    """
    out = _parse_fenced_views(text)
    if out or not LENIENT_VIEWS:
        return out
    heads = list(_VIEWLINE.finditer(text))
    for i, h in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        body = re.sub(r"^\s*```[^\n]*$", "", text[h.end():end], flags=re.M).strip()
        if body:
            out[h.group(1)] = body + "\n"
    return out


def _parse_fenced_views(text: str) -> dict[str, str]:
    out, prev_end = {}, 0
    for mb in _BLOCK.finditer(text):
        body = mb.group(1)
        inside = _VIEWLINE.search(body.split("\n", 1)[0] if body else "")
        before = list(_VIEWLINE.finditer(text[prev_end:mb.start()]))
        view = inside.group(1) if inside else (before[-1].group(1) if before else None)
        prev_end = mb.end()
        if view is None:
            continue
        body = _VIEWLINE.sub("", body, count=1) if inside else body
        out[view] = body.strip() + "\n"
    return out


def _parse_plan(text: str):
    m = re.search(r"\[.*\]", text, re.S)
    if not m:
        raise ValueError("no JSON list in answer")
    plan = json.loads(m.group(0))
    if not isinstance(plan, list):
        raise ValueError("plan is not a list")
    return [{"rule": s["rule"], "params": s.get("params", {})} for s in plan]


class Editor:
    def __init__(self, provider, lib: RuleLibrary, seed: int, max_tokens: int = 6000, temperature: float = 0.0):
        self.p, self.lib, self.seed, self.max_tokens, self.temperature = provider, lib, seed, max_tokens, temperature
        self.calls, self.tokens = 0, 0

    def ask(self, prompt: str, k: int) -> str:
        c = self.p.complete([{"role": "user", "content": prompt}], seed=self.seed * 100 + k, temperature=self.temperature,
                            max_tokens=self.max_tokens)
        self.calls += 1
        self.tokens += (c.input_tokens or 0) + (c.output_tokens or 0)
        return c.text or ""


def check(arm: str, art: HarnessArtifact | None, model: HarnessModel | None, contract: str) -> list[str]:
    """The arm's own acceptance checker; returns error messages (empty = accept)."""
    if art is None or model is None:
        return ["candidate could not be built"]
    if arm == "PY":
        return art.conventional_check()
    if arm == "DSL-U":
        return art.dsl_check()
    rep = Verifier(CONTRACTS[contract]).verify(model)
    return [f"{d.check}: {d.message}" for d in rep.errors()] + \
           ([f"{r.check}: UNKNOWN ({r.reason})" for r in rep.results if r.verdict == "UNKNOWN"])


def realise(arm: str, ed: Editor, cur: HarnessArtifact, iid: str, contract: str, step: int, repairs: int = 2):
    """Returns (artifact or None, model or None, attempts log)."""
    log, fb = [], None
    base_errs = None
    mask = "0000" if arm == "PY" else "1111"
    for k in range(repairs + 1):
        art = model = None
        err: list[str] = []
        try:
            if arm == "TYPED":
                txt = ed.ask(_typed_prompt(cur.build(), ed.seed, iid, contract, fb), step * 10 + k)
                model = apply_typed_ops(cur.build(), _parse_ops(txt))
                art = HarnessArtifact.from_model(model, mask, cur.version + 1)
                try:
                    model = art.build()  # round trip: the deployed artefact is what counts
                except Exception as e:  # report the offending stored line, not only a parser position
                    mline = re.search(r"\[(\w+):(\d+)\]", str(e))
                    line = art.files[mline.group(1)].split("\n")[int(mline.group(2)) - 1] if mline else ""
                    raise ValueError(f"an attribute value cannot be stored (invalid value or identifier): "
                                     f"{line.strip()[:200]}") from None
            elif arm == "RULES":
                txt = ed.ask(_rules_prompt(cur, ed.lib, iid, contract, fb, ed.seed), step * 10 + k)
                plan = _parse_plan(txt)
                res = apply_steps(cur.build(), ed.lib, plan)
                if not res.ok:
                    err = [f"rule application failed: {res.error}"]
                else:
                    model = res.model
                    art = HarnessArtifact.from_model(model, mask, cur.version + 1)
            else:
                lang = "Python literal modules" if arm == "PY" else "a textual domain-specific language"
                txt = ed.ask(_text_prompt(cur, iid, contract, lang, fb, ed.seed, reference("py" if arm == "PY" else "dsl")),
                             step * 10 + k)
                changed = _parse_views(txt)
                if not changed:
                    err = ["no view returned in the required fenced format"]
                else:
                    art = HarnessArtifact(mask, {**cur.files, **changed}, cur.version + 1)
                    pre = art.conventional_check() if arm == "PY" else art.dsl_check()
                    if pre:
                        err = pre
                    else:
                        model = art.build()
        except Exception as e:
            err = [f"{type(e).__name__}: {str(e)[:300]}"]
        if not err:
            # delta acceptance (all arms): reject only diagnostics the edit introduces; violations that the
            # incumbent already has (for example after an environment shift) do not block an unrelated edit
            base = set(check(arm, cur, cur.build(), contract)) if base_errs is None else base_errs
            base_errs = base
            err = [e for e in check(arm, art, model, contract) if e not in base]
        log.append({"attempt": k, "errors": err[:12]})
        if not err:
            return art, model, log
        fb = err
    return None, None, log


def reconcile(m: HarnessModel, lib: RuleLibrary) -> HarnessModel:
    """Oracle follow-up: align components added by earlier or later intents with the environment.

    The composites are written for chain A; in other orders a component may be added after a shift
    (a v1 memory store after the schema migration, a RegressionCheck after the v2 tool, a RegressionCheck
    after Recover exists).  Each fix is a library rule; inapplicable ones are skipped.  No-op on chain A.
    """
    fix = []
    sc = m.by_name("ReportSchema", "Report")
    if sc and sc.attrs.get("version") == 2:
        fix += [("MigrateMemorySchema", {"store": ms.attrs["name"], "version": 2})
                for ms in m.all("MemoryStore") if ms.attrs.get("schemaVersion") != 2]
    t = m.by_name("Tool", "TestRunner")
    if t and t.attrs.get("version") == 2:
        fix += [("AddTimeoutOutcome", {"state": "RegressionCheck", "event": e, "dst": "TargetedCheck"})
                for e in ("collection_error", "infra_error")]
    fix.append(("ReplaceEdge", {"src": "RegressionCheck", "event": "error", "old": "TargetedCheck", "new": "Recover"}))
    for rid, p in fix:
        try:
            m, _ = apply_rule(m, lib.get(rid), p)
        except RuleError as e:
            if e.kind not in ("no_match", "nac"):
                raise
    return m


def oracle_chain(chain, lib: RuleLibrary | None = None) -> list[HarnessModel]:
    lib = lib or RuleLibrary(RULES_DIR)
    out = [load_dir(REPO / "harnesses" / "programmer" / "H0")]
    for iid, _ in chain:
        res = apply_composite(out[-1], lib, iid, {})
        if not res.ok:
            raise RuntimeError(f"oracle composite {iid} failed: {res.error}")
        out.append(reconcile(res.model, lib))
    return out


def run_seqedit(out: Path, provider, seeds=(0, 1), arms=ARMS, temperature: float = 0.0, chains=("A",),
                editor: str = "") -> dict:
    lib = RuleLibrary(RULES_DIR)
    h0 = load_dir(REPO / "harnesses" / "programmer" / "H0")
    rows = []
    out.mkdir(parents=True, exist_ok=True)
    (out / "design.json").write_text(json.dumps({"chains": {c: CHAINS[c] for c in chains}, "arms": list(arms),
                                                 "seeds": list(seeds), "temperature": temperature, "editor": editor,
                                                 "ref_on": REF_ON, "spec_on": SPEC_ON,
                                                 "lenient_views": LENIENT_VIEWS, "rav_explicit": RAV_EXPLICIT}, indent=2))
    for chain_id in chains:
        chain = CHAINS[chain_id]
        oracle = oracle_chain(chain, lib)
        for seed in seeds:
            for arm in arms:
                mask = "0000" if arm == "PY" else "1111"
                cur = HarnessArtifact.from_model(h0, mask)
                cur_model = h0
                ed = Editor(provider, lib, seed, temperature=temperature)
                for i, (iid, con) in enumerate(chain):
                    t0 = time.perf_counter()
                    c0, tk0 = ed.calls, ed.tokens
                    art, model, log = realise(arm, ed, cur, iid, con, i)
                    deployed = art is not None
                    if deployed:
                        cur, cur_model = art, model
                    w = witness(cur_model, i, chain)
                    rep = Verifier(CONTRACTS[con]).verify(cur_model)
                    dist = len(graph_diff(oracle[i + 1], cur_model))
                    row = {"chain": chain_id, "editor": editor, "seed": seed, "arm": arm, "step": i + 1, "intent": iid, "contract": con,
                           "deployed": deployed, "attempts": len(log), "repaired": deployed and len(log) > 1,
                           "intent_ok": all_true({iid: w[iid]}), "chain_ok": all_true(w),
                           "witness": w, "latent_fault": rep.verdict != "PASS" and deployed,
                           "harness_valid": rep.verdict == "PASS",
                           "verifier_errors": [f"{d.check}: {d.message}" for d in rep.errors()][:6],
                           "distance_to_oracle": dist, "calls": ed.calls - c0, "tokens": ed.tokens - tk0,
                           "seconds": round(time.perf_counter() - t0, 1), "log": log}
                    rows.append(row)
                    with open(out / "rows.jsonl", "a") as f:
                        f.write(json.dumps(row) + "\n")
                    print(json.dumps({k: row[k] for k in ("chain", "seed", "arm", "step", "intent", "deployed", "attempts",
                                                          "intent_ok", "chain_ok", "harness_valid", "distance_to_oracle",
                                                          "seconds")}), flush=True)
                cur.write(out / "final" / (f"{arm}_s{seed}" if chain_id == "A" else f"{chain_id}_{arm}_s{seed}"))
    summary = summarize(rows)
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    return {"summary": summary}


def summarize(rows: list[dict]) -> dict:
    out = {}
    for arm in sorted({r["arm"] for r in rows}):
        rs = [r for r in rows if r["arm"] == arm]
        n = len(rs)
        final = [r for r in rs if r["step"] == len(CHAIN)]  # every chain has len(CHAIN) steps
        out[arm] = {"steps": n, "deployed": sum(r["deployed"] for r in rs),
                    "intent_ok": sum(r["intent_ok"] for r in rs),
                    "deployed_but_intent_wrong": sum(r["deployed"] and not r["intent_ok"] for r in rs),
                    "latent_faults_deployed": sum(r["latent_fault"] for r in rs),
                    "harness_valid_steps": sum(r["harness_valid"] for r in rs),
                    "chain_ok_steps": sum(r["chain_ok"] for r in rs),
                    "final_chain_ok": sum(r["chain_ok"] for r in final), "trajectories": len(final),
                    "mean_final_distance": (sum(r["distance_to_oracle"] for r in final) / len(final)) if final else None,
                    "calls": sum(r["calls"] for r in rs), "tokens": sum(r["tokens"] for r in rs),
                    "longest_correct_prefix": [_prefix(rows, arm, s, c) for c in sorted({r.get("chain", "A") for r in rs})
                                               for s in sorted({r["seed"] for r in rs})]}
    return out


def _prefix(rows, arm, seed, chain="A"):
    k = 0
    for r in sorted((r for r in rows if r["arm"] == arm and r["seed"] == seed and r.get("chain", "A") == chain),
                    key=lambda r: r["step"]):
        if not r["chain_ok"]:
            break
        k += 1
    return k


def oracle_final(mask: str = "1111", chain_id: str = "A") -> HarnessArtifact:
    """Final harness of the oracle chain (all intents applied by the rule engine, then reconciled)."""
    return HarnessArtifact.from_model(oracle_chain(CHAINS[chain_id])[-1], mask)
