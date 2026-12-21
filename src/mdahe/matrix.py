"""Representation matrix: 16 BICO view masks and 1024 ten-bit component masks.

For every mask the matrix records
  * representation parity: each harness of the running-example chain rebuilds
    to the identical model from its mixed (DSL / conventional) artefact;
  * mandatory-check applicability: a check is applicable only when every view
    (4-bit) or every class dimension (10-bit) it reads is modelled;
  * fault detection: which seeded faults are detected before any model call.

The 10-bit matrix is a structural smoke: no LLM call, no benchmark task.
Seeded faults are synthetic mutations of the running example, not observations.
"""
from __future__ import annotations

import copy
import time
from typing import Callable

from .dsl.compiler import load_dir
from .harness import HarnessArtifact
from .metamodel.model import HarnessModel, Obj
from .metamodel.spec import CLASSES, DIMENSIONS_10, mask10_dims
from .paths import REPO, RULES_DIR
from .rewrite.engine import RuleLibrary, apply_composite
from .runtime.contracts import CONTRACTS, REPORT_V1, HostPolicy
from .verify import checks as C
from .verify.verifier import Verifier


def chain() -> dict[str, HarnessModel]:
    lib = RuleLibrary(RULES_DIR)
    h0 = load_dir(REPO / "harnesses" / "programmer" / "H0")
    h1 = apply_composite(h0, lib, "RegressionEvidence", {}).model
    h2 = apply_composite(h1, lib, "RegressionAwareValidation", {}).model
    h3 = apply_composite(h2, lib, "ReportSchemaMigration", {}).model
    h4 = apply_composite(h3, lib, "ReplaceObsoleteTestTool", {}).model
    hp = apply_composite(h0, lib, "PatchApplyRecovery", {}).model
    return {"H0": h0, "H1": h1, "H2": h2, "H3": h3, "H4": h4, "H0+PAR": hp}


CONTRACT_OF = {"H0": "S0", "H1": "S0", "H2": "S0", "H3": "S1", "H4": "S5", "H0+PAR": "S0"}


def _m(f: Callable[[HarnessModel], None]):
    def g(m):
        m = copy.deepcopy(m)
        f(m)
        return m
    return g


def _bypass(m):
    m.add(Obj("Transition:ApplyPatch.ok.TargetedCheck", "Transition", {"event": "ok", "priority": 5},
              {"source": ["State:ApplyPatch"], "target": ["State:TargetedCheck"]}), "Workflow:Programmer", "transitions")


# fault id -> (base harness, contract, mutation, expected detecting check)
FAULTS = {
    "F01_deadlock": ("H2", "S0", _m(lambda m: m.delete("Transition:RegressionCheck.fail.TargetedCheck")), "behaviour.model_check"),
    "F02_gate_bypass": ("H2", "S0", _m(_bypass), "behaviour.model_check"),
    "F03_missing_input": ("H0", "S0", _m(lambda m: m["Port:WritePatch.in.snippets"].attrs.__setitem__("name", "analysis")),
                          "dataflow.definite_availability"),
    "F04_type_mismatch": ("H0", "S0", _m(lambda m: m["Port:ReadFiles.in.files"].attrs.__setitem__("type", "List<TestId>")),
                          "types"),
    "F05_unhandled_failure": ("H0", "S0", _m(lambda m: m["Tool:TestRunner"].attrs["failureTypes"].append("collection_error")),
                              "behaviour.event_coverage"),
    "F06_budget_over_host": ("H0", "S0", _m(lambda m: m["ResourceBudget:budget"].attrs.__setitem__("maxLLMCalls", 10_000)),
                             "operations.budget"),
    "F07_permission_expansion": ("H0", "S0", _m(lambda m: m["Governance:governance"].attrs["permissions"].append("network")),
                                 "operations.governance"),
    "F08_unbound_placeholder": ("H0", "S0", _m(lambda m: m["PromptTemplate:PatchPrompt"].attrs.__setitem__(
        "text", m["PromptTemplate:PatchPrompt"].attrs["text"] + " {{nonexistent}}")), "types"),
    "F09_hidden_field": ("H0", "S0", _m(lambda m: m["ContextSource:PatchCtx.logs"].attrs.__setitem__("field", "hidden_tests")),
                         "information.bindings"),
    "F10_stale_report_field": ("H2", "S1", _m(lambda m: None), "information.bindings"),
    "F11_obsolete_adapter": ("H3", "S5", _m(lambda m: None), "capability.tools"),
}


def _detected_by(m: HarnessModel, contract: str) -> dict[str, str]:
    v = Verifier(CONTRACTS[contract])
    rep = v.verify(m, "1111")
    return {r.check: r.verdict for r in rep.results}


def verify_views() -> dict:
    t0 = time.perf_counter()
    models = chain()
    rows, failed = [], 0
    fault_full = {fid: _detected_by(mut(models[base]), con) for fid, (base, con, mut, _) in FAULTS.items()}
    for i in range(16):
        mask = format(i, "04b")
        row = {"mask": mask, "parity": {}, "verdicts": {}, "detected": {}, "applicable": []}
        row["applicable"] = [s.name for s in C.CHECKS if C.applicable(s, mask)]
        for name, m in models.items():
            art = HarnessArtifact.from_model(m, mask)
            rebuilt = art.build()
            ok = rebuilt.digest() == m.digest()
            row["parity"][name] = ok
            failed += 0 if ok else 1
            rep = Verifier(CONTRACTS[CONTRACT_OF[name]]).verify(rebuilt, mask)
            row["verdicts"][name] = rep.verdict
            failed += 0 if rep.verdict == "PASS" else 1
        for fid in FAULTS:
            row["detected"][fid] = any(fault_full[fid].get(c) == C.FAIL for c in row["applicable"])
        row["faults_detected"] = sum(row["detected"].values())
        rows.append(row)
    return {"rows": rows, "faults": {k: {"base": b, "contract": c, "expected_check": e} for k, (b, c, _, e) in FAULTS.items()},
            "fault_failing_checks": {k: sorted(c for c, v in d.items() if v == C.FAIL) for k, d in fault_full.items()},
            "summary": {"masks": 16, "models": len(models), "failed": failed,
                        "faults": len(FAULTS),
                        "detected_by_mask": {r["mask"]: r["faults_detected"] for r in rows},
                        "seconds": round(time.perf_counter() - t0, 3)}}


def applicable10(spec: C.CheckSpec, mask10: str) -> bool:
    dims = mask10_dims(mask10)
    return all(CLASSES[c].dimension in dims for c in spec.reads if CLASSES[c].dimension)


def verify_components(limit: int | None = None) -> dict:
    t0 = time.perf_counter()
    models = chain()
    fault_full = {fid: _detected_by(mut(models[base]), con) for fid, (base, con, mut, _) in FAULTS.items()}
    base_full = {n: _detected_by(m, CONTRACT_OF[n]) for n, m in models.items()}
    rows, failed = [], 0
    n = 1024 if limit is None else min(limit, 1024)
    for i in range(n):
        mask10 = format(i, "010b")
        app = [s.name for s in C.CHECKS if applicable10(s, mask10)]
        # an applicable check must pass on every valid chain model
        bad = [(nm, c) for nm, d in base_full.items() for c in app if d.get(c) == C.FAIL]
        failed += len(bad)
        det = {fid: any(fault_full[fid].get(c) == C.FAIL for c in app) for fid in FAULTS}
        rows.append({"mask10": mask10, "modelled": sorted(mask10_dims(mask10), key=DIMENSIONS_10.index),
                     "applicable": app, "detected": det, "faults_detected": sum(det.values()), "false_alarms": bad})
    # marginal value of modelling each dimension: mean detections with vs without it
    marg = {}
    for k, d in enumerate(DIMENSIONS_10):
        on = [r["faults_detected"] for r in rows if r["mask10"][k] == "1"]
        off = [r["faults_detected"] for r in rows if r["mask10"][k] == "0"]
        marg[d] = round((sum(on) / len(on) if on else 0) - (sum(off) / len(off) if off else 0), 4)
    return {"rows": rows, "fault_failing_checks": {k: sorted(c for c, v in d.items() if v == C.FAIL) for k, d in fault_full.items()},
            "summary": {"masks": n, "failed": failed, "faults": len(FAULTS),
                        "masks_detecting_all": sum(1 for r in rows if r["faults_detected"] == len(FAULTS)),
                        "masks_detecting_none": sum(1 for r in rows if r["faults_detected"] == 0),
                        "marginal_detection_by_dimension": marg,
                        "applicable_checks_all_ones": len(rows[-1]["applicable"]) if n == 1024 else None,
                        "seconds": round(time.perf_counter() - t0, 3)}}
