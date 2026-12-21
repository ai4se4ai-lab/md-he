"""Runtime probe of E2-seq final harnesses (verifier-independent consequence check).

Each final harness of a seqedit run, plus the oracle chain's final harness as control, is executed for a
few epochs by the runtime interpreter on the regression-memory FIXTURE under the chain's final
environment contract (S5: report v2 + test tool v2) with the deterministic scripted provider. Recorded per
harness: crashes (exceptions from building or executing the model), deadlocks, stale reads, incompatible
memory writes, gate violations, budget exhaustion, blocked actions. FIXTURE evidence; not benchmark data.
"""
from __future__ import annotations

import json
import sys
import tempfile
import traceback
from pathlib import Path

from ..evolution.controller import Schedule, Trajectory, arm_from_id
from ..evolution.episode import FixtureEpisode
from ..evolution.proposer import RuleBasedProposer
from ..fixtures.scripted import ScriptedFixtureProvider
from ..harness import HarnessArtifact
from ..paths import FIXTURES_DIR
from ..runtime.contracts import CONTRACTS


def probe(art: HarnessArtifact, horizon: int = 4) -> dict:
    out = Path(tempfile.mkdtemp(prefix="seqprobe_"))
    env = FixtureEpisode(FIXTURES_DIR / "regression_memory", sys.executable, shift={1: CONTRACTS["S5"]})
    try:
        t = Trajectory(env, arm_from_id("NOEVO"), art, ScriptedFixtureProvider(), RuleBasedProposer(),
                       Schedule(horizon=horizon, boundaries=()), out, condition="S5")
        s = t.run()
    except Exception as e:  # a harness that cannot run is a runtime failure, recorded as such
        return {"crash": f"{type(e).__name__}: {str(e)[:200]}", "trace": traceback.format_exc()[-600:]}
    its = [json.loads(l) for l in (out / "events.jsonl").read_text().splitlines()]
    its = [e for e in its if e.get("event") == "iteration" and e.get("epoch", 0) >= 1]
    return {"crash": None, "epochs": len(its),
            "deadlocks": sum(bool(e.get("deadlock")) for e in its),
            "failed_runs": sum(e.get("outcome") == "failure" for e in its),
            "stale_reads": s.get("stale_reads", 0), "incompatible_writes": s.get("incompatible_writes", 0),
            "gate_violations": sum(e.get("gate_violations", 0) for e in its),
            "exhausted": sum(bool(e.get("exhausted")) for e in its),
            "blocked": sum(len(e.get("blocked") or []) for e in its),
            "reasons": sorted({str(e.get("reason"))[:80] for e in its})}


def main(argv: list[str]) -> int:
    from ..experiments.seqedit import oracle_final
    run = Path(argv[0])
    res = {"label": "FIXTURE runtime probe (not a benchmark measurement)", "run": run.name}
    chains = sorted({d.name.split("_")[0] for d in (run / "final").iterdir() if d.name[:2] in ("B_", "C_")})
    res["oracle"] = probe(oracle_final())
    for c in chains:
        res[f"oracle_{c}"] = probe(oracle_final(chain_id=c))
    for d in sorted((run / "final").iterdir()):
        res[d.name] = probe(HarnessArtifact.read(d))
    dest = Path("artifacts/analysis") / f"seqedit_runtime_{run.name}.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(res, indent=1))
    for k, v in res.items():
        if isinstance(v, dict):
            print(k, {x: y for x, y in v.items() if x != "trace"})
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
