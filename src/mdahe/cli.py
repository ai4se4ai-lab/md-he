"""Command-line interface: ``python -m mdahe <command>``.

Every command writes immutable records under artifacts/ and never overwrites a
previous run directory (a run id collision is an error).
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

from .paths import ARTIFACTS_DIR, DATA_DIR, EXPERIMENTS_DIR, FIXTURES_DIR, METAMODEL_DIR, REPO, RULES_DIR, UPSTREAM_DIR


def _now() -> str:
    return time.strftime("%Y%m%dT%H%M%S")


def _new_run_dir(kind: str, tag: str) -> Path:
    d = ARTIFACTS_DIR / "runs" / f"{_now()}_{kind}_{tag}"
    if d.exists():
        raise SystemExit(f"run directory exists (refusing to overwrite): {d}")
    d.mkdir(parents=True)
    return d


# ---------------------------------------------------------------------------
def cmd_doctor(a) -> int:
    info = {"python": sys.version.split()[0], "platform": platform.platform(), "machine": platform.machine(),
            "repo": str(REPO)}
    def run(cmd):
        try:
            return subprocess.run(cmd, capture_output=True, text=True, timeout=30).stdout.strip()
        except Exception as e:
            return f"unavailable ({e.__class__.__name__})"
    info["docker"] = run(["docker", "version", "--format", "{{.Server.Version}}/{{.Server.Arch}}"])
    info["gpu"] = run(["nvidia-smi", "--query-gpu=name,driver_version", "--format=csv,noheader"])
    info["slurm"] = shutil.which("sbatch") or "not found"
    info["apptainer"] = shutil.which("apptainer") or "not found"
    info["ollama_models"] = []
    try:
        import httpx
        r = httpx.get(os.environ.get("OLLAMA_HOST", "http://localhost:11434") + "/api/tags", timeout=10).json()
        info["ollama_models"] = sorted(m["name"] for m in r.get("models", []))
    except Exception as e:
        info["ollama_models"] = f"unavailable ({e.__class__.__name__})"
    amd64 = subprocess.run(["docker", "run", "--rm", "--platform", "linux/amd64", "alpine", "true"],
                           capture_output=True, text=True)
    info["amd64_emulation"] = amd64.returncode == 0
    info["upstream_checkout"] = run(["git", "-C", str(UPSTREAM_DIR), "rev-parse", "HEAD"]) if UPSTREAM_DIR.exists() else "missing"
    info["dataset_revision"] = (DATA_DIR / "REVISION").read_text().strip() if (DATA_DIR / "REVISION").exists() else "missing"
    du = shutil.disk_usage(REPO)
    info["disk_free_gb"] = round(du.free / 1e9, 1)
    info["credentials"] = {k: bool(os.environ.get(k)) for k in ("ELSEVIER_API_KEY", "IEEE_API_KEY")}
    print(json.dumps(info, indent=2))
    return 0


def cmd_check(a) -> int:
    from .dsl.compiler import load_dir
    from .metamodel.ecore import save_ecore, to_xmi
    from .rewrite.engine import RuleLibrary
    from .runtime.contracts import CONTRACTS
    from .verify.verifier import Verifier
    out = {"rules": {}, "models": {}}
    lib = RuleLibrary(RULES_DIR)
    out["rules"] = {"primitive": len(lib.rules), "composite": len(lib.composites)}
    save_ecore(METAMODEL_DIR / "harness.ecore")
    for d in sorted((REPO / "harnesses").glob("*/*")):
        if (d / "behaviour.hb").exists():
            m = load_dir(d)
            rep = Verifier(CONTRACTS[a.contract]).verify(m)
            out["models"][str(d.relative_to(REPO))] = {"verdict": rep.verdict, "errors": [x.message for x in rep.errors()],
                                                       "seconds": round(rep.seconds, 4)}
            to_xmi(m, METAMODEL_DIR / "examples" / "valid" / f"{d.name}.xmi")
    print(json.dumps(out, indent=2))
    return 0 if all(v["verdict"] == "PASS" for v in out["models"].values()) else 1


def cmd_matrix(a) -> int:
    from .matrix import verify_components, verify_views
    res = verify_views() if a.views else verify_components(limit=a.limit)
    d = ARTIFACTS_DIR / "matrix"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"matrix_{'views4' if a.views else 'components10'}.json").write_text(json.dumps(res, indent=2))
    print(json.dumps(res["summary"], indent=2))
    return 0 if res["summary"]["failed"] == 0 else 1


def cmd_demo(a) -> int:
    from .demo import run_demo
    d = _new_run_dir("demo", a.case)
    res = run_demo(a.case, d, provider=a.provider)
    print(json.dumps(res["summary"], indent=2))
    print(f"records: {d}")
    return 0


def cmd_benchmark(a) -> int:
    from .benchmark import prepare
    if a.action == "prepare":
        res = prepare.prepare(a.config, tasks=a.tasks, download=a.download)
    elif a.action == "parity":
        res = prepare.parity_all(tasks=a.tasks)
    elif a.action == "inventory":
        res = prepare.inventory()
    else:
        raise SystemExit(a.action)
    print(json.dumps(res, indent=2, default=str)[:6000])
    return 0


def cmd_run(a) -> int:
    from .experiments import run_profile
    return run_profile(a.profile, resume=a.resume, models=a.models, tasks=a.tasks, limit=a.limit,
                       arms=a.arms, conditions=a.conditions, horizon=a.horizon, seeds=a.seeds)


def cmd_rq1(a) -> int:
    from .experiments.rq1 import run_rq1
    d = _new_run_dir("rq1", a.model.replace(":", "_").replace("/", "_"))
    res = run_rq1(d, model=a.model, seeds=a.seeds, requests=a.requests)
    print(json.dumps(res["summary"], indent=2))
    return 0


def cmd_seqedit(a) -> int:
    from .experiments import seqedit as S
    from .experiments.seqedit import ARMS, run_seqedit
    from .providers.base import CachingProvider, OllamaProvider
    S.RAV_EXPLICIT = bool(a.rav_explicit)
    d = _new_run_dir("seqedit", a.model.replace(":", "_").replace("/", "_"))
    if a.reuse_cache:  # identical requests replay the recorded completion (D10 common random numbers)
        import shutil
        shutil.copytree(Path(a.reuse_cache), d / "llm_cache", dirs_exist_ok=True)
    prov = CachingProvider(OllamaProvider(a.model, num_ctx=32768), d / "llm_cache")
    res = run_seqedit(d, prov, seeds=tuple(range(a.seeds)), arms=a.arms or ARMS, temperature=a.temperature,
                      chains=tuple(a.chains), editor=a.model)
    print(json.dumps(res["summary"], indent=2))
    print(f"records: {d}")
    return 0


def cmd_freeze(a) -> int:
    from .experiments.freeze import freeze
    print(json.dumps(freeze(a.config), indent=2))
    return 0


def cmd_audit(a) -> int:
    from .experiments.audit import audit_all
    res = audit_all()
    print(json.dumps(res, indent=2))
    return 0 if res["ok"] else 1


def cmd_analyze(a) -> int:
    from .analysis.analyze import analyze
    print(json.dumps(analyze(frozen=a.frozen), indent=2, default=str)[:8000])
    return 0


def cmd_report(a) -> int:
    from .analysis.report import report
    print(report())
    return 0


def cmd_plan(a) -> int:
    from .experiments.plan import plan
    print(json.dumps(plan(from_pilot=a.from_pilot), indent=2))
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="mdahe")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor")
    c = sub.add_parser("check")
    c.add_argument("--all-models", action="store_true")
    c.add_argument("--all-rules", action="store_true")
    c.add_argument("--contract", default="S0")
    m = sub.add_parser("matrix")
    m.add_argument("--views", type=int, choices=[4])
    m.add_argument("--components", type=int, choices=[10])
    m.add_argument("--verify-all", action="store_true")
    m.add_argument("--limit", type=int, default=None)
    d = sub.add_parser("demo")
    d.add_argument("--case", default="regression-memory")
    d.add_argument("--provider", default="scripted")
    b = sub.add_parser("benchmark")
    b.add_argument("action", choices=["prepare", "parity", "inventory"])
    b.add_argument("--config", default=str(EXPERIMENTS_DIR / "study.yaml"))
    b.add_argument("--tasks", nargs="*")
    b.add_argument("--download", action="store_true")
    r = sub.add_parser("run")
    r.add_argument("--profile", required=True, choices=["smoke", "pilot", "confirmatory", "extended", "sequence", "exhaustive"])
    r.add_argument("--resume", action="store_true")
    r.add_argument("--models", nargs="*")
    r.add_argument("--tasks", nargs="*")
    r.add_argument("--limit", type=int)
    r.add_argument("--arms", nargs="*")
    r.add_argument("--conditions", nargs="*")
    r.add_argument("--horizon", type=int)
    r.add_argument("--seeds", type=int, nargs="*", help="override the profile's seed list")
    q = sub.add_parser("rq1")
    q.add_argument("--model", default="qwen2.5-coder:7b-instruct-q8_0")
    q.add_argument("--seeds", type=int, default=2)
    q.add_argument("--requests", nargs="*")
    se = sub.add_parser("seqedit")
    se.add_argument("--model", default="qwen3-coder:30b")
    se.add_argument("--seeds", type=int, default=2)
    se.add_argument("--arms", nargs="*")
    se.add_argument("--temperature", type=float, default=0.0)
    se.add_argument("--chains", nargs="*", default=["A"], choices=["A", "B", "C"])
    se.add_argument("--reuse-cache", help="llm_cache directory of an earlier run with the same model")
    se.add_argument("--rav-explicit", action="store_true", help="explicit RegressionAwareValidation request (D23)")
    f = sub.add_parser("freeze")
    f.add_argument("--config", default=str(EXPERIMENTS_DIR / "study.yaml"))
    sub.add_parser("audit").add_argument("--all", action="store_true")
    an = sub.add_parser("analyze")
    an.add_argument("--frozen", action="store_true")
    sub.add_parser("report")
    pl = sub.add_parser("plan")
    pl.add_argument("--from-pilot", action="store_true")
    pl.add_argument("--include-costs", action="store_true")
    a = p.parse_args(argv)
    if a.cmd == "matrix" and not (a.views or a.components):
        p.error("matrix needs --views 4 or --components 10")
    return {"doctor": cmd_doctor, "check": cmd_check, "matrix": cmd_matrix, "demo": cmd_demo,
            "benchmark": cmd_benchmark, "run": cmd_run, "seqedit": cmd_seqedit, "rq1": cmd_rq1, "freeze": cmd_freeze, "audit": cmd_audit,
            "analyze": cmd_analyze, "report": cmd_report, "plan": cmd_plan}[a.cmd](a)
