"""SWE-CI pilot analysis (conditions S0 and S5).

Per condition and arm: episodes, EvoScore, collapses to zero passing tests, final pass count relative to the
initial one, accepted intents, static and empirical rejections, stale reads and token costs.  Paired
contrasts (same task and seed) with a percentile bootstrap over pairs and over tasks (B = 10,000), an
exact sign count, the S5 - S0 difference of each contrast, and the paired units needed to detect an EvoScore
margin with a two-sided paired z approximation (alpha 0.05, power 0.8).  Writes artifacts/analysis/pilot_summary.*.

Usage: python -m mdahe.analysis.pilot_report [run_dir]   (default: every pilot_* run)
"""
from __future__ import annotations

import json
import math
import random
import statistics
import sys
from collections import Counter
from pathlib import Path

ARMS = ["NOEVO", "FIXED", "0000", "TYPED", "1111", "1000", "0100", "0010", "0001", "FREE"]
PAIRS = [("FIXED", "NOEVO"), ("0000", "NOEVO"), ("1111", "NOEVO"), ("1111", "0000"), ("TYPED", "0000"),
         ("1000", "0000"), ("0100", "0000"), ("0010", "0000"), ("0001", "0000"), ("FREE", "0000"),
         ("FREE", "1111"), ("FIXED", "1111")]
SIZING = [("1111", "0000"), ("FIXED", "1111"), ("1111", "NOEVO"), ("FREE", "1111"), ("0100", "0000")]
EVO = "EvoScore(γ=1)"
Z = 1.959964 + 0.841621


def load(runs: list[Path]) -> list[dict]:
    eps = []
    for run in runs:
        for f in sorted(run.glob("S*/*/*/summary.json")):
            if ".retry" in f.parent.name:
                continue
            s = json.loads(f.read_text())
            s["_run"] = run.name
            eps.append(s)
    return eps


def evo(e):
    return e["metrics"].get(EVO, 0.0)


def arm_stats(eps):
    out = {}
    for a in ARMS:
        xs = [e for e in eps if e["arm"] == a]
        if not xs:
            continue
        acc = Counter(v.get("intent") for e in xs for v in e["versions"][1:])
        ev = [e["costs"]["evolution"] for e in xs]
        out[a] = {"episodes": len(xs),
                  "mean_evoscore": round(statistics.mean(evo(e) for e in xs), 4),
                  "median_evoscore": round(statistics.median(evo(e) for e in xs), 4),
                  "collapsed_to_zero": sum(e["init_pass"] > 0 and min(e["sequence"]) == 0 for e in xs),
                  "final_below_initial": sum(e["sequence"][-1] < e["init_pass"] for e in xs),
                  "final_above_initial": sum(e["sequence"][-1] > e["init_pass"] for e in xs),
                  "episodes_with_accepted_edit": sum(len(e["versions"]) > 1 for e in xs),
                  "accepted_intents": dict(acc.most_common()),
                  "candidates": sum(c.get("candidates", 0) for c in ev),
                  "rejected_static": sum(c.get("rejected_static", 0) for c in ev),
                  "rejected_conventional": sum(c.get("rejected_conventional", 0) for c in ev),
                  "rejected_empirical": sum(c.get("rejected_empirical", 0) for c in ev),
                  "mean_stale_reads": round(statistics.mean(e["stale_reads"] for e in xs), 2),
                  "mean_programmer_tokens_k": round(statistics.mean(e["costs"]["programmer"]["tokens"] for e in xs) / 1e3, 1),
                  "mean_evolution_tokens_k": round(statistics.mean(c.get("tokens", 0) for c in ev) / 1e3, 1),
                  "mean_check_seconds": round(statistics.mean(c.get("check_seconds", 0) for c in ev), 3),
                  "mean_replay_seconds": round(statistics.mean(c.get("replay_seconds", 0) for c in ev), 1)}
    return out


def _pairs(eps, a, b):
    idx = {(e["task"], e["seed"], e["arm"]): e for e in eps}
    keys = sorted({(t, s) for t, s, x in idx if x == a and (t, s, b) in idx})
    return {k: evo(idx[(*k, a)]) - evo(idx[(*k, b)]) for k in keys}


def _boot(units: list[list[float]], B=10000, seed=7):
    rng = random.Random(seed)
    def m(us):
        flat = [x for u in us for x in u]
        return sum(flat) / len(flat)
    bs = sorted(m([rng.choice(units) for _ in units]) for _ in range(B))
    return [round(bs[int(0.025 * B)], 4), round(bs[int(0.975 * B) - 1], 4)]


def paired(eps, a, b):
    d = _pairs(eps, a, b)
    if not d:
        return None
    xs = list(d.values())
    tasks = {}
    for (t, _), x in d.items():
        tasks.setdefault(t, []).append(x)
    wins, losses = sum(x > 1e-9 for x in xs), sum(x < -1e-9 for x in xs)
    n = wins + losses
    sign_p = min(1.0, 2 * sum(math.comb(n, k) for k in range(min(wins, losses) + 1)) / 2 ** n) if n else 1.0
    return {"pairs": len(xs), "mean_diff": round(sum(xs) / len(xs), 4),
            "ci95_pairs": _boot([[x] for x in xs]), "ci95_tasks": _boot(list(tasks.values())),
            "wins": wins, "losses": losses, "ties": len(xs) - n, "sign_test_p": round(sign_p, 4),
            "sd": round(statistics.stdev(xs), 4) if len(xs) > 1 else None}


def interaction(eps, a, b):
    s0 = _pairs([e for e in eps if e["condition"] == "S0"], a, b)
    s5 = _pairs([e for e in eps if e["condition"] == "S5"], a, b)
    keys = sorted(set(s0) & set(s5))
    if not keys:
        return None
    d = [s5[k] - s0[k] for k in keys]
    return {"pairs": len(d), "mean_diff": round(sum(d) / len(d), 4), "ci95_pairs": _boot([[x] for x in d])}


def sizing(eps, margins=(0.05, 0.10)):
    out = {}
    for a, b in SIZING:
        xs = list(_pairs(eps, a, b).values())
        if len(xs) < 3:
            continue
        sd = statistics.stdev(xs)
        out[f"{a}-{b}"] = {"pairs": len(xs), "sd": round(sd, 4),
                           **{f"units_for_{m:.2f}": max(1, math.ceil((Z * sd / m) ** 2)) for m in margins}}
    return out


def s5_migrations(eps):
    out = {}
    for a in ARMS:
        xs = [e for e in eps if e["arm"] == a and e["condition"] == "S5"]
        if not xs:
            continue
        acc = [{v.get("intent") for v in e["versions"][1:]} for e in xs]
        out[a] = {"episodes": len(xs),
                  "report_migration": sum("ReportSchemaMigration" in s for s in acc),
                  "tool_replacement": sum("ReplaceObsoleteTestTool" in s for s in acc),
                  "both": sum({"ReportSchemaMigration", "ReplaceObsoleteTestTool"} <= s for s in acc),
                  "stale_free": sum(e["stale_reads"] == 0 for e in xs),
                  "mean_stale_reads": round(statistics.mean(e["stale_reads"] for e in xs), 2)}
    return out


def per_task(eps):
    out = {}
    for c in sorted({e["condition"] for e in eps}):
        for t in sorted({e["task"] for e in eps}):
            row = {}
            for a in ARMS:
                xs = [evo(e) for e in eps if e["condition"] == c and e["task"] == t and e["arm"] == a]
                if xs:
                    row[a] = round(statistics.mean(xs), 3)
            out.setdefault(c, {})[t] = row
    return out


def main(argv):
    root = Path("artifacts/runs")
    runs = [Path(a) for a in argv] or sorted(root.glob("pilot_*"))
    eps = load(runs)
    conds = sorted({e["condition"] for e in eps})
    res = {"runs": sorted({e["_run"] for e in eps}), "episodes": len(eps),
           "tasks": sorted({e["task"] for e in eps}), "seeds": sorted({e["seed"] for e in eps}),
           "conditions": {c: {"arms": arm_stats([e for e in eps if e["condition"] == c]),
                              "paired_evoscore": {f"{a}-{b}": paired([e for e in eps if e["condition"] == c], a, b)
                                                  for a, b in PAIRS}} for c in conds},
           "interaction_S5_minus_S0": {f"{a}-{b}": interaction(eps, a, b) for a, b in PAIRS},
           "s5_migrations": s5_migrations(eps), "sizing": sizing(eps), "per_task": per_task(eps)}
    out = Path("artifacts/analysis")
    (out / "pilot_summary.json").write_text(json.dumps(res, indent=1))
    L = [f"# SWE-CI pilot: {res['episodes']} episodes, {len(res['tasks'])} tasks, seeds {res['seeds']}", ""]
    for c in conds:
        L += [f"## {c}", "", "| Arm | n | Mean EvoScore | Median | Collapsed to 0 | Final < init | Final > init | "
              "Episodes with edit | Static rej. | Empirical rej. | Stale reads | Prog. tok (k) | Evo. tok (k) |",
              "|" + "---|" * 13]
        for a, s in res["conditions"][c]["arms"].items():
            L.append(f"| {a} | {s['episodes']} | {s['mean_evoscore']:+.4f} | {s['median_evoscore']:+.4f} | "
                     f"{s['collapsed_to_zero']} | {s['final_below_initial']} | {s['final_above_initial']} | "
                     f"{s['episodes_with_accepted_edit']} | {s['rejected_static']} | {s['rejected_empirical']} | "
                     f"{s['mean_stale_reads']} | {s['mean_programmer_tokens_k']} | {s['mean_evolution_tokens_k']} |")
        L += ["", "| Contrast | Pairs | Mean diff | 95% CI (pairs) | 95% CI (tasks) | W/L/T | sign p |", "|" + "---|" * 7]
        for k, p in res["conditions"][c]["paired_evoscore"].items():
            if p:
                L.append(f"| {k} | {p['pairs']} | {p['mean_diff']:+.4f} | [{p['ci95_pairs'][0]:+.4f}, {p['ci95_pairs'][1]:+.4f}] | "
                         f"[{p['ci95_tasks'][0]:+.4f}, {p['ci95_tasks'][1]:+.4f}] | {p['wins']}/{p['losses']}/{p['ties']} | {p['sign_test_p']} |")
        L.append("")
    L += ["## S5 minus S0", "", "| Contrast | Pairs | Mean | 95% CI |", "|---|---|---|---|"]
    for k, p in res["interaction_S5_minus_S0"].items():
        if p:
            L.append(f"| {k} | {p['pairs']} | {p['mean_diff']:+.4f} | [{p['ci95_pairs'][0]:+.4f}, {p['ci95_pairs'][1]:+.4f}] |")
    L += ["", "## S5 migrations", "", "| Arm | n | Report migration | Tool replacement | Both | Stale-free | Mean stale |", "|" + "---|" * 7]
    for a, s in res["s5_migrations"].items():
        L.append(f"| {a} | {s['episodes']} | {s['report_migration']} | {s['tool_replacement']} | {s['both']} | {s['stale_free']} | {s['mean_stale_reads']} |")
    L += ["", "## Sizing (paired units, alpha 0.05, power 0.8)", "", "| Contrast | Pairs | SD | n for 0.05 | n for 0.10 |", "|---|---|---|---|---|"]
    for k, s in res["sizing"].items():
        L.append(f"| {k} | {s['pairs']} | {s['sd']} | {s['units_for_0.05']} | {s['units_for_0.10']} |")
    (out / "pilot_summary.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
