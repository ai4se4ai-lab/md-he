"""`mdahe freeze`: hash and copy the protocol and configuration; never overwrite a freeze."""
from __future__ import annotations

import hashlib
import json
import shutil
import time
from pathlib import Path

from ..paths import ARTIFACTS_DIR, REPO
from . import code_hash


def freeze(config: str) -> dict:
    d = ARTIFACTS_DIR / "frozen" / time.strftime("%Y%m%dT%H%M%S")
    if d.exists():
        raise SystemExit(f"freeze exists: {d}")
    d.mkdir(parents=True)
    files = [Path(config), REPO / "docs" / "protocol.md", REPO / "docs" / "deviations.md"]
    man = {"code_hash": code_hash(), "files": {}}
    for f in files:
        shutil.copy2(f, d / f.name)
        man["files"][f.name] = hashlib.sha256(f.read_bytes()).hexdigest()
    (d / "freeze.json").write_text(json.dumps(man, indent=2))
    return {"frozen": str(d), **man}
