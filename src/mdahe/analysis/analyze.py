"""Paired contrasts per cohort with a task-cluster bootstrap (smoke/pilot data are descriptive only)."""
from __future__ import annotations

import json
import random
from collections import defaultdict

from ..paths import ARTIFACTS_DIR

CONTRASTS = [("0000", "FIXED"), ("1111", "0000"), ("TYPED", "0000"), ("1111", "NOEVO")]


def load(cohort_glob: str = "*_????????"):
    rows = []
    for s in ARTIFACTS_DIR.glob(f"runs/{cohort_glob}/*/*/*/summary.json"):
        d = json.loads(s.read_text())
        rows.append({"cohort": s.parts[-5], "cond": d["condition"], "task": d["task"], "arm": d["arm"],
                     "seed": d["seed"], "evo": d["metrics"].get("EvoScore(γ=1)", 0.0)})
    return rows


def boot_ci(diffs_by_task: dict, reps: int = 10_000, seed: int = 0):
    tasks = list(diffs_by_task)
    if not tasks:
        return None
    rng = random.Random(seed)
    mean = lambda ts: sum(sum(diffs_by_task[t]) / len(diffs_by_task[t]) for t in ts) / len(ts)
    est = mean(tasks)
    bs = sorted(mean([rng.choice(tasks) for _ in tasks]) for _ in range(reps))
    return {"estimate": est, "lo": bs[int(0.025 * reps)], "hi": bs[int(0.975 * reps) - 1], "tasks": len(tasks)}


def analyze(frozen: bool = False) -> dict:
    rows = load()
    out = {"n_trajectories": len(rows), "frozen": frozen, "contrasts": {}}
    by = defaultdict(dict)
    for r in rows:
        by[(r["cohort"], r["cond"], r["task"], r["seed"])][r["arm"]] = r["evo"]
    for a, b in CONTRASTS:
        for cohort_cond in sorted({(k[0], k[1]) for k in by}):
            diffs = defaultdict(list)
            for k, arms in by.items():
                if (k[0], k[1]) == cohort_cond and a in arms and b in arms:
                    diffs[k[2]].append(arms[a] - arms[b])
            ci = boot_ci(diffs)
            if ci:
                out["contrasts"][f"{cohort_cond[0]}|{cohort_cond[1]}|{a}-{b}"] = ci
    return out
