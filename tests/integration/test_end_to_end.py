import json
import sys

import pytest

from mdahe.dsl.compiler import load_dir
from mdahe.evolution.controller import Schedule, Trajectory, arm_from_id
from mdahe.evolution.episode import FixtureEpisode
from mdahe.evolution.proposer import RuleBasedProposer
from mdahe.fixtures.scripted import ScriptedFixtureProvider
from mdahe.harness import HarnessArtifact
from mdahe.matrix import verify_components, verify_views
from mdahe.paths import FIXTURES_DIR, REPO


def _traj(tmp_path, arm, name="t"):
    h0 = HarnessArtifact.from_model(load_dir(REPO / "harnesses" / "programmer" / "H0"), "1111")
    env = FixtureEpisode(FIXTURES_DIR / "regression_memory", sys.executable)
    return Trajectory(env, arm_from_id(arm), h0, ScriptedFixtureProvider(), RuleBasedProposer(), Schedule(),
                      tmp_path / name)


def test_matrix_views_parity_and_detection():
    r = verify_views()
    assert r["summary"]["failed"] == 0
    d = r["summary"]["detected_by_mask"]
    assert d["1111"] == r["summary"]["faults"] and d["0000"] == 0
    for k, fault in r["faults"].items():
        assert fault["expected_check"] in r["fault_failing_checks"][k], k


def test_matrix_components_structural():
    r = verify_components()
    assert r["summary"]["masks"] == 1024 and r["summary"]["failed"] == 0


@pytest.mark.slow
def test_deterministic_replay_identical(tmp_path):
    a = _traj(tmp_path, "NOEVO", "a").run()
    b = _traj(tmp_path, "NOEVO", "b").run()
    assert a["sequence"] == b["sequence"] and a["per_test"] == b["per_test"]


@pytest.mark.slow
def test_evolution_records_and_rollback(tmp_path):
    t = _traj(tmp_path, "1111")
    s = t.run()
    assert len(s["versions"]) >= 2      # at least one accepted change
    # every version is archived and rebuilds to its recorded digest
    for v in s["versions"]:
        art = HarnessArtifact.read(tmp_path / "t" / "harness" / f"v{v['version']}")
        assert art.digest == v["digest"]
    from mdahe.records.events import validate_log
    assert validate_log(tmp_path / "t" / "events.jsonl") == []


def test_invalid_proposal_rejected_before_model_call(tmp_path):
    """A statically invalid candidate is rejected by the checker and never executed."""
    from mdahe.evolution.proposer import intent
    t = _traj(tmp_path, "1111")
    calls = {"n": 0}
    orig = t.provider.complete
    def counting(*a, **k):
        calls["n"] += 1
        return orig(*a, **k)
    t.provider.complete = counting
    t.env.reset(tmp_path / "w")
    art, info = t.realize(intent("RegressionEvidence"))
    m = art.build()
    m.delete("Transition:TargetedCheck.fail.Submit")       # leaves TargetedCheck.fail unhandled
    bad = HarnessArtifact.from_model(m, "1111", art.version, art.parent)
    ok, rep = t.check(bad, t.env.contract(1))
    assert not ok and calls["n"] == 0
    ok2, _ = t.check(art, t.env.contract(1))
    assert ok2 and calls["n"] == 0
