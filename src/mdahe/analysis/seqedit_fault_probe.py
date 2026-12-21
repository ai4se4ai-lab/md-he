"""Fault-injection runtime probe of E2-seq final harnesses (tests verifier-predicted faults at runtime).

The plain runtime probe (seqedit_runtime_probe) uses a fixture whose test runs always complete normally, so
outcome-handling faults (unhandled timeout / error / collection_error / infra_error, no fallback after the
retry bound) are never exercised. Here the programmer's targeted test runs (test_ids given; the evaluator's
full runs are untouched) are replaced by an injected fault from epoch 1 on:

  timeout          the run times out
  infra_error      the runner reports an infrastructure failure
  collection_error the runner cannot collect the tests
  persistent_fail  every targeted test keeps failing (exercises retry bounds)

Every final harness of a run, and each oracle chain's final harness as control, runs `horizon` epochs per
fault under S5 with the scripted provider. Recorded: deadlocks (no enabled transition), crashes, runs that
end in the failure state. FIXTURE evidence; not benchmark data.
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

from ..evolution.controller import Schedule, Trajectory, arm_from_id
from ..evolution.episode import FixtureEpisode
from ..evolution.proposer import RuleBasedProposer
from ..fixtures.scripted import ScriptedFixtureProvider
from ..harness import HarnessArtifact
from ..paths import FIXTURES_DIR
from ..runtime.contracts import CONTRACTS
from ..runtime.tools import TestRun

FAULTS = ["timeout", "infra_error", "collection_error", "persistent_fail"]


class InjectingBackend:
    def __init__(self, inner, fault: str):
        self.inner, self.fault, self.injected = inner, fault, 0

    def run(self, workspace, test_ids, timeout):
        if test_ids is None:  # evaluator / collection: real run
            return self.inner.run(workspace, test_ids, timeout)
        self.injected += 1
        if self.fault == "timeout":
            return TestRun({}, -1, 0.0, timed_out=True)
        if self.fault == "infra_error":
            return TestRun({t: "error" for t in test_ids}, 3, 0.0, infra_error=True)
        if self.fault == "collection_error":
            return TestRun({}, 2, 0.0, collection_error=True)
        return TestRun({t: "failed" for t in test_ids}, 1, 0.0)


def probe(art: HarnessArtifact, fault: str, horizon: int = 2) -> dict:
    out = Path(tempfile.mkdtemp(prefix="seqfault_"))
    env = FixtureEpisode(FIXTURES_DIR / "regression_memory", sys.executable, shift={1: CONTRACTS["S5"]})
    inj = InjectingBackend(env.tests, fault)
    env.tests = inj
    try:
        t = Trajectory(env, arm_from_id("NOEVO"), art, ScriptedFixtureProvider(), RuleBasedProposer(),
                       Schedule(horizon=horizon, boundaries=()), out, condition="S5")
        t.run()
    except Exception as e:
        return {"crash": f"{type(e).__name__}: {str(e)[:200]}", "injected": inj.injected}
    ev = [json.loads(l) for l in (out / "events.jsonl").read_text().splitlines()]
    its = [e for e in ev if e.get("event") == "iteration" and e.get("epoch", 0) >= 1]
    return {"crash": None, "injected": inj.injected, "epochs": len(its),
            "deadlocks": sum(bool(e.get("deadlock")) for e in its),
            "failed_runs": sum(e.get("outcome") == "failure" for e in its),
            "reasons": sorted({str(e.get("reason"))[:100] for e in its})}


def regression_check_status(art: HarnessArtifact) -> str:
    """absent | vacuous (reads no existing memory store, so the interpreter passes it without running tests) | live"""
    m = art.build()
    st = m.by_name("State", "RegressionCheck")
    if st is None:
        return "absent"
    cap = m.deref1(st, "capability")
    stores = [e.split(":", 1)[1] for e in (cap.attrs.get("effects", []) if cap else []) if e.startswith("read_memory:")]
    return "live" if any(m.by_name("MemoryStore", x) for x in stores) else "vacuous"


def main(argv: list[str]) -> int:
    from ..experiments.seqedit import oracle_final
    run = Path(argv[0])
    finals = sorted((run / "final").iterdir())
    chains = sorted({d.name.split("_")[0] for d in finals if d.name[:2] in ("B_", "C_")})
    targets = {"oracle": oracle_final(), **{f"oracle_{c}": oracle_final(chain_id=c) for c in chains}}
    targets.update({d.name: HarnessArtifact.read(d) for d in finals})
    res = {"label": "FIXTURE fault-injection probe (not a benchmark measurement)", "run": run.name, "faults": FAULTS}
    for name, art in targets.items():
        res[name] = {f: probe(art, f) for f in FAULTS}
        res[name]["regression_check"] = regression_check_status(art)
        print(name, {f: (v.get("crash") or v["deadlocks"]) for f, v in res[name].items() if f in FAULTS},
              res[name]["regression_check"], flush=True)
    dest = Path("artifacts/analysis") / f"seqedit_faults_{run.name}.json"
    dest.write_text(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
