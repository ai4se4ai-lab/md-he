"""S7 analysis: latest run wins per episode, migration counts and paired EvoScore."""
import json

from mdahe.analysis import s7_report as R


def _ep(run, task, arm, seed, evo, versions=(), stale=0, seq=(5,) * 12):
    d = run / "S7" / task / f"{arm}_s{seed}"
    d.mkdir(parents=True)
    (d / "summary.json").write_text(json.dumps({
        "task": task, "arm": arm, "seed": seed, "init_pass": 5, "sequence": list(seq), "stale_reads": stale,
        "metrics": {R.EVO: evo}, "versions": [{"version": 0}] + [{"intent": i} for i in versions]}))


def test_latest_run_wins_and_pairs(tmp_path):
    old, new = tmp_path / "sequence_a", tmp_path / "sequence_b"
    (old).mkdir(); (new).mkdir()
    (old / "manifest_20261221T100000.json").write_text("{}")
    (new / "manifest_20261222T100000.json").write_text("{}")
    _ep(old, "t", "1111", 0, -1.0)
    _ep(new, "t", "1111", 0, 0.5, versions=("ReportSchemaMigration", "ReplaceObsoleteTestTool"))
    _ep(new, "t", "0000", 0, 0.25, stale=16, seq=(5,) * 4 + (0,) * 8)
    eps = R.load([new, old])
    assert len(eps) == 2
    st = R.arm_stats(eps)
    assert st["1111"]["both_migrations"] == 1 and st["0000"]["collapsed_after_shift"] == 1
    p = R.paired(eps, "1111", "0000", B=200)
    assert p["pairs"] == 1 and p["mean_diff"] == 0.25 and p["wins"] == 1
