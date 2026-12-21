"""`mdahe benchmark inventory|prepare|parity`."""
from __future__ import annotations

import json
from pathlib import Path

from ..paths import DATA_DIR, REPO
from . import swe_ci as S

WORK = REPO / "work" / "swe-ci"


def inventory(split: str = "default") -> dict:
    sizes = json.loads((DATA_DIR / "file_sizes.json").read_text()) if (DATA_DIR / "file_sizes.json").exists() else {}
    rows = []
    for m in S.read_metadata(split):
        t = m["task_id"]
        par = WORK / t / "parity.json"
        rows.append({"task_id": t, "repo": m["repo_name"], "test_gap": int(m["test_gap"]),
                     "image_mb": round(sizes.get(f"data/{t}/image.tar.gz", 0) / 1e6),
                     "downloaded": (DATA_DIR / "data" / t / "image.tar.gz").exists(),
                     "parity": json.loads(par.read_text())["parity"] if par.exists() else None})
    return {"split": split, "tasks": len(rows), "downloaded": sum(r["downloaded"] for r in rows),
            "parity_checked": sum(r["parity"] is not None for r in rows),
            "parity_exact": sum(r["parity"] is True for r in rows), "rows": rows}


def prepare_one(task_id: str, download: bool = False) -> dict:
    metas = {m["task_id"]: m for m in S.read_metadata("full")}
    metas.update({m["task_id"]: m for m in S.read_metadata("default")})
    meta = metas[task_id]
    td = DATA_DIR / "data" / task_id
    if not (td / "image.tar.gz").exists():
        if not download:
            return {"task_id": task_id, "status": "BLOCKED", "resume": f"mdahe benchmark prepare --download --tasks {task_id}"}
        S.download_task(task_id)
    if S.sha256_file(td / "image.tar.gz") != meta["image_sha"] or S.sha256_file(td / "code.zip") != meta["code_sha"]:
        return {"task_id": task_id, "status": "FAILED", "reason": "sha256 mismatch"}
    dirs = S.prepare_task_dirs(meta, td, WORK / task_id)
    info = S.build_rebuild_image(task_id, td, dirs["current"], WORK / task_id / "build.log")
    if (WORK / task_id / "parity.json").exists():
        return {"task_id": task_id, "status": "prepared", "image": info, **json.loads((WORK / task_id / "parity.json").read_text())}
    res = S.parity(meta, S.DockerPytestBackend(info["tag"]), dirs, WORK / task_id)
    return {"task_id": task_id, "status": "prepared", "image": info, **res}


def prepare(config: str, tasks=None, download: bool = False) -> list[dict]:
    import yaml
    cfg = yaml.safe_load(Path(config).read_text())
    tasks = tasks or [t for t in cfg["profiles"]["smoke"]["tasks"]]
    out = []
    for t in tasks:
        try:
            out.append(prepare_one(t, download))
        except Exception as e:   # record and continue: failures are observations
            out.append({"task_id": t, "status": "FAILED", "reason": repr(e)[:500]})
    return out


def parity_all(tasks=None) -> list[dict]:
    res = []
    for p in sorted(WORK.glob("*/parity.json")):
        r = json.loads(p.read_text())
        if tasks and r["task_id"] not in tasks:
            continue
        res.append(r)
    return res
