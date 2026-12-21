"""Runtime state s = (control, typed values, memory contents, remaining resources, environment, trace).

Memory contents and the ledger are separate from the harness H: persisting a
measurement changes memory contents only; changing retention, selection or
write rules creates a new H' (see docs/formal/semantics.md, Sec. 4).
"""
from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass, field


class Exhausted(Exception):
    def __init__(self, resource: str, limit_kind: str):
        self.resource, self.limit_kind = resource, limit_kind
        super().__init__(f"{resource} exhausted ({limit_kind})")


@dataclass
class Ledger:
    """Resource counters.  Model budget (B in H) and host ceilings are enforced
    independently: the host check never consults the editable model."""
    model_limits: dict
    host_limits: dict
    reserved_tests: int = 0
    used: dict = field(default_factory=lambda: {"llm_calls": 0, "tokens": 0, "tool_calls": 0, "test_runs": 0,
                                                "validation_test_runs": 0})
    events: list = field(default_factory=list)

    def remaining(self, k: str) -> int:
        return min(self.model_limits.get(k, 10**12), self.host_limits.get(k, 10**12)) - self.used[k]

    def charge(self, k: str, n: int = 1, *, phase: str = "", validation: bool = False) -> None:
        if n < 0:
            raise ValueError("negative debit")
        host_left = self.host_limits.get(k, 10**12) - self.used[k]
        if n > host_left:
            raise Exhausted(k, "host")
        model_left = self.model_limits.get(k, 10**12) - self.used[k]
        if k == "test_runs" and not validation:
            model_left -= max(0, self.reserved_tests - self.used["validation_test_runs"])
        if n > model_left:
            raise Exhausted(k, "model")
        self.used[k] += n
        if k == "test_runs" and validation:
            self.used["validation_test_runs"] += n
        self.events.append({"kind": k, "n": n, "phase": phase})

    def add_tokens(self, n: int) -> None:
        """Tokens are measured after the call; exceeding the cap triggers exhaustion
        at the next charge point (documented over-run of at most one call)."""
        self.used["tokens"] += max(0, n)


@dataclass
class MemoryState:
    """Contents of all memory stores (keyed by store name)."""
    stores: dict = field(default_factory=dict)
    stale_reads: int = 0
    lost_facts: int = 0
    incompatible_writes: int = 0

    def snapshot(self) -> "MemoryState":
        return copy.deepcopy(self)

    def digest(self) -> str:
        return hashlib.sha256(json.dumps(self.stores, sort_keys=True).encode()).hexdigest()

    def ensure(self, name: str, schema_version: int) -> dict:
        return self.stores.setdefault(name, {"schema_version": schema_version, "records": {}})

    def write_report(self, name: str, schema_version: int, key_field: str, report: dict, epoch: int,
                     retention: int, dedup: bool = True) -> int:
        st = self.ensure(name, schema_version)
        n = 0
        for tid in report.get("passed", []):
            st["records"][tid] = {key_field: tid, "status": "passed", "epoch": epoch, "ever_passed": True,
                                  "schema_version": schema_version, "provenance": "public_report"}
            n += 1
        for tid in report.get("failing", []):
            prev = st["records"].get(tid, {})
            st["records"][tid] = {key_field: tid, "status": "failed", "epoch": epoch,
                                  "ever_passed": bool(prev.get("ever_passed")),
                                  "schema_version": schema_version, "provenance": "public_report"}
            n += 1
        if len(st["records"]) > retention:
            keep = sorted(st["records"].items(), key=lambda kv: (-kv[1]["epoch"], kv[0]))[:retention]
            st["records"] = dict(keep)
        return n

    def read(self, name: str, fld: str, expected_version: int, current_failing: list[str],
             adaptive: bool = False) -> list | dict:
        st = self.stores.get(name)
        if not st:
            return []
        if st["schema_version"] != expected_version and not adaptive:
            self.stale_reads += 1
            return []        # incompatible records are never returned
        recs = st["records"]
        if fld == "ids":
            return sorted(k for k, r in recs.items() if r.get("ever_passed"))
        if fld == "newly_lost":
            cur = set(current_failing)
            return sorted(k for k, r in recs.items() if r.get("ever_passed") and k in cur)
        if fld == "records":
            return recs
        return []

    def migrate(self, op: dict, expiry_epoch: int | None = None) -> dict:
        """Apply a declared migration atomically; returns a summary."""
        name = op.get("store")
        kind = op.get("op")
        st = self.stores.get(name)
        if kind == "create":
            return {"op": "create", "store": name}
        if st is None:
            return {"op": kind, "store": name, "records": 0}
        before = len(st["records"])
        if kind == "migrate_schema":
            st["schema_version"] = int(op["version"])
            for r in st["records"].values():
                r["schema_version"] = int(op["version"])
                if op.get("rename_from") and op["rename_from"] in r:
                    r[op["rename_to"]] = r.pop(op["rename_from"])
        elif kind == "retain":
            ret = int(op["retention"])
            if len(st["records"]) > ret:
                keep = sorted(st["records"].items(), key=lambda kv: (-kv[1]["epoch"], kv[0]))[:ret]
                st["records"] = dict(keep)
        elif kind == "rescope":
            st["scope"] = op["scope"]
        after = len(st["records"])
        self.lost_facts += max(0, before - after) if kind == "migrate_schema" else 0
        return {"op": kind, "store": name, "before": before, "after": after}

    def clear_epoch_scoped(self, epoch_scoped: list[str]) -> None:
        for n in epoch_scoped:
            if n in self.stores:
                self.stores[n]["records"] = {}


@dataclass
class TraceEvent:
    step: int
    state: str
    event: str
    capability: str | None = None
    detail: dict = field(default_factory=dict)

    def to_json(self):
        return {"step": self.step, "state": self.state, "event": self.event, "capability": self.capability,
                "detail": self.detail}
