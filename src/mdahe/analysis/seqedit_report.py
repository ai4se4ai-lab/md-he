"""Cross-run summary of the E2-seq sequential harness-editing experiment.

Reads rows.jsonl of each seqedit run and reports, per arm:
deployed steps, intent-correct deployed steps, correct-and-valid deployed steps (intent witness true
and the full verifier passes), faulty harnesses deployed, intents satisfied by the final harness, final
harness validity, LLM calls and tokens. Nothing is estimated; counts only.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ARMS = ["PY", "DSL-U", "DSL-C", "TYPED", "RULES"]


def summarise_run(run: Path) -> dict:
    rows = [json.loads(line) for line in (run / "rows.jsonl").read_text().splitlines() if line.strip()]
    out = {}
    for arm in ARMS:
        rs = [r for r in rows if r["arm"] == arm]
        if not rs:
            continue
        trajs = sorted({(r.get("chain", "A"), r["seed"]) for r in rs})
        finals = [max((r for r in rs if (r.get("chain", "A"), r["seed"]) == t), key=lambda r: r["step"]) for t in trajs]
        final_sat = [sum(all(v for v in w.values()) for w in f["witness"].values()) for f in finals]
        out[arm] = {
            "trajectories": len(trajs),
            "steps": len(rs),
            "deployed": sum(r["deployed"] for r in rs),
            "deployed_correct": sum(r["deployed"] and r["intent_ok"] for r in rs),
            "deployed_correct_valid": sum(r["deployed"] and r["intent_ok"] and r["harness_valid"] for r in rs),
            "faulty_deployed": sum(r["latent_fault"] for r in rs),
            "final_intents_satisfied": final_sat,
            "final_valid": [f["harness_valid"] for f in finals],
            "final_valid_intents": [n if f["harness_valid"] else 0 for n, f in zip(final_sat, finals)],
            "calls": sum(r.get("calls", 0) for r in rs),
            "tokens": sum(r.get("tokens", 0) for r in rs),
        }
    return out


def main(argv: list[str]) -> int:
    runs = [Path(a) for a in argv] or sorted(Path("artifacts/runs").glob("*_seqedit_*"))
    res = {r.name: summarise_run(r) for r in runs if (r / "rows.jsonl").exists()}
    dest = Path("artifacts/analysis"); dest.mkdir(parents=True, exist_ok=True)
    (dest / "seqedit_summary.json").write_text(json.dumps(res, indent=1))
    lines = []
    for name, arms in res.items():
        lines += [f"## {name}", "", "| Arm | Deployed | Correct | Correct and valid | Faulty deployed | "
                  "Final: intents met / valid | Tokens |", "|---|---|---|---|---|---|---|"]
        for a, s in arms.items():
            fin = ", ".join(f"{n}/{'V' if v else 'X'}" for n, v in zip(s["final_intents_satisfied"], s["final_valid"]))
            lines.append(f"| {a} | {s['deployed']}/{s['steps']} | {s['deployed_correct']} | {s['deployed_correct_valid']} | "
                         f"{s['faulty_deployed']} | {fin} | {s['tokens'] / 1000:.0f}k |")
        lines.append("")
    (dest / "seqedit_summary.md").write_text("\n".join(lines))
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
