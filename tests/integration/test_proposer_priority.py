"""D21: contract-driven migrations take the primary slot ahead of RollbackOnBrokenBuild."""
from mdahe.dsl.compiler import load_dir
from mdahe.evolution.proposer import RuleBasedProposer
from mdahe.paths import REPO


def _ev(**kw):
    ev = {"contract_changed": False, "contract_docs": "", "incompatible_writes": 0, "stale_reads": 0,
          "adapter_unavailable": 0, "regressions": 0, "broken_builds": 0, "applied_but_failing": 0,
          "localize_starved": 0, "patch_code_displaced": 0, "apply_failures": 0, "exhausted": 0,
          "displaced": 0, "invalid_outputs": 0}
    ev.update(kw)
    return ev


def test_migration_precedes_rollback():
    m = load_dir(REPO / "harnesses" / "programmer" / "H0")
    p = RuleBasedProposer()
    ev = _ev(contract_changed=True, contract_docs="Report v2: failures are nested.", broken_builds=2, stale_reads=4)
    assert p.propose(ev, m, 2, boundary=6)[0]["id"] == "ReportSchemaMigration"
    ev = _ev(contract_changed=True, contract_docs="Diagnostic test runner v2 replaces v1.", broken_builds=2)
    assert p.propose(ev, m, 2, boundary=8)[0]["id"] == "ReplaceObsoleteTestTool"


def test_rollback_still_first_without_migration():
    m = load_dir(REPO / "harnesses" / "programmer" / "H0")
    assert RuleBasedProposer().propose(_ev(broken_builds=2), m, 2, boundary=2)[0]["id"] == "RollbackOnBrokenBuild"
