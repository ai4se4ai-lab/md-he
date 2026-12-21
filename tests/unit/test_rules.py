import pytest

from mdahe.metamodel.model import conformance
from mdahe.rewrite.engine import RuleError, apply_composite, apply_rule, apply_steps
from mdahe.verify.verifier import Verifier

# one representative application per primitive rule (from H2/H3 context where needed)
CASES = {
    "InsertState": ({"name": "Lint", "cap": "RunTargeted", "src": "ApplyPatch", "event": "ok", "dst": "TargetedCheck"}, 0),
    "AddState": ({"name": "Aux", "cap": "ReadInputs"}, 0),
    "ReplaceEdge": ({"src": "TargetedCheck", "event": "fail", "old": "Submit", "new": "Failed"}, 0),
    "AddTransition": ({"src": "ReadContext", "event": "timeout", "dst": "Failed"}, 0),
    "AddBoundedRetry": ({"src": "TargetedCheck", "event": "fail", "dst": "WritePatch", "visits": 2}, 0),
    "SetVisits": ({"state": "WritePatch", "visits": 4}, 0),
    "IntroducePlanReview": ({"state": "WritePatch", "old": "Direct"}, 0),
    "ChangeCandidateSelection": ({"strategy": "Direct", "candidates": 3}, 0),
    "BindRequiredEvidence": ({"prompt": "LocalizePrompt", "var": "lost", "type": "List<TestId>", "ctx": "PatchCtx",
                              "src": "lost", "required": False}, 1),
    "ChangeOutputSchema": ({"prompt": "PatchPrompt", "schema": "EditJSON", "version": 2}, 0),
    "AddSource": ({"ctx": "LocalizeCtx", "name": "lost", "store": "PassedTests", "field": "newly_lost"}, 1),
    "AddReportSource": ({"ctx": "PatchCtx", "name": "msgs2", "schema": "Report", "field": "messages"}, 0),
    "AddToolOutputSource": ({"ctx": "PatchCtx", "name": "files2", "field": "file_list", "priority": 1}, 0),
    "AddOutputPort": ({"cap": "ApplyPatch", "name": "apply_feedback", "type": "Text"}, 0),
    "SetTokenLimit": ({"ctx": "PatchCtx", "tokens": 4000}, 0),
    "ChangeRanking": ({"ctx": "PatchCtx", "ranking": "newly_lost_first"}, 0),
    "SetSourcePriority": ({"ctx": "PatchCtx", "src": "logs", "priority": -1}, 0),
    "ReserveContext": ({"ctx": "PatchCtx", "tokens": 300}, 0),
    "RebindSourceField": ({"ctx": "PatchCtx", "src": "logs", "field": "failed_tests"}, 0),
    "RenameSchemaField": ({"schema": "Report", "old": "messages", "new": "log", "path": "log", "type": "Text",
                           "version": 1}, 0),
    "IntroduceFailureStore": ({"name": "Fails", "key": "test_id", "schema": "Report"}, 0),
    "ChangeRetention": ({"store": "PassedTests", "retention": 50}, 1),
    "MigrateScope": ({"store": "PassedTests", "scope": "epoch"}, 1),
    "MigrateMemorySchema": ({"store": "PassedTests", "version": 2}, 1),
    "AddCapability": ({"name": "Lint", "op": "run_targeted", "tool": "TestRunner", "effects": ["exec_tests"],
                       "in_name": "report", "in_type": "Report", "out_name": "lint", "out_type": "TestReport"}, 0),
    "AddBuiltinCapability": ({"name": "Restore", "op": "restore_validated", "effects": ["restore_repo"],
                              "out_name": "restored", "out_type": "Verdict"}, 0),
    "RebindCapability": ({"cap": "ReadFiles", "old": "RepoReader", "new": "RepoReader"}, None),
    "ReplaceAdapter": ({"tool": "TestRunner", "adapter": "pytest_json_v2", "protocol": "pytest-json", "version": 2,
                        "failures": ["timeout", "error", "collection_error", "infra_error"]}, 0),
    "AddTimeoutOutcome": ({"state": "TargetedCheck", "event": "collection_error", "dst": "Submit"}, 0),
    "ReallocateBudget": ({"from_phase": "analysis", "from_llm": 1, "to_phase": "repair", "to_llm": 5}, 0),
    "ReserveValidationCost": ({"tests": 1}, 0),
    "SetExhaustionTarget": ({"old": "Failed", "new": "Submit"}, 0),
    "RequireValidation": ({"name": "G", "guard": "Submit", "via": "TargetedCheck"}, 0),
    "RestrictWriteScope": ({"pattern": "docs/**"}, 0),
}


@pytest.mark.parametrize("rid", sorted(CASES))
def test_primitive_preserves_typing(rid, chain, lib):
    params, base = CASES[rid]
    if base is None:
        with pytest.raises(RuleError):   # injective match: old and new tool cannot coincide
            apply_rule(chain[0], lib.get(rid), params)
        return
    g = chain[base]
    h, app = apply_rule(g, lib.get(rid), params)
    assert conformance(h) == [], (rid, conformance(h)[:3])
    assert app.parent_digest == g.digest() and app.result_digest == h.digest()
    assert g.canonical() != h.canonical()


def test_all_primitives_have_cases(lib):
    missing = set(lib.rules) - set(CASES) - {"SplitDecision", "AddUnknownOutcome"}
    assert not missing


def test_nac_blocks_duplicate_state(h0, lib):
    with pytest.raises(RuleError) as e:
        apply_rule(h0, lib.get("AddState"), {"name": "Localize", "cap": "ReadInputs"})
    assert e.value.kind == "nac"


def test_no_match(h0, lib):
    with pytest.raises(RuleError) as e:
        apply_rule(h0, lib.get("SetVisits"), {"state": "Nope", "visits": 2})
    assert e.value.kind == "no_match"


def test_insert_state_trace(h0, lib):
    h, app = apply_rule(h0, lib.get("InsertState"), {"name": "Lint", "cap": "RunTargeted", "src": "ApplyPatch",
                                                     "event": "ok", "dst": "TargetedCheck"})
    assert "Transition:ApplyPatch.ok.TargetedCheck" in app.deleted
    assert set(app.created) == {"State:Lint", "Transition:ApplyPatch.ok.Lint", "Transition:Lint.ok.TargetedCheck"}


def test_composite_is_transactional(h0, lib):
    # RegressionAwareValidation needs the PassedTests store (absent in H0) only via effects;
    # force a failing step by applying ReportSchemaMigration twice
    h3 = apply_composite(apply_composite(h0, lib, "RegressionEvidence", {}).model, lib, "ReportSchemaMigration", {}).model
    res = apply_composite(h3, lib, "ReportSchemaMigration", {})
    assert not res.ok and res.model.canonical() == h3.canonical()


def test_order_sensitivity(h0, lib):
    """AddSource needs the store created by IntroduceFailureStore: order matters (a conflict pair)."""
    steps_ok = [{"rule": "IntroduceFailureStore", "params": {"name": "S", "key": "k", "schema": "Report"}},
                {"rule": "AddSource", "params": {"ctx": "PatchCtx", "name": "s", "store": "S", "field": "ids"}}]
    assert apply_steps(h0, lib, steps_ok).ok
    assert not apply_steps(h0, lib, list(reversed(steps_ok))).ok


def test_running_example_versions_verify(chain):
    from mdahe.runtime.contracts import REPORT_V1, REPORT_V2
    h0, h1, h2, h3 = chain
    for m in (h0, h1, h2):
        assert Verifier(REPORT_V1).verify(m).ok
    assert not Verifier(REPORT_V2).verify(h2).ok      # stale binding detected under report v2
    assert Verifier(REPORT_V2).verify(h3).ok
