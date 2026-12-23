"""S7 staged-shift analysis on SWE-CI (proposer v2 runs).

Per arm: episodes, migration acceptance (both, one, none), stale reads, EvoScore, episodes whose pass count
collapsed to 0 after the first shift, and the final pass count relative to the initial one.  Paired
comparisons (same task and seed) of 1111 and TYPED against 0000 and NOEVO: EvoScore difference with an
exact sign count and a percentile bootstrap over pairs (B = 10,000).  Writes artifacts/analysis/s7_summary.*.

Usage: python -m mdahe.analysis.s7_report [run_dir ...]   (default: every sequence_* run except the v1 defect run)
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

V1_RUN = "sequence_qwen3-coder_30b_b17fd3ff"
ARMS = ["NOEVO", "FIXED", "0000", "TYPED", "1111"]
MIGRATIONS = {"ReportSchemaMigration", "ReplaceObsoleteTestTool"}
PAIRS = [("1111", "0000"), ("TYPED", "0000"), ("1111", "NOEVO"), ("FIXED", "1111")]
EVO = "EvoScore(γ=1)"


def load(runs: list[Path]) -> list[dict]:
    """Episode summaries; when the same (task, arm, seed) occurs in several runs, the latest run wins."""
    def started(d: Path) -> str:
        ms = sorted(d.glob("manifest_*.json"))
        return ms[0].stem.split("_", 1)[1] if ms else d.name
    eps = {}
    for run in sorted(runs, key=started):
        for f in sorted(run.glob("S7/*/*/summary.json")):
            s = json.loads(f.read_text())
            s["_run"] = run.name
            eps[(s["task"], s["arm"], s["seed"])] = s
    return list(eps.values())


def arm_stats(eps: list[dict]) -> dict:
    out = {}
    for a in ARMS:
        xs = [e for e in eps if e["arm"] == a]
        if not xs:
            continue
        acc = [{v.get("intent") for v in e["versions"][1:]} & MIGRATIONS for e in xs]
        out[a] = {"episodes": len(xs),
                  "both_migrations": sum(len(m) == 2 for m in acc),
                  "no_migration": sum(len(m) == 0 for m in acc),
                  "stale_free": sum(e["stale_reads"] == 0 for e in xs),
                  "mean_stale_reads": round(sum(e["stale_reads"] for e in xs) / len(xs), 2),
                  "mean_evoscore": round(sum(e["metrics"].get(EVO, 0) for e in xs) / len(xs), 4),
                  "collapsed_after_shift": sum(min(e["sequence"][4:]) == 0 < e["init_pass"] for e in xs),
                  "final_below_initial": sum(e["sequence"][-1] < e["init_pass"] for e in xs),
                  "final_above_initial": sum(e["sequence"][-1] > e["init_pass"] for e in xs)}
    return out


def paired(eps: list[dict], a: str, b: str, B: int = 10000, seed: int = 7) -> dict | None:
    idx = {(e["task"], e["seed"], e["arm"]): e for e in eps}
    keys = sorted({(t, s) for t, s, x in idx if x == a and (t, s, b) in idx})
    if not keys:
        return None
    d = [idx[(*k, a)]["metrics"].get(EVO, 0) - idx[(*k, b)]["metrics"].get(EVO, 0) for k in keys]
    rng = random.Random(seed)
    bs = sorted(sum(rng.choice(d) for _ in d) / len(d) for _ in range(B))
    return {"pairs": len(d), "mean_diff": round(sum(d) / len(d), 4),
            "ci95": [round(bs[int(0.025 * B)], 4), round(bs[int(0.975 * B) - 1], 4)],
            "wins": sum(x > 1e-9 for x in d), "losses": sum(x < -1e-9 for x in d),
            "ties": sum(abs(x) <= 1e-9 for x in d)}


def main(argv: list[str]) -> int:
    root = Path("artifacts/runs")
    runs = [Path(a) for a in argv] or [d for d in root.glob("sequence_*") if d.name != V1_RUN]
    eps = load(runs)
    res = {"runs": sorted({e["_run"] for e in eps}), "episodes": len(eps),
           "tasks": sorted({e["task"] for e in eps}), "arms": arm_stats(eps),
           "paired_evoscore": {f"{a}-{b}": paired(eps, a, b) for a, b in PAIRS}}
    out = Path("artifacts/analysis")
    (out / "s7_summary.json").write_text(json.dumps(res, indent=1))
    lines = [f"# S7 staged shifts on SWE-CI (proposer v2): {res['episodes']} episodes, {len(res['tasks'])} tasks", "",
             "| Arm | Episodes | Both migrations | No migration | Stale-free | Mean stale reads | Mean EvoScore | "
             "Collapsed to 0 after shift | Final < initial | Final > initial |", "|" + "---|" * 10]
    for a, s in res["arms"].items():
        lines.append(f"| {a} | {s['episodes']} | {s['both_migrations']} | {s['no_migration']} | {s['stale_free']} | "
                     f"{s['mean_stale_reads']} | {s['mean_evoscore']:+.4f} | {s['collapsed_after_shift']} | "
                     f"{s['final_below_initial']} | {s['final_above_initial']} |")
    lines += ["", "| Paired EvoScore | Pairs | Mean difference [95% CI] | Wins / losses / ties |", "|---|---|---|---|"]
    for k, p in res["paired_evoscore"].items():
        if p:
            lines.append(f"| {k} | {p['pairs']} | {p['mean_diff']:+.4f} [{p['ci95'][0]:+.4f}, {p['ci95'][1]:+.4f}] | "
                         f"{p['wins']} / {p['losses']} / {p['ties']} |")
    (out / "s7_summary.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
