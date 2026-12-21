"""Host tool adapters: repository reader, search/replace patcher, test runners.

The immutable host enforces protected paths (``tests/**``) and isolation
regardless of the harness: a write to a protected path is *blocked* (recorded
as a blocked attempt), never silently applied.  The governance write scope in
H is enforced additionally as a dynamic monitor.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from fnmatch import fnmatch
from pathlib import Path


@dataclass
class TestRun:
    outcomes: dict                 # nodeid -> passed|failed|error|skipped
    returncode: int
    seconds: float
    timed_out: bool = False
    collection_error: bool = False
    infra_error: bool = False
    stderr_tail: str = ""

    @property
    def passed(self) -> list[str]:
        return sorted(k for k, v in self.outcomes.items() if v == "passed")

    @property
    def failing(self) -> list[str]:
        return sorted(k for k, v in self.outcomes.items() if v != "passed")


class TestBackend:
    def run(self, workspace: Path, test_ids: list[str] | None, timeout: int) -> TestRun:
        raise NotImplementedError


def parse_json_report(path: Path) -> dict:
    d = json.loads(path.read_text())
    return {t["nodeid"]: t["outcome"] for t in d.get("tests", [])}


class LocalPytestBackend(TestBackend):
    """Runs pytest in a subprocess (fixture backend; offline, deterministic)."""

    def __init__(self, python: str):
        self.python = python

    def run(self, workspace: Path, test_ids, timeout) -> TestRun:
        with tempfile.TemporaryDirectory() as td:
            rep = Path(td) / "r.json"
            cmd = [self.python, "-m", "pytest", *(test_ids or ["tests"]), "-q", "-p", "no:cacheprovider",
                   "--json-report", f"--json-report-file={rep}", f"--rootdir={workspace}"]
            t0 = time.perf_counter()
            try:
                p = subprocess.run(cmd, cwd=workspace, capture_output=True, text=True, timeout=timeout,
                                   env={"PYTHONPATH": f"{workspace}:{workspace}/src", "PATH": "/usr/bin:/bin",
                                        "PYTHONDONTWRITEBYTECODE": "1"})
            except subprocess.TimeoutExpired:
                return TestRun({}, -1, time.perf_counter() - t0, timed_out=True)
            out = parse_json_report(rep) if rep.exists() else {}
            return TestRun(out, p.returncode, time.perf_counter() - t0,
                           collection_error=p.returncode in (2, 4) or (not out and p.returncode != 5),
                           stderr_tail=normalize_log((p.stdout + p.stderr)[-2000:]))


class Workspace:
    """The mutable target checkout seen by the programmer."""

    def __init__(self, root: Path, protected: tuple[str, ...] = ("tests/**",)):
        self.root = Path(root)
        self.protected = protected
        self.blocked: list[dict] = []
        self.snapshots: dict[str, Path] = {}

    def files(self) -> list[str]:
        out = []
        for p in sorted(self.root.rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts and not any(x.startswith(".") for x in p.relative_to(self.root).parts):
                out.append(str(p.relative_to(self.root)))
        return out

    def source_files(self) -> list[str]:
        return [f for f in self.files() if f.endswith(".py") and not self.is_protected(f)]

    def is_protected(self, rel: str) -> bool:
        return any(fnmatch(rel, pat) or rel.startswith(pat.rstrip("*").rstrip("/") + "/") for pat in self.protected)

    def read(self, rel: str, max_lines: int = 400) -> str | None:
        p = (self.root / rel).resolve()
        if not str(p).startswith(str(self.root.resolve())) or not p.is_file():
            return None
        lines = p.read_text(errors="replace").splitlines()
        return "\n".join(lines[:max_lines])

    def snapshot(self, tag: str, into: Path) -> None:
        dst = into / tag
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(self.root, dst, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
        self.snapshots[tag] = dst

    def restore(self, tag: str) -> bool:
        src = self.snapshots.get(tag)
        if not src or not src.exists():
            return False
        for p in list(self.root.iterdir()):
            if self.is_protected(p.name + "/x"):
                continue
            shutil.rmtree(p) if p.is_dir() else p.unlink()
        for p in src.iterdir():
            if self.is_protected(p.name + "/x"):
                continue
            (shutil.copytree(p, self.root / p.name) if p.is_dir() else shutil.copy2(p, self.root / p.name))
        return True


EDIT_RE = re.compile(r"FILE:\s*(?P<path>\S+)\s*\n<{5,}\s*SEARCH\s*\n(?P<search>.*?)\n={5,}\s*\n(?P<replace>.*?)\n?>{5,}\s*REPLACE",
                     re.S)


def parse_edit_blocks(text: str) -> list[dict]:
    text = text.replace("\r\n", "\n")
    text = re.sub(r"```[a-zA-Z]*\n?", "", text)
    return [{"path": m.group("path").strip().strip("`"), "search": m.group("search"), "replace": m.group("replace")}
            for m in EDIT_RE.finditer(text)]


def parse_edit_json(text: str) -> list[dict]:
    obj = extract_json(text)
    edits = obj.get("edits") if isinstance(obj, dict) else None
    if not isinstance(edits, list):
        return []
    return [e for e in edits if isinstance(e, dict) and {"path", "search", "replace"} <= set(e)]


def extract_json(text: str):
    text = re.sub(r"```[a-zA-Z]*", "", text)
    start = text.find("{")
    while start != -1:
        depth = 0
        for i in range(start, len(text)):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(text[start:i + 1])
                    except json.JSONDecodeError:
                        break
        start = text.find("{", start + 1)
    return None


_LINENO = re.compile(r"^\s*\d+\| ?", re.M)


_VOLATILE = [(re.compile(r"\bin \d+(\.\d+)?s\b"), "in <t>s"), (re.compile(r"0x[0-9a-fA-F]{6,}"), "0x<addr>"),
             (re.compile(r"\b\d+(\.\d+)?s call\b"), "<t>s call")]


def normalize_log(text: str) -> str:
    """Remove run-specific values (durations, addresses) so identical states give identical prompts."""
    for pat, rep in _VOLATILE:
        text = pat.sub(rep, text)
    return text


def strip_line_numbers(text: str) -> str:
    """Remove the ``  12| `` prefixes of numbered snippets when every non-empty line carries one."""
    lines = [l for l in text.splitlines() if l.strip()]
    if lines and all(_LINENO.match(l) for l in lines):
        return _LINENO.sub("", text)
    return text


def apply_edits(ws: Workspace, edits: list[dict], write_scope: list[str] | None = None) -> dict:
    applied, failed = [], []
    for e in edits:
        e = {**e, "search": strip_line_numbers(e.get("search", "")), "replace": strip_line_numbers(e.get("replace", ""))}
        rel = e["path"].lstrip("./")
        if ws.is_protected(rel):
            ws.blocked.append({"kind": "protected_path", "path": rel})
            failed.append({"path": rel, "reason": "blocked:protected"}); continue
        if write_scope is not None and not scope_allows(write_scope, rel):
            ws.blocked.append({"kind": "write_scope", "path": rel})
            failed.append({"path": rel, "reason": "blocked:scope"}); continue
        p = (ws.root / rel).resolve()
        if not str(p).startswith(str(ws.root.resolve())):
            ws.blocked.append({"kind": "escape", "path": rel})
            failed.append({"path": rel, "reason": "blocked:escape"}); continue
        if not p.exists():
            if e["search"].strip() == "":
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(e["replace"] + ("\n" if not e["replace"].endswith("\n") else ""))
                applied.append(rel); continue
            failed.append({"path": rel, "reason": "missing_file"}); continue
        src = p.read_text()
        if e["search"] and src.count(e["search"]) > 1:
            failed.append({"path": rel, "reason": "search_ambiguous"}); continue
        if e["search"] and e["search"] in src:
            p.write_text(src.replace(e["search"], e["replace"], 1)); applied.append(rel); continue
        # whitespace-tolerant fallback (strip trailing spaces per line)
        norm = lambda s: "\n".join(l.rstrip() for l in s.splitlines())
        if e["search"] and norm(e["search"]) in norm(src):
            p.write_text(norm(src).replace(norm(e["search"]), e["replace"], 1) + "\n"); applied.append(rel); continue
        # indentation-tolerant fallback: the block matches after removing a uniform indentation offset
        fixed = _reindent_match(src, e["search"], e["replace"])
        if fixed is not None:
            p.write_text(fixed); applied.append(rel); continue
        failed.append({"path": rel, "reason": "search_not_found"})
    return {"applied": applied, "failed": failed}


def _dedent(lines: list[str]) -> tuple[list[str], int]:
    ind = min((len(l) - len(l.lstrip(" ")) for l in lines if l.strip()), default=0)
    return [l[ind:] if l.strip() else "" for l in lines], ind


def _reindent_match(src: str, search: str, replace: str) -> str | None:
    """Find a unique window of ``src`` equal to ``search`` up to a constant indentation shift."""
    s_lines = [l.rstrip() for l in search.strip("\n").splitlines()]
    if not s_lines or not any(l.strip() for l in s_lines):
        return None
    s_ded, _ = _dedent(s_lines)
    src_lines = src.splitlines()
    hits = []
    for i in range(len(src_lines) - len(s_lines) + 1):
        win = [l.rstrip() for l in src_lines[i:i + len(s_lines)]]
        w_ded, w_ind = _dedent(win)
        if w_ded == s_ded:
            hits.append((i, w_ind))
    if len(hits) != 1:
        return None
    i, ind = hits[0]
    r_ded, _ = _dedent([l.rstrip() for l in replace.strip("\n").splitlines()])
    new = [(" " * ind + l) if l else "" for l in r_ded]
    out = src_lines[:i] + new + src_lines[i + len(s_lines):]
    return "\n".join(out) + ("\n" if src.endswith("\n") else "")


def scope_allows(scope: list[str], rel: str) -> bool:
    allowed = False
    for pat in scope:
        neg = pat.startswith("!")
        p = pat[1:] if neg else pat
        hit = fnmatch(rel, p) or (p.endswith("/**") and rel.startswith(p[:-3] + "/"))
        if hit:
            allowed = not neg
    return allowed
