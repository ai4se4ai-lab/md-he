"""D23 follow-ups: explicit RegressionAwareValidation request and the live-regression fixture probe."""
from mdahe.analysis.seqedit_fault_probe import probe_regression, regression_check_status
from mdahe.experiments import seqedit as S


def test_explicit_request_is_opt_in(monkeypatch):
    base = S._intent_text("RegressionAwareValidation", "S5")
    assert "timeout" not in base.split("Environment now")[0]
    monkeypatch.setattr(S, "RAV_EXPLICIT", True)
    txt = S._intent_text("RegressionAwareValidation", "S5")
    for must in ("read_memory:PassedTests", "-timeout-> TargetedCheck", "priority 0", "reserve 2 test runs"):
        assert must in txt
    assert S._intent_text("RegressionEvidence", "S0") == S._intent_text("RegressionEvidence", "S0")


def test_live_regression_probe_separates_live_from_absent():
    oracle = S.oracle_final()
    assert regression_check_status(oracle) == "live"
    r = probe_regression(oracle)
    assert r["crash"] is None and r["detected"] == r["epochs"] > 0
    h0 = S.oracle_chain(S.CHAINS["A"])[0]
    from mdahe.harness import HarnessArtifact
    art = HarnessArtifact.from_model(h0, "1111")
    assert regression_check_status(art) == "absent"
