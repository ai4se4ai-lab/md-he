"""`mdahe demo --case regression-memory`: offline end-to-end demonstration.

Uses the regression-memory FIXTURE and, by default, the deterministic
ScriptedFixtureProvider.  Its measurements are fixture measurements and never
enter benchmark tables.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from .dsl.compiler import load_dir
from .evolution.controller import Schedule, Trajectory, arm_from_id
from .evolution.episode import FixtureEpisode
from .evolution.proposer import RuleBasedProposer
from .harness import HarnessArtifact
from .paths import FIXTURES_DIR, REPO
from .runtime.contracts import REPORT_V2


def _provider(name: str):
    if name == "scripted":
        from .fixtures.scripted import ScriptedFixtureProvider
        return ScriptedFixtureProvider()
    from .providers.base import OllamaProvider
    return OllamaProvider(name.removeprefix("ollama:"))


def run_demo(case: str, out: Path, provider: str = "scripted", arms=("NOEVO", "1111", "0000")) -> dict:
    if case != "regression-memory":
        raise SystemExit(f"unknown demo case {case}")
    h0 = HarnessArtifact.from_model(load_dir(REPO / "harnesses" / "programmer" / "H0"), "1111")
    rows = []
    for cond, shift in (("S0", {}), ("S1", {5: REPORT_V2})):
        for arm in arms:
            env = FixtureEpisode(FIXTURES_DIR / "regression_memory", sys.executable, shift=shift)
            t = Trajectory(env, arm_from_id(arm), h0, _provider(provider), RuleBasedProposer(), Schedule(),
                           out / cond / arm, condition=cond)
            s = t.run()
            rows.append({"condition": cond, "arm": arm, "sequence": s["sequence"],
                         "evoscore": round(s["metrics"]["EvoScore(γ=1)"], 4),
                         "hidden": f"{s['hidden']['passed']}/{s['hidden']['total']}",
                         "accepted": [v.get("intent") for v in s["versions"][1:]],
                         "stale_reads": s["stale_reads"], "incompatible_writes": s["incompatible_writes"]})
    res = {"label": "FIXTURE (not a benchmark measurement)", "provider": provider, "summary": rows}
    (out / "demo.json").write_text(json.dumps(res, indent=2))
    return res
