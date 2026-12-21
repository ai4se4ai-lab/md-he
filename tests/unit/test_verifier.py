import pytest

from mdahe.metamodel.model import Obj
from mdahe.runtime.contracts import REPORT_V1, HostPolicy
from mdahe.verify import checks as C
from mdahe.verify.verifier import Verifier


def errs(m, env=REPORT_V1):
    rep = Verifier(env).verify(m)
    return rep, " | ".join(d.message for d in rep.errors())


def test_deadlock_witness_replayable(chain):
    h2 = chain[2]
    h2.delete("Transition:RegressionCheck.fail.TargetedCheck")
    rep, msg = errs(h2)
    assert "deadlock" in msg
    w = next(r.witness for r in rep.results if r.witness)
    # replay the witness on the transition relation
    assert w[0]["state"] == "State:Intake" and w[-1]["result"] == "deadlock"
    for a, b in zip(w, w[1:-1]):
        assert any(t.ref1("source") == a["state"] and t.ref1("target") == b["state"] and t.attrs["event"] == b["via"]
                   for t in h2.all("Transition"))


def test_gate_bypass_detected(chain):
    h2 = chain[2]
    # route ApplyPatch.ok directly to TargetedCheck, bypassing RegressionCheck
    h2.add(Obj("Transition:ApplyPatch.ok.TargetedCheck", "Transition", {"event": "ok", "priority": 5},
               {"source": ["State:ApplyPatch"], "target": ["State:TargetedCheck"]}), "Workflow:Programmer", "transitions")
    _, msg = errs(h2)
    assert "gate bypass" in msg


def test_missing_input_detected(h0):
    h0["Port:WritePatch.in.snippets"].attrs["name"] = "analysis"
    _, msg = errs(h0)
    assert "not definitely available" in msg


def test_type_mismatch_detected(h0):
    h0["Port:ReadFiles.in.files"].attrs["type"] = "List<TestId>"
    _, msg = errs(h0)
    assert "not a subtype" in msg


def test_unhandled_failure_type(h0):
    h0["Tool:TestRunner"].attrs["failureTypes"].append("collection_error")
    _, msg = errs(h0)
    assert "unhandled" in msg


def test_budget_over_host(h0):
    h0["ResourceBudget:budget"].attrs["maxLLMCalls"] = 10_000
    _, msg = errs(h0)
    assert "host ceiling" in msg


def test_permission_expansion_and_protected_scope(h0):
    g = h0["Governance:governance"]
    g.attrs["permissions"].append("network")
    g.attrs["writeScope"] = ["**"]
    _, msg = errs(h0)
    assert "permission expansion" in msg and "protected path" in msg


def test_unbound_placeholder(h0):
    p = h0["PromptTemplate:PatchPrompt"]
    p.attrs["text"] += " {{nonexistent}}"
    _, msg = errs(h0)
    assert "unbound" in msg


def test_hidden_field_scope(h0):
    h0["ContextSource:PatchCtx.logs"].attrs["field"] = "hidden_tests"
    _, msg = errs(h0)
    assert "non-public" in msg


def test_state_bound_unknown():
    from mdahe.dsl.compiler import load_dir
    from mdahe.paths import REPO
    m = load_dir(REPO / "harnesses" / "programmer" / "H0")
    rep = Verifier(REPORT_V1, max_states=3).verify(m)
    mc = next(r for r in rep.results if r.check == "behaviour.model_check")
    assert mc.verdict == C.UNKNOWN and rep.verdict == C.UNKNOWN


def test_incremental_agrees_and_cache_invalidation(chain):
    v = Verifier(REPORT_V1)
    h0, h1, h2, _ = chain
    for m in (h0, h1, h2, h1):
        inc, full, agree = v.audit_incremental(m)
        assert agree
    assert v.stats["hits"] > 0
    # key changes with host policy and with relevant model parts
    spec = C.CHECK_BY_NAME["operations.budget"]
    k1 = v.key(spec, h0)
    h0["ResourceBudget:budget"].attrs["maxTestRuns"] = 2
    assert v.key(spec, h0) != k1
    assert Verifier(REPORT_V1, HostPolicy(max_test_runs=5)).key(spec, h0) != v.key(spec, h0)


def test_mask_restricts_checks(h0):
    rep = Verifier(REPORT_V1).verify(h0, "1000")
    names = {r.check for r in rep.results}
    assert "information.bindings" not in names and "behaviour.decisions" in names
