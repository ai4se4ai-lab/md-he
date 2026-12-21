"""Evolution controller (Stage 8 algorithm) with explicit state transitions.

    initialize pinned host, repository, H0, memory, budget and run manifest
    for each epoch allowed by upstream termination rules
        expose only permitted inputs; run fixed architect and current programmer harness
        evaluate with the independent service; archive repository snapshot and harness version
        if done: stop
        at a scheduled boundary: build evidence from visible events, propose, check, replay,
        compare with incumbent on the same replays, commit atomically or retain incumbent
    finalize all records and score once

Code changes already earned remain in the repository; harness changes persist
into later epochs and never earn credit retroactively.
"""
from __future__ import annotations

import copy
import hashlib
import json
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path

from ..benchmark.metrics import metrics_func, per_test_regressions, running_quality, time_to_quality
from ..harness import HarnessArtifact
from ..metamodel.model import HarnessModel
from ..metamodel.spec import VIEW_BIT, VIEWS
from ..paths import RULES_DIR
from ..providers.base import Provider
from ..records.events import EventLog
from ..rewrite.engine import RuleLibrary, apply_steps
from ..runtime.contracts import EnvContract, HostPolicy
from ..runtime.interpreter import Interpreter
from ..runtime.state import MemoryState
from ..verify.verifier import Verifier
from .edits import EditError, apply_typed_ops, graph_diff
from .episode import EpisodeEnv, Evaluation


@dataclass
class ArmConfig:
    arm: str                 # FIXED | NOEVO | 0000..1111 | TYPED | FROZEN_BEST
    mask: str = "1111"       # representation of each view
    evolve: bool = True
    typed: bool = False      # TYPED arm: direct typed ops instead of rules
    adaptive: bool = False   # runtime adaptation via public docs (FIXED)
    checked: bool = True     # False: the full verifier is never consulted (FREE)
    note: str = ""

    def to_json(self):
        return dict(self.__dict__)


@dataclass
class Schedule:
    horizon: int = 8
    boundaries: tuple[int, ...] = (2, 4, 6)
    proposals_per_boundary: int = 2
    replay_pool: int = 2

    def to_json(self):
        return {"horizon": self.horizon, "boundaries": list(self.boundaries),
                "proposals_per_boundary": self.proposals_per_boundary, "replay_pool": self.replay_pool}


@dataclass
class ReplayCase:
    epoch: int
    snapshot: Path
    requirement: str
    ev_before: Evaluation
    memory: MemoryState


def arm_from_id(arm: str) -> ArmConfig:
    if arm == "FIXED":
        return ArmConfig("FIXED", "1111", evolve=False, adaptive=True, note="tuned static policy, runtime adaptation")
    if arm == "NOEVO":
        return ArmConfig("NOEVO", "1111", evolve=False, note="H0 without evolution")
    if arm == "TYPED":
        return ArmConfig("TYPED", "1111", evolve=True, typed=True)
    if arm == "FREE":
        return ArmConfig("FREE", "1111", evolve=True, checked=False, note="free-text LLM edits, conventional checks")
    if len(arm) == 4 and set(arm) <= {"0", "1"}:
        return ArmConfig(arm, arm, evolve=True)
    raise ValueError(arm)


class Trajectory:
    def __init__(self, env: EpisodeEnv, arm: ArmConfig, initial: HarnessArtifact, provider: Provider,
                 proposer, schedule: Schedule, out_dir: Path, *, seed: int = 0, host: HostPolicy | None = None,
                 editor=None, condition: str = "S0", lib: RuleLibrary | None = None, smoke_test=None):
        self.env, self.arm, self.provider, self.proposer = env, arm, provider, proposer
        self.schedule, self.out, self.seed = schedule, Path(out_dir), seed
        self.host = host or HostPolicy()
        self.editor = editor
        self.condition = condition
        self.lib = lib or RuleLibrary(RULES_DIR)
        self.smoke_test = smoke_test
        self.artifact = HarnessArtifact(arm.mask, dict(initial.files), initial.version) \
            if initial.mask == arm.mask else HarnessArtifact.from_model(initial.build(), arm.mask, initial.version)
        self.memory = MemoryState()
        self.log = EventLog(self.out / "events.jsonl")
        self.cases: list[ReplayCase] = []
        self.history: list[dict] = []
        self.public: list[dict] = []      # archived visible evaluations (epoch, passed, failing)
        self.versions: list[dict] = []
        self.costs = {"programmer": {"llm_calls": 0, "tokens": 0, "test_runs": 0, "tool_calls": 0, "seconds": 0.0},
                      "evolution": {"llm_calls": 0, "tokens": 0, "test_runs": 0, "proposal_tokens": 0,
                                    "check_seconds": 0.0, "replay_seconds": 0.0, "candidates": 0,
                                    "rejected_static": 0, "rejected_conventional": 0, "rejected_empirical": 0,
                                    "precondition_failures": 0, "accepted": 0, "opportunities": 0, "migrations": 0}}

    # ------------------------------------------------------------------
    def _write_memory(self, ev: Evaluation, epoch: int, model: HarnessModel, contract: EnvContract):
        report = {"passed": [t for t, o in ev.outcomes.items() if o == "passed"], "failing": ev.failing}
        for ms in model.all("MemoryStore"):
            if "epoch_end" not in (ms.attrs.get("writeOn") or []):
                continue
            if ms.attrs.get("schemaVersion", 1) != contract.report_version and not self.arm.adaptive:
                self.memory.incompatible_writes += 1
                self.log.emit("memory_write_rejected", epoch=epoch, store=ms.attrs["name"],
                              declared=ms.attrs.get("schemaVersion"), public=contract.report_version)
                continue
            st = self.memory.stores.get(ms.attrs["name"])
            if st and st["schema_version"] != ms.attrs.get("schemaVersion", 1) and not self.arm.adaptive:
                self.memory.incompatible_writes += 1
                continue
            self.memory.write_report(ms.attrs["name"], ms.attrs.get("schemaVersion", 1), ms.attrs["keyField"],
                                     report, epoch, ms.attrs.get("retention", 100))

    def _seed_new_stores(self, mem: MemoryState, model: HarnessModel, before_epoch: int) -> list[str]:
        """Seed stores that the policy declares but memory lacks, from archived *visible*
        public reports only (identical for every arm and representation)."""
        seeded = []
        for ms in model.all("MemoryStore"):
            name = ms.attrs["name"]
            if name in mem.stores:
                continue
            mem.ensure(name, ms.attrs.get("schemaVersion", 1))
            for rec in self.public:
                if rec["epoch"] < before_epoch:
                    mem.write_report(name, ms.attrs.get("schemaVersion", 1), ms.attrs["keyField"],
                                     {"passed": rec["passed"], "failing": rec["failing"]}, rec["epoch"],
                                     ms.attrs.get("retention", 100))
            seeded.append(name)
        return seeded

    def _run_programmer(self, model, requirement, ev, contract, epoch, ws_snapdir, memory=None, workspace=None,
                        seed_offset=0):
        it = Interpreter(model, self.provider, self.env.tests, workspace or self.env.workspace,
                         memory if memory is not None else self.memory, contract, self.host,
                         seed=self.seed + seed_offset, epoch=epoch, snapshot_dir=ws_snapdir,
                         adaptive=self.arm.adaptive)
        res = it.run(requirement, ev.failing, ev.messages, [t for t, o in ev.outcomes.items() if o == "passed"])
        return res, it

    # ------------------------------------------------------------------
    def run(self) -> dict:
        t0 = time.perf_counter()
        work = self.out / "workspace"
        self.env.reset(work)
        self.log.emit("trajectory_start", task=self.env.task_id, arm=self.arm.to_json(), seed=self.seed,
                      condition=self.condition, schedule=self.schedule.to_json(), host=self.host.to_json(),
                      policy=self.artifact.digest)
        ev = self.env.evaluate()
        # upstream: target_pass = init_pass + |target_passed - current_passed|
        init_pass, target_pass = ev.passed_count, ev.passed_count + len(ev.failing)
        outcomes_seq = [ev.outcomes]
        seq: list[int] = []
        model0 = self.artifact.build()
        self.public.append({"epoch": 0, "passed": [t for t, o in ev.outcomes.items() if o == "passed"],
                            "failing": list(ev.failing)})
        self._write_memory(ev, 0, model0, self.env.contract(1))
        self.log.emit("iteration", epoch=0, passed=ev.passed_count, failing=ev.failing,
                      repo=self._repo_digest(), policy=self.artifact.digest, memory=self.memory.digest())
        self.versions.append({"version": self.artifact.version, "digest": self.artifact.digest, "epoch": 0})
        self.artifact.write(self.out / "harness" / f"v{self.artifact.version}")
        prev_contract = None
        for epoch in range(1, self.schedule.horizon + 1):
            if not ev.failing:
                self.log.emit("early_completion", epoch=epoch - 1)
                break
            contract = self.env.contract(epoch)
            if prev_contract is not None and contract.to_json() != prev_contract.to_json():
                self.log.emit("contract_change", epoch=epoch, contract=contract.to_json())
            prev_contract = contract
            requirement = self.env.architect(ev, epoch)
            snap = self.out / "snapshots" / f"e{epoch}"
            self.env.workspace.snapshot("before", snap)
            case = ReplayCase(epoch, snap / "before", requirement, ev, self.memory.snapshot())
            try:
                model = self.artifact.build()
                res, it = self._run_programmer(model, requirement, ev, contract, epoch, snap)
            except Exception as e:  # a broken (unchecked) harness is a treatment outcome
                res, it = None, None
                self.log.emit("programmer_crash", epoch=epoch, error=repr(e)[:500])
            ev_after = self.env.evaluate()
            lost = sorted(t for t in self.env.target_ids
                          if ev.outcomes.get(t) == "passed" and ev_after.outcomes.get(t) != "passed")
            rec = {"epoch": epoch, "passed": ev_after.passed_count, "failing": ev_after.failing, "lost": lost,
                   "requirement": requirement, "contract": contract.name, "policy": self.artifact.digest,
                   "repo": self._repo_digest(), "outcome": res.outcome if res else "crash",
                   "reason": res.reason if res else "crash", "ledger": res.ledger if res else {},
                   "stale_reads": self.memory.stale_reads, "blocked": res.blocked if res else [],
                   "trace": res.trace if res else [], "llm": it.llm_log if it else [],
                   "exhausted": res.exhausted if res else None, "deadlock": res.deadlock if res else False,
                   "gate_violations": res.gate_violations if res else 0}
            if res:
                for k in ("llm_calls", "tokens", "test_runs", "tool_calls"):
                    self.costs["programmer"][k] += res.ledger.get(k, 0)
                self.costs["programmer"]["seconds"] += res.seconds
            self.history.append(rec)
            self.log.emit("iteration", **{k: v for k, v in rec.items() if k not in ("trace",)},
                          memory=self.memory.digest())
            self.log.emit("trace", epoch=epoch, trace=rec["trace"])
            seq.append(ev_after.passed_count)
            self.public.append({"epoch": epoch, "passed": [t for t, o in ev_after.outcomes.items() if o == "passed"],
                                "failing": list(ev_after.failing)})
            outcomes_seq.append(ev_after.outcomes)
            self._write_memory(ev_after, epoch, model if res else self.artifact.build(), contract)
            self.cases.append(case)
            ev = ev_after
            if not ev.failing:
                self.log.emit("early_completion", epoch=epoch)
                break
            if self.arm.evolve and epoch in self.schedule.boundaries and epoch < self.schedule.horizon:
                self._boundary(epoch, self.env.contract(epoch + 1))
        q = running_quality(init_pass, target_pass, seq)
        met = metrics_func(init_pass, target_pass, seq, self.schedule.horizon)
        res_epoch = next((i for i, p in enumerate(seq, 1) if p >= target_pass), None)
        summary = {
            "task": self.env.task_id, "arm": self.arm.arm, "mask": self.arm.mask, "seed": self.seed,
            "condition": self.condition, "init_pass": init_pass, "target_pass": target_pass, "sequence": seq,
            "metrics": met, "per_test": per_test_regressions(outcomes_seq), "running_quality": q,
            "ttq_epoch": time_to_quality(q, 0.5, 2, res_epoch), "resolved_epoch": res_epoch,
            "hidden": self.env.hidden_evaluate(), "versions": self.versions, "costs": self.costs,
            "stale_reads": self.memory.stale_reads, "incompatible_writes": self.memory.incompatible_writes,
            "lost_facts": self.memory.lost_facts, "seconds": time.perf_counter() - t0,
            "terminal": "complete",
        }
        self.log.emit("trajectory_end", **{k: v for k, v in summary.items() if k != "running_quality"})
        (self.out / "summary.json").write_text(json.dumps(summary, indent=2, default=str))
        return summary

    def _repo_digest(self) -> str:
        h = hashlib.sha256()
        root = self.env.workspace.root
        for p in sorted(root.rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts and "tests" not in p.relative_to(root).parts[:1]:
                h.update(str(p.relative_to(root)).encode())
                h.update(p.read_bytes())
        return h.hexdigest()[:16]

    # ------------------------------------------------------------------
    def evidence(self, contract: EnvContract) -> dict:
        """Equivalent, visible-only evidence for every arm (no hidden data)."""
        win = self.history[-self.schedule.replay_pool:]
        ev = {"regressions": sum(len(r["lost"]) for r in win),
              "lost_ids": sorted({t for r in win for t in r["lost"]}),
              "stale_reads": self.memory.stale_reads, "incompatible_writes": self.memory.incompatible_writes,
              "exhausted": sum(1 for r in win if r["exhausted"]),
              "deadlocks": sum(1 for r in win if r["deadlock"]),
              "invalid_outputs": sum(1 for r in win for t in r["trace"] if t["event"] == "invalid_output"),
              "adapter_unavailable": sum(1 for r in win for t in r["trace"] if t["detail"].get("adapter_unavailable")),
              "apply_failures": sum(1 for r in win for t in r["trace"]
                                    if t["detail"].get("op") == "apply_patch" and t["event"] != "ok"),
              "broken_builds": sum(1 for r in win if any(
                  t["detail"].get("op") in ("run_targeted", "regression_check") and t["event"] in ("error", "collection_error")
                  for t in r["trace"]) or (r["passed"] == 0 and r["lost"])),
              "applied_but_failing": sum(1 for r in win if any(
                  t["detail"].get("op") == "apply_patch" and t["event"] == "ok" for t in r["trace"]) and any(
                  t["detail"].get("op") == "run_targeted" and t["event"] == "fail" for t in r["trace"])),
              "localize_starved": sum(1 for r in win for t in r["trace"]
                                      if t["state"].endswith("Localize") and
                                      (t["event"] == "invalid_output" or "files" in (t["detail"].get("displaced") or [])
                                       or "files" in (t["detail"].get("truncated") or []))),
              "patch_code_displaced": sum(1 for r in win for t in r["trace"]
                                          if t["detail"].get("op") == "write_patch" and
                                          ("code" in (t["detail"].get("displaced") or []) or "code" in (t["detail"].get("truncated") or []))),
              "displaced": sum(1 for r in win for t in r["trace"] if t["detail"].get("displaced")),
              "contract_docs": contract.docs, "contract_changed": bool(contract.docs) and contract.name != "S0",
              "epochs": [r["epoch"] for r in win]}
        return ev

    def realize(self, intent: dict) -> tuple[HarnessArtifact | None, dict]:
        """Representation-specific implementation of an intent (oracle or LLM editor)."""
        if self.editor is not None:
            return self.editor.realize(intent, self.artifact, self.arm)
        info = {"intent": intent["id"]}
        base = self.artifact.build()
        res = apply_steps(base, self.lib, intent["steps"])
        if not res.ok:
            info.update(error=res.error, kind="precondition")
            return None, info
        target = res.model
        target.harness.attrs["version"] = self.artifact.version + 1
        info["migrations"] = res.migrations
        if self.arm.typed:
            ops = graph_diff(base, target)
            info["typed_ops"] = len(ops)
            try:
                target = apply_typed_ops(base, ops)
            except EditError as e:
                info.update(error=str(e), kind="edit")
                return None, info
            info["representation"] = "typed_ops"
        else:
            info["representation"] = {v: ("m2m" if self.arm.mask[VIEW_BIT[v]] == "1" else "text") for v in VIEWS}
            info["rule_applications"] = [a.rule for a in res.applications]
        art = HarnessArtifact.from_model(target, self.arm.mask, self.artifact.version + 1, self.artifact.digest)
        return art, info

    def check(self, cand: HarnessArtifact, contract: EnvContract) -> tuple[bool, dict]:
        t0 = time.perf_counter()
        out = {"conventional": [], "static": None, "smoke": None}
        errs = cand.dsl_check() + cand.conventional_check()
        out["conventional"] = errs
        if errs:
            self.costs["evolution"]["rejected_conventional"] += 1
            self.costs["evolution"]["check_seconds"] += time.perf_counter() - t0
            return False, out
        try:
            m = cand.build()
        except Exception as e:
            out["conventional"].append(f"build: {e}")
            self.costs["evolution"]["rejected_conventional"] += 1
            return False, out
        if self.arm.checked and (self.arm.mask != "0000" or self.arm.typed):
            rep = Verifier(contract, self.host).verify(m, "1111" if self.arm.typed else self.arm.mask)
            out["static"] = {"verdict": rep.verdict, "errors": [d.to_json() for d in rep.errors()][:10],
                             "not_applicable": rep.not_applicable, "seconds": rep.seconds,
                             "witness": next((r.witness for r in rep.results if r.witness), None)}
            if not rep.ok:
                self.costs["evolution"]["rejected_static"] += 1
                self.costs["evolution"]["check_seconds"] += time.perf_counter() - t0
                return False, out
        if self.smoke_test is not None and self.arm.mask != "1111":
            ok, detail = self.smoke_test(m)
            out["smoke"] = detail
            if not ok:
                self.costs["evolution"]["rejected_conventional"] += 1
                self.costs["evolution"]["check_seconds"] += time.perf_counter() - t0
                return False, out
        self.costs["evolution"]["check_seconds"] += time.perf_counter() - t0
        return True, out

    def replay(self, art: HarnessArtifact, contract: EnvContract, migrations: list[dict]) -> dict:
        """Visible replay utility on the pooled public cases with identical seeds."""
        t0 = time.perf_counter()
        pool = self.cases[-self.schedule.replay_pool:]
        utils, cost = [], {"llm_calls": 0, "test_runs": 0, "tokens": 0}
        try:
            model = art.build()
        except Exception as e:
            return {"utility": 0.0, "cases": [], "error": repr(e), "cost": cost}
        details = []
        for c in pool:
            scratch = self.out / "replay" / f"{art.digest[:8]}_e{c.epoch}"
            if scratch.exists():
                shutil.rmtree(scratch)
            shutil.copytree(c.snapshot, scratch / "repo")
            from ..runtime.tools import Workspace
            ws = Workspace(scratch / "repo")
            mem = c.memory.snapshot()
            for mg in migrations:
                mem.migrate(mg)
            self._seed_new_stores(mem, model, before_epoch=c.epoch)
            try:
                res, it = self._run_programmer(model, c.requirement, c.ev_before, contract, c.epoch,
                                               scratch / "snap", memory=mem, workspace=ws)
            except Exception as e:
                details.append({"epoch": c.epoch, "utility": 0.0, "error": repr(e)[:200]}); utils.append(0.0)
                continue
            # evaluate in a fresh protected copy
            shutil.rmtree(ws.root / "tests", ignore_errors=True)
            shutil.copytree(self.env.protected, ws.root / "tests")
            run = self.env.tests.run(ws.root, None, 120)
            required = [t for t in c.ev_before.failing if t in c.requirement]
            met = [t for t in required if run.outcomes.get(t) == "passed"]
            lost = [t for t, o in c.ev_before.outcomes.items() if o == "passed" and run.outcomes.get(t) != "passed"]
            u = (len(met) / len(required) if required else 0.0) if not lost and not res.blocked else 0.0
            utils.append(u)
            for k in cost:
                cost[k] += res.ledger.get(k, 0)
            details.append({"epoch": c.epoch, "utility": u, "required": len(required), "met": len(met),
                            "lost": lost, "outcome": res.outcome, "reason": res.reason})
            shutil.rmtree(scratch, ignore_errors=True)
        self.costs["evolution"]["replay_seconds"] += time.perf_counter() - t0
        for k in ("llm_calls", "test_runs", "tokens"):
            self.costs["evolution"][k] += cost[k]
        return {"utility": sum(utils) / len(utils) if utils else None, "cases": details, "cost": cost}

    def _boundary(self, epoch: int, contract: EnvContract):
        self.costs["evolution"]["opportunities"] += 1
        evid = self.evidence(contract)
        if self.editor is not None and hasattr(self.editor, "contract_name"):
            self.editor.contract_name = contract.name
        intents = self.proposer.propose(evid, self.artifact.build(), self.schedule.proposals_per_boundary,
                                        boundary=epoch)
        self.log.emit("boundary", epoch=epoch, evidence=evid, intents=[i["id"] for i in intents])
        if not self.cases:
            self.log.emit("empty_replay_pool", epoch=epoch); return
        inc = self.replay(self.artifact, contract, [])
        best, best_u, best_cost, best_info = None, inc["utility"] if inc["utility"] is not None else -1, \
            inc["cost"]["llm_calls"] + inc["cost"]["test_runs"], None
        self.log.emit("replay", epoch=epoch, candidate="incumbent", result=inc)
        if self.arm.checked and (self.arm.mask != "0000" or self.arm.typed):
            # checked arms can detect that the incumbent itself violates mandatory checks under the
            # current public contract; such an incumbent is ineligible when a valid candidate exists
            rep = Verifier(contract, self.host).verify(self.artifact.build(), "1111" if self.arm.typed else self.arm.mask)
            if not rep.ok:
                best_u = -1
                self.log.emit("incumbent_invalid", epoch=epoch, errors=[d.message for d in rep.errors()][:5])
        for intent in intents:
            self.costs["evolution"]["candidates"] += 1
            cand, info = self.realize(intent)
            self.costs["evolution"]["proposal_tokens"] += info.get("tokens", 0)
            if cand is None:
                self.costs["evolution"]["precondition_failures"] += 1
                self.log.emit("proposal", epoch=epoch, intent=intent["id"], status="realization_failed", info=info)
                continue
            ok, chk = self.check(cand, contract)
            if not ok:
                self.log.emit("proposal", epoch=epoch, intent=intent["id"], status="rejected_check", info=info,
                              check=chk, candidate=cand.digest)
                continue
            r = self.replay(cand, contract, info.get("migrations", []))
            self.log.emit("replay", epoch=epoch, candidate=cand.digest, intent=intent["id"], result=r)
            u = r["utility"] if r["utility"] is not None else -1
            cst = r["cost"]["llm_calls"] + r["cost"]["test_runs"]
            if u > best_u or (u == best_u and best is not None and cst < best_cost):
                best, best_u, best_cost, best_info = cand, u, cst, {"intent": intent["id"], **info}
            else:
                self.costs["evolution"]["rejected_empirical"] += 1
                self.log.emit("proposal", epoch=epoch, intent=intent["id"], status="rejected_empirical",
                              utility=u, incumbent=inc["utility"], candidate=cand.digest)
        if best is None:
            self.log.emit("retain_incumbent", epoch=epoch, policy=self.artifact.digest)
            return
        # atomic commit of policy + compatible memory
        mem_before = self.memory.snapshot()
        try:
            for mg in best_info.get("migrations", []):
                self.log.emit("migration", epoch=epoch, **self.memory.migrate(mg))
                self.costs["evolution"]["migrations"] += 1
            seeded = self._seed_new_stores(self.memory, best.build(), before_epoch=epoch + 1)
            if seeded:
                self.log.emit("memory_seeded", epoch=epoch, stores=seeded)
            parent = self.artifact
            self.artifact = best
            best.meta = {"intent": best_info["intent"], "epoch": epoch}
            best.write(self.out / "harness" / f"v{best.version}")
            self.versions.append({"version": best.version, "digest": best.digest, "epoch": epoch,
                                  "parent": parent.digest, "intent": best_info["intent"]})
            self.costs["evolution"]["accepted"] += 1
            self.log.emit("commit", epoch=epoch, parent=parent.digest, child=best.digest,
                          intent=best_info["intent"], utility=best_u, incumbent_utility=inc["utility"],
                          info={k: v for k, v in best_info.items() if k != "migrations"})
        except Exception as e:  # rollback both policy and memory
            self.memory = mem_before
            self.log.emit("rollback", epoch=epoch, error=repr(e))

    def rollback_to(self, version: int) -> None:
        """Restore a prior harness version (memory compatibility is re-checked by the caller)."""
        d = self.out / "harness" / f"v{version}"
        self.artifact = HarnessArtifact.read(d)
        self.log.emit("rollback", to_version=version, policy=self.artifact.digest)
