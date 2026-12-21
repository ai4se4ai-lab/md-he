"""Append-only, schema-validated JSONL event records."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

SCHEMA_VERSION = "1.0"
REQUIRED = {"schema", "seq", "ts", "event"}
SECRET_HINTS = ("api_key", "apikey", "authorization", "x-els-apikey", "token=")


def redact(obj):
    if isinstance(obj, dict):
        return {k: ("***" if any(h in k.lower() for h in ("api_key", "apikey", "authorization", "secret")) else redact(v))
                for k, v in obj.items()}
    if isinstance(obj, list):
        return [redact(x) for x in obj]
    if isinstance(obj, str):
        for env in ("ELSEVIER_API_KEY", "IEEE_API_KEY", "ELS_API_KEY", "IEEE_XPLORE_API_KEY"):
            v = os.environ.get(env)
            if v and v in obj:
                obj = obj.replace(v, "***")
    return obj


class EventLog:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.seq = sum(1 for _ in self.path.open()) if self.path.exists() else 0

    def emit(self, event: str, **data) -> dict:
        rec = {"schema": SCHEMA_VERSION, "seq": self.seq, "ts": time.time(), "event": event, **redact(data)}
        line = json.dumps(rec, default=str)
        with self.path.open("a") as f:
            f.write(line + "\n")
            f.flush()
            os.fsync(f.fileno())
        self.seq += 1
        return rec


def validate_log(path: str | Path) -> list[str]:
    errs, seen = [], -1
    for i, line in enumerate(Path(path).read_text().splitlines()):
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            errs.append(f"line {i}: invalid JSON"); continue
        if not REQUIRED <= set(d):
            errs.append(f"line {i}: missing {REQUIRED - set(d)}")
        if d.get("seq", -1) != seen + 1:
            errs.append(f"line {i}: sequence gap")
        seen = d.get("seq", seen)
        if any(h in line.lower() for h in SECRET_HINTS):
            errs.append(f"line {i}: possible secret")
    return errs
