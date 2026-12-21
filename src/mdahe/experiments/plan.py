"""`mdahe plan --from-pilot`: tasks needed to detect a practical EvoScore margin from pilot variance."""
from __future__ import annotations

import math
import statistics

from ..analysis.analyze import load


def plan(from_pilot: bool = True, margin: float = 0.05, alpha: float = 0.05, power: float = 0.8) -> dict:
    rows = [r for r in load("pilot_*")] if from_pilot else []
    if not rows:
        return {"status": "BLOCKED", "reason": "no pilot cohort found", "resume": "mdahe run --profile pilot"}
    by = {}
    for r in rows:
        by.setdefault((r["cond"], r["task"], r["seed"]), {})[r["arm"]] = r["evo"]
    diffs = [v["1111"] - v["0000"] for v in by.values() if "1111" in v and "0000" in v]
    if len(diffs) < 3:
        return {"status": "BLOCKED", "reason": f"only {len(diffs)} paired pilot observations"}
    sd = statistics.stdev(diffs)
    z = 1.959964 + 0.841621  # alpha=0.05 two-sided, power 0.8
    n = math.ceil((z * sd / margin) ** 2)
    return {"status": "ok", "pilot_pairs": len(diffs), "sd": sd, "margin": margin, "paired_units_needed": n}
