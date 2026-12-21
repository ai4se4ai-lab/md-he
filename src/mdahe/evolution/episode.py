"""Episode environments: one SWE-CI-style trajectory of architect/programmer/test epochs.

The environment owns the target repository, the protected test tree, the
fixed architect and the independent evaluator.  The programmer harness only
receives the public observation (requirement + visible failure report).
"""
from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path

from ..runtime.contracts import REPORT_V1, EnvContract
from ..runtime.tools import LocalPytestBackend, TestBackend, TestRun, Workspace


@dataclass
class Evaluation:
    outcomes: dict                 # target test id -> outcome (visible target tests)
    passed_count: int
    failing: list[str]             # target-passing tests not passing now (public non-passed list)
    messages: str
    run: TestRun | None = None

    def to_json(self):
        return {"passed_count": self.passed_count, "failing": self.failing, "outcomes": self.outcomes}


class EpisodeEnv:
    task_id: str
    workspace: Workspace
    tests: TestBackend
    target_ids: list[str]

    def reset(self, workdir: Path) -> None: ...
    def evaluate(self) -> Evaluation: ...
    def architect(self, ev: Evaluation, epoch: int) -> str: ...
    def hidden_evaluate(self) -> dict | None: return None
    def contract(self, epoch: int) -> EnvContract: return REPORT_V1


class FixtureEpisode(EpisodeEnv):
    """Offline regression-memory fixture (deterministic, no network, no GPU)."""

    def __init__(self, fixture_dir: Path, python: str, shift: dict[int, EnvContract] | None = None,
                 select: int = 1):
        self.task_id = "fixture:regression-memory"
        self.src = Path(fixture_dir)
        self.python = python
        self.tests = LocalPytestBackend(python)
        self.shift = shift or {}
        self.select = select
        self.target_ids: list[str] = []

    def reset(self, workdir: Path) -> None:
        workdir = Path(workdir)
        if workdir.exists():
            shutil.rmtree(workdir)
        shutil.copytree(self.src / "repo", workdir / "repo", ignore=shutil.ignore_patterns("__pycache__"))
        self.protected = workdir / "protected_tests"
        shutil.copytree(self.src / "repo" / "tests", self.protected)
        self.hidden = self.src / "hidden"
        self.workspace = Workspace(workdir / "repo")
        self.workdir = workdir
        # all visible tests define the target (the reference passes all of them)
        self.target_ids = sorted(self._collect())

    def _collect(self) -> list[str]:
        r = self.tests.run(self.workspace.root, None, 120)
        return list(r.outcomes)

    def restore_protected(self) -> None:
        dst = self.workspace.root / "tests"
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(self.protected, dst)

    def evaluate(self) -> Evaluation:
        self.restore_protected()     # fresh protected test tree: edits to tests never count
        r = self.tests.run(self.workspace.root, None, 120)
        outcomes = {t: r.outcomes.get(t, "missing") for t in self.target_ids}
        failing = sorted(t for t, o in outcomes.items() if o != "passed")
        return Evaluation(outcomes, len(self.target_ids) - len(failing), failing, r.stderr_tail, r)

    def architect(self, ev: Evaluation, epoch: int) -> str:
        sel = ev.failing[: self.select]
        return ("Make the currently failing test(s) pass: " + ", ".join(sel) +
                ". Implement the behaviour the test checks and keep the change minimal.")

    def hidden_evaluate(self) -> dict:
        tmp = self.workdir / "hidden_eval"
        if tmp.exists():
            shutil.rmtree(tmp)
        shutil.copytree(self.workspace.root, tmp, ignore=shutil.ignore_patterns("tests", "__pycache__"))
        shutil.copytree(self.hidden, tmp / "tests")
        r = self.tests.run(tmp, None, 120)
        shutil.rmtree(tmp)
        return {"passed": len(r.passed), "total": len(r.outcomes), "outcomes": r.outcomes}

    def contract(self, epoch: int) -> EnvContract:
        cur = None
        for e in sorted(self.shift):
            if epoch >= e:
                cur = self.shift[e]
        return cur or REPORT_V1
