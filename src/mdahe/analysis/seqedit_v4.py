"""E2-seq v4 analysis: per editor x arm rates with a trajectory-clustered bootstrap, and paired arm contrasts.

Unit of resampling: the trajectory (chain, seed). Each editor has 3 chains x 5 seeds = 15 trajectories per arm;
the same (chain, seed) pairs exist in every arm, so arm contrasts are paired by trajectory. Chains are only three,
so a chain-level bootstrap would be degenerate; chain-level results are reported descriptively instead.

Faulty deployments are split into *introduced* (the previous harness passed the verifier) and *inherited*
(the previous harness already failed it). Counts are exact; intervals are percentile bootstrap (B = 10,000).
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ARMS = ["PY", "DSL-U", "DSL-C", "TYPED", "RULES"]
CONTRASTS = [("DSL-C", "DSL-U"), ("DSL-C", "PY"), ("TYPED", "PY"), ("RULES", "PY"), ("DSL-C", "TYPED"),
             ("DSL-C", "RULES")]


def load(run: Path) -> list[dict]:
    return [json.loads(l) for l in (run / "rows.jsonl").read_text().splitlines() if l.strip()]


def trajectories(rows, arm):
    out = {}
    for r in rows:
        if r["arm"] == arm:
            out.setdefault((r.get("chain", "A"), r["seed"]), []).append(r)
    return {k: sorted(v, key=lambda r: r["step"]) for k, v in out.items()}


def traj_stats(rs: list[dict]) -> dict:
    """Per-trajectory measures."""
    prev_valid = True  # H0 passes the verifier under S0
    intro = inher = 0
    for r in rs:
        if r["latent_fault"]:
            if prev_valid:
                intro += 1
            else:
                inher += 1
        prev_valid = r["harness_valid"]
    prefix = 0
    for r in rs:
        if not (r["chain_ok"] and r["harness_valid"]):
            break
        prefix += 1
    fin = rs[-1]
    met = sum(all(v is True for v in w.values()) for w in fin["witness"].values())
    return {"steps": len(rs), "deployed": sum(r["deployed"] for r in rs),
            "cv": sum(r["deployed"] and r["intent_ok"] and r["harness_valid"] for r in rs),
            "faulty": sum(r["latent_fault"] for r in rs), "faulty_introduced": intro, "faulty_inherited": inher,
            "step1_ok": bool(rs[0]["deployed"] and rs[0]["intent_ok"]),
            "final_valid": bool(fin["harness_valid"]), "final_met": met,
            "final_valid_met": met if fin["harness_valid"] else 0,
            "valid_prefix": prefix, "tokens": sum(r["tokens"] for r in rs), "calls": sum(r["calls"] for r in rs)}


def boot(vals_by_traj: dict, keys: list, f, B=10000, seed=7):
    rng = random.Random(seed)
    est = f([vals_by_traj[k] for k in keys])
    bs = sorted(f([vals_by_traj[rng.choice(keys)] for _ in keys]) for _ in range(B))
    return est, bs[int(0.025 * B)], bs[int(0.975 * B) - 1]


def rate(field):
    return lambda xs: sum(x[field] for x in xs) / sum(x["steps"] for x in xs)


def mean(field):
    return lambda xs: sum(x[field] for x in xs) / len(xs)


def analyse(run: Path) -> dict:
    rows = load(run)
    per = {a: {k: traj_stats(v) for k, v in trajectories(rows, a).items()} for a in ARMS}
    per = {a: v for a, v in per.items() if v}
    keys = sorted(next(iter(per.values())))
    res = {"run": run.name, "editor": rows[0].get("editor"), "trajectories": len(keys), "arms": {}, "contrasts": {},
           "by_chain": {}}
    for a, t in per.items():
        xs = list(t.values())
        res["arms"][a] = {
            "deployed": sum(x["deployed"] for x in xs), "steps": sum(x["steps"] for x in xs),
            "correct_valid": sum(x["cv"] for x in xs), "faulty": sum(x["faulty"] for x in xs),
            "faulty_introduced": sum(x["faulty_introduced"] for x in xs),
            "faulty_inherited": sum(x["faulty_inherited"] for x in xs),
            "step1_ok": sum(x["step1_ok"] for x in xs), "final_valid": sum(x["final_valid"] for x in xs),
            "final_valid_met_mean": mean("final_valid_met")(xs), "final_met_mean": mean("final_met")(xs),
            "valid_prefix_mean": mean("valid_prefix")(xs),
            "tokens": sum(x["tokens"] for x in xs), "calls": sum(x["calls"] for x in xs),
            "cv_rate_ci": boot(t, keys, rate("cv")), "faulty_rate_ci": boot(t, keys, rate("faulty")),
            "final_valid_met_ci": boot(t, keys, mean("final_valid_met")),
        }
    for a, b in CONTRASTS:
        if a not in per or b not in per:
            continue
        diff = {k: {"steps": per[a][k]["steps"], "cv": per[a][k]["cv"] - per[b][k]["cv"],
                    "faulty": per[a][k]["faulty"] - per[b][k]["faulty"],
                    "fvm": per[a][k]["final_valid_met"] - per[b][k]["final_valid_met"]} for k in keys}
        res["contrasts"][f"{a} - {b}"] = {"cv_rate": boot(diff, keys, rate("cv")),
                                          "faulty_rate": boot(diff, keys, rate("faulty")),
                                          "final_valid_met": boot(diff, keys, mean("fvm"))}
    for c in sorted({k[0] for k in keys}):
        res["by_chain"][c] = {a: {"cv": sum(per[a][k]["cv"] for k in keys if k[0] == c),
                                  "faulty": sum(per[a][k]["faulty"] for k in keys if k[0] == c),
                                  "final_valid": sum(per[a][k]["final_valid"] for k in keys if k[0] == c)}
                              for a in per}
    # per-intent correct-and-valid deployments (pooled over chains and seeds)
    res["by_intent"] = {}
    for r in rows:
        d = res["by_intent"].setdefault(r["intent"], {}).setdefault(r["arm"], [0, 0])
        d[0] += bool(r["deployed"] and r["intent_ok"] and r["harness_valid"])
        d[1] += 1
    return res


def fmt_ci(t, pct=True):
    e, lo, hi = t
    return f"{100 * e:.0f}% [{100 * lo:.0f}, {100 * hi:.0f}]" if pct else f"{e:.2f} [{lo:.2f}, {hi:.2f}]"


def to_md(res: dict) -> str:
    L = [f"## {res['run']} (editor {res['editor']}, {res['trajectories']} trajectories per arm)", "",
         "| Arm | Deployed | Correct and valid (rate, 95% CI) | Faulty deployed: new / inherited | Step 1 ok | "
         "Final valid | Final valid intents (mean, CI) | Valid prefix | Tokens |", "|---|---|---|---|---|---|---|---|---|"]
    for a, s in res["arms"].items():
        L.append(f"| {a} | {s['deployed']}/{s['steps']} | {s['correct_valid']} ({fmt_ci(s['cv_rate_ci'])}) | "
                 f"{s['faulty']}: {s['faulty_introduced']} / {s['faulty_inherited']} | {s['step1_ok']}/15 | "
                 f"{s['final_valid']}/15 | {fmt_ci(s['final_valid_met_ci'], False)} | {s['valid_prefix_mean']:.1f} | "
                 f"{s['tokens'] / 1000:.0f}k |")
    L += ["", "| Paired contrast | Correct-and-valid rate | Faulty-deployment rate | Final valid intents |",
          "|---|---|---|---|"]
    for k, c in res["contrasts"].items():
        L.append(f"| {k} | {fmt_ci(c['cv_rate'])} | {fmt_ci(c['faulty_rate'])} | {fmt_ci(c['final_valid_met'], False)} |")
    L += ["", "By chain (correct and valid / faulty / final valid):", ""]
    for c, d in res["by_chain"].items():
        L.append(f"- {c}: " + "; ".join(f"{a} {v['cv']}/{v['faulty']}/{v['final_valid']}" for a, v in d.items()))
    L += ["", "By intent (correct and valid deployments / steps):", ""]
    for i, d in res["by_intent"].items():
        L.append(f"- {i}: " + "; ".join(f"{a} {v[0]}/{v[1]}" for a, v in d.items()))
    return "\n".join(L) + "\n"


def main(argv: list[str]) -> int:
    dest = Path("artifacts/analysis")
    dest.mkdir(parents=True, exist_ok=True)
    out, md = {}, []
    for a in argv:
        r = analyse(Path(a))
        out[r["run"]] = r
        md.append(to_md(r))
    (dest / "seqedit_v4.json").write_text(json.dumps(out, indent=1))
    (dest / "seqedit_v4.md").write_text("\n".join(md))
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
