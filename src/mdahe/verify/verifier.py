"""Verifier driver: full and incremental validation with an auditable cache.

Cache key of a check verdict = H(check name, verifier version, verifier code
hash, constraint-file hash, environment contract (if env-dependent), host
policy, projection of the model onto the check's read classes).  Any change
to code, constraints, bindings or the relevant part of the model therefore
invalidates the cached verdict.  Incremental validation re-runs a check only
if its key changed; :func:`audit_incremental` compares against full
validation and falls back (and records the counterexample) on disagreement.
"""
from __future__ import annotations

import hashlib
import inspect
import json
import time
from dataclasses import dataclass, field

from ..metamodel.model import HarnessModel
from ..paths import METAMODEL_DIR
from ..runtime.contracts import REPORT_V1, EnvContract, HostPolicy
from . import checks as C


def _code_hash() -> str:
    src = inspect.getsource(C) + inspect.getsource(__import__("mdahe.runtime.contracts", fromlist=["x"]))
    return hashlib.sha256(src.encode()).hexdigest()[:16]


def _constraints_hash() -> str:
    return hashlib.sha256((METAMODEL_DIR / "constraints" / "harness.ocl").read_bytes()).hexdigest()[:16]


@dataclass
class Report:
    mask: str
    results: list[C.CheckResult]
    seconds: float
    model_digest: str
    mode: str = "full"
    not_applicable: list[str] = field(default_factory=list)

    @property
    def verdict(self) -> str:
        vs = [r.verdict for r in self.results]
        if C.FAIL in vs:
            return C.FAIL
        if C.UNKNOWN in vs:
            return C.UNKNOWN   # fail closed for mandatory checks: callers treat UNKNOWN as reject
        return C.PASS

    @property
    def ok(self) -> bool:
        return self.verdict == C.PASS

    def errors(self) -> list:
        return [d for r in self.results for d in r.diagnostics if d.severity == "error"]

    def to_json(self) -> dict:
        return {"mask": self.mask, "verdict": self.verdict, "mode": self.mode, "seconds": round(self.seconds, 6),
                "model_digest": self.model_digest, "not_applicable": self.not_applicable,
                "results": [r.to_json() for r in self.results]}


class Verifier:
    def __init__(self, env: EnvContract = REPORT_V1, host: HostPolicy | None = None, max_states: int = 200_000):
        self.env, self.host = env, host or HostPolicy()
        self.max_states = max_states
        self.cache: dict[str, C.CheckResult] = {}
        self._code, self._cons = _code_hash(), _constraints_hash()
        self.stats = {"hits": 0, "misses": 0, "disagreements": 0}
        self.counterexamples: list[dict] = []

    def key(self, spec: C.CheckSpec, m: HarnessModel) -> str:
        parts = [spec.name, C.VERIFIER_VERSION, self._code, self._cons,
                 json.dumps(self.host.to_json(), sort_keys=True),
                 json.dumps(self.env.to_json(), sort_keys=True) if spec.env_dependent else "-",
                 C.projection_digest(m, spec.reads)]
        return hashlib.sha256("|".join(parts).encode()).hexdigest()

    def _ctx(self, m):
        return C.Ctx(m, self.env, self.host, self.max_states)

    def verify(self, m: HarnessModel, mask: str = "1111", *, incremental: bool = False,
               only: list[str] | None = None) -> Report:
        t0 = time.perf_counter()
        results, na = [], []
        ctx = self._ctx(m)
        for spec in C.CHECKS:
            if only and spec.name not in only:
                continue
            if not C.applicable(spec, mask):
                na.append(spec.name)
                continue
            k = self.key(spec, m)
            if incremental and k in self.cache:
                r = self.cache[k]
                self.stats["hits"] += 1
                r = C.CheckResult(r.check, r.verdict, r.diagnostics, r.witness, r.reason, 0.0, r.states_explored, True)
            else:
                r = C.run_check(spec, ctx)
                self.stats["misses"] += 1
                self.cache[k] = r
            results.append(r)
            # conformance failure makes downstream analyses unreliable -> stop early
            if spec.name == "conformance" and r.verdict == C.FAIL:
                break
        return Report(mask, results, time.perf_counter() - t0, m.digest(),
                      "incremental" if incremental else "full", na)

    def audit_incremental(self, m: HarnessModel, mask: str = "1111") -> tuple[Report, Report, bool]:
        inc = self.verify(m, mask, incremental=True)
        full = Verifier(self.env, self.host, self.max_states).verify(m, mask)
        agree = [(r.check, r.verdict) for r in inc.results] == [(r.check, r.verdict) for r in full.results]
        if not agree:
            self.stats["disagreements"] += 1
            self.counterexamples.append({"model": m.digest(), "incremental": inc.to_json(), "full": full.to_json()})
            # invalidate and fall back
            self.cache.clear()
            return full, full, False
        return inc, full, True
