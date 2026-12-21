"""`mdahe audit`: validate event logs, summaries and absence of credential-like strings in artefacts."""
from __future__ import annotations

import json
import re

from ..paths import ARTIFACTS_DIR
from ..records.events import validate_log

_SECRET = re.compile(r"(?i)(apikey|api_key|x-els-apikey)\s*[=:]\s*['\"]?[A-Za-z0-9]{12,}")


def audit_all() -> dict:
    logs = sorted(ARTIFACTS_DIR.rglob("events.jsonl"))
    bad_logs = {str(p.relative_to(ARTIFACTS_DIR)): e[:3] for p in logs if (e := validate_log(p))}
    incomplete = [str(p.parent.relative_to(ARTIFACTS_DIR)) for p in logs if not (p.parent / "summary.json").exists()]
    leaks = [str(p.relative_to(ARTIFACTS_DIR)) for p in ARTIFACTS_DIR.rglob("*")
             if p.is_file() and p.suffix in {".json", ".jsonl", ".log", ".yaml", ".txt"} and p.stat().st_size < 50_000_000
             and _SECRET.search(p.read_text(errors="ignore"))]
    return {"ok": not bad_logs and not leaks, "logs": len(logs), "invalid_logs": bad_logs,
            "incomplete_trajectories": incomplete, "credential_like_strings": leaks}
