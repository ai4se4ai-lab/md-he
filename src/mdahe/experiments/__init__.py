"""Experiment profiles: smoke, pilot, confirmatory, extended, exhaustive.

Each trajectory directory is created once and never overwritten; ``--resume``
skips trajectories whose summary.json exists.  A run manifest pins the code
hash, configuration hash, model digest, dataset/upstream revisions and the
parity records of the tasks used.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import yaml

from ..paths import ARTIFACTS_DIR, EXPERIMENTS_DIR, REPO

SRC = REPO / "src" / "mdahe"


def tree_hash(*roots: Path, patterns=("*.py", "*.lark", "*.yaml", "*.hb", "*.hi", "*.hc", "*.ho", "*.ocl")) -> str:
    h = hashlib.sha256()
    for root in roots:
        files = sorted(p for pat in patterns for p in Path(root).rglob(pat) if "__pycache__" not in p.parts)
        for p in files:
            h.update(str(p.relative_to(REPO)).encode())
            h.update(p.read_bytes())
    return h.hexdigest()


def code_hash() -> str:
    return tree_hash(SRC, REPO / "rules", REPO / "languages", REPO / "harnesses", REPO / "metamodel" / "constraints")


def load_study(path: Path | None = None) -> dict:
    return yaml.safe_load(Path(path or EXPERIMENTS_DIR / "study.yaml").read_text())


def parity_tasks(mode: str = "exact") -> list[str]:
    out = []
    for p in sorted((REPO / "work" / "swe-ci").glob("*/parity.json")):
        r = json.loads(p.read_text())
        if (mode == "exact" and r["parity"]) or (mode == "upstream" and r["current_rc"] <= 1 and r["target_rc"] <= 1):
            out.append(r["task_id"])
    return out


def _initial(arm: str):
    from ..dsl.compiler import load_dir
    from ..harness import HarnessArtifact
    from ..paths import RULES_DIR
    from ..rewrite.engine import RuleLibrary, apply_composite
    h0 = load_dir(REPO / "harnesses" / "programmer" / "H0")
    if arm == "FIXED":
        lib = RuleLibrary(RULES_DIR)
        m = h0
        for c in ("RegressionEvidence", "RegressionAwareValidation", "PatchApplyRecovery",
                  "LocalizationContextRepair", "PatchContextExpansion", "SafeRecoveryOnExhaustion",
                  "RollbackOnBrokenBuild", "ExposeTestSpecification"):
            m = apply_composite(m, lib, c, {}).model
        return HarnessArtifact.from_model(m, "1111")
    return HarnessArtifact.from_model(h0, "1111")


def run_profile(profile: str, *, resume: bool = False, models=None, tasks=None, limit=None, arms=None,
                conditions=None, horizon=None, seeds=None) -> int:
    study = load_study()
    if profile == "exhaustive":
        from ..matrix import verify_components
        res = verify_components()
        print(json.dumps(res["summary"], indent=2))
        return 0
    cfg = dict(study["profiles"][profile])
    if conditions:
        cfg["conditions"] = conditions
    if seeds:
        cfg["seeds"] = list(seeds)
    if horizon:
        cfg["horizon"] = horizon
        cfg["boundaries"] = [b for b in range(2, horizon, 2)]
    task_list = tasks or (parity_tasks("exact") if cfg["tasks"] == "parity_exact" else cfg["tasks"])
    if limit:
        task_list = task_list[:limit]
    if not task_list:
        print("BLOCKED: no task with exact parity is prepared; run `mdahe benchmark prepare --download` first")
        return 2
    from ..benchmark.swe_ci import SweCIEpisode
    from ..evolution.controller import Schedule, Trajectory, arm_from_id
    from ..evolution.proposer import RuleBasedProposer
    from ..providers.base import OllamaProvider
    from ..runtime.contracts import CONTRACTS
    arms = arms or cfg["arms"]
    if arms == "all16":
        arms = ["NOEVO", "FIXED", "TYPED"] + [format(i, "04b") for i in range(16)]
    model = (models or [study["models"]["programmer"]])[0]
    dec = study["decoding"]
    root = ARTIFACTS_DIR / "runs" / f"{profile}_{model.replace(':', '_').replace('/', '_')}_{code_hash()[:8]}"
    root.mkdir(parents=True, exist_ok=True)
    from ..providers.base import CachingProvider
    live = OllamaProvider(model, num_ctx=dec["num_ctx"])
    # common random numbers: local GPU serving is not bitwise deterministic (deviation D10), so all arms of a
    # cohort share one response cache; identical visible inputs receive identical completions.
    prov = CachingProvider(live, root / "llm_cache")
    prov.model_info = live.model_info
    manifest = {"profile": profile, "config": cfg, "model": prov.model_info(), "code_hash": code_hash(),
                "study_hash": hashlib.sha256((EXPERIMENTS_DIR / "study.yaml").read_bytes()).hexdigest(),
                "dataset_revision": study["benchmark"]["dataset_revision"],
                "upstream_commit": study["benchmark"]["upstream_commit"], "label": "SWE-CI adapted (arm64 rebuild)",
                "tasks": {t: json.loads((REPO / "work" / "swe-ci" / t / "parity.json").read_text()) for t in task_list},
                "python": sys.version, "started": time.strftime("%Y-%m-%dT%H:%M:%S")}
    mpath = root / f"manifest_{time.strftime('%Y%m%dT%H%M%S')}.json"
    mpath.write_text(json.dumps(manifest, indent=2))
    sched = Schedule(horizon=cfg["horizon"], boundaries=tuple(cfg["boundaries"]),
                     proposals_per_boundary=cfg["proposals_per_boundary"], replay_pool=cfg["replay_pool"])
    for cond in cfg["conditions"]:
        for task in task_list:
            for seed in cfg["seeds"]:
                for arm in arms:
                    out = root / cond / task / f"{arm}_s{seed}"
                    if (out / "summary.json").exists():
                        if resume:
                            continue
                        print(f"exists, skipping (never overwritten): {out}")
                        continue
                    if out.exists():   # incomplete earlier attempt: keep it, start a numbered retry
                        k = 1
                        while (out.parent / f"{out.name}.retry{k}").exists():
                            k += 1
                        out.rename(out.parent / f"{out.name}.retry{k}")
                    env = SweCIEpisode(task, REPO / "work" / "swe-ci", shift=_shift(cond, cfg["horizon"]))
                    editor = None
                    if arm == "FREE":
                        from ..evolution.free_editor import FreeEditor
                        editor = FreeEditor(prov, seed=seed, temperature=dec["temperature"])
                    t = Trajectory(env, arm_from_id(arm), _initial(arm), prov, RuleBasedProposer(), sched, out,
                                   seed=seed, condition=cond, editor=editor)
                    s = t.run()
                    print(json.dumps({"cond": cond, "task": task, "arm": arm, "seed": seed, "seq": s["sequence"],
                                      "init": s["init_pass"], "target": s["target_pass"],
                                      "evoscore": round(s["metrics"].get("EvoScore(γ=1)", 0), 4),
                                      "accepted": [v.get("intent") for v in s["versions"][1:]],
                                      "seconds": round(s["seconds"])}), flush=True)
    return 0


def _shift(cond: str, horizon: int) -> dict:
    from ..runtime.contracts import CONTRACTS
    if cond == "S0":
        return {}
    if cond == "S7":   # staged: report v2 first, then the test tool as well (two sequential coordinated changes)
        return {horizon // 3 + 1: CONTRACTS["S1"], (2 * horizon) // 3 + 1: CONTRACTS["S5"]}
    e = max(2, horizon // 2 + 1)
    return {e: CONTRACTS[cond]}
