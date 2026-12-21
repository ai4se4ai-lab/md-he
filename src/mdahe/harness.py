"""Versioned harness artifact for any BICO mask.

For each view the artifact holds either DSL text (bit 1) or conventional
Python configuration (bit 0).  ``build()`` produces the executable typed
graph.  The artifact hash is the policy hash recorded per run, separately
from repository and data hashes.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

from .arms.conventional import VIEW_MODULE, ConfigError, from_python, shape_check, parse_literals, to_python
from .dsl.compiler import VIEW_FILES, DSLError, link, parse_view
from .dsl.formatter import FORMATTERS
from .metamodel.model import HarnessModel
from .metamodel.spec import VIEW_BIT, VIEWS


@dataclass
class HarnessArtifact:
    mask: str
    files: dict[str, str]            # view -> text
    version: int = 0
    parent: str | None = None
    meta: dict = field(default_factory=dict)

    def rep(self, view: str) -> str:
        return "dsl" if self.mask[VIEW_BIT[view]] == "1" else "py"

    def filename(self, view: str) -> str:
        return VIEW_FILES[view] if self.rep(view) == "dsl" else VIEW_MODULE[view]

    @property
    def digest(self) -> str:
        blob = json.dumps({"mask": self.mask, "files": self.files}, sort_keys=True)
        return hashlib.sha256(blob.encode()).hexdigest()

    def build(self, *, strict_links: bool = False) -> HarnessModel:
        decls = {}
        for v in VIEWS:
            txt = self.files[v]
            decls[v] = parse_view(v, txt) if self.rep(v) == "dsl" else from_python(v, txt)
        m = link(decls, check=strict_links or self.mask == "1111")
        m.harness.attrs["version"] = self.version
        return m

    def conventional_check(self) -> list[str]:
        """Syntax + shape checks for the conventional views (bit 0)."""
        errs = []
        for v in VIEWS:
            if self.rep(v) == "py":
                try:
                    env = parse_literals(self.files[v])
                    errs += [f"{v}: {e}" for e in shape_check(v, env)]
                except ConfigError as e:
                    errs.append(f"{v}: {e}")
        return errs

    def dsl_check(self) -> list[str]:
        errs = []
        for v in VIEWS:
            if self.rep(v) == "dsl":
                try:
                    parse_view(v, self.files[v])
                except DSLError as e:
                    errs.append(str(e))
        return errs

    @classmethod
    def from_model(cls, m: HarnessModel, mask: str, version: int = 0, parent: str | None = None) -> "HarnessArtifact":
        files = {v: (FORMATTERS[v](m) if mask[VIEW_BIT[v]] == "1" else to_python(m, v)) for v in VIEWS}
        return cls(mask, files, version, parent)

    def write(self, d: str | Path) -> Path:
        d = Path(d)
        d.mkdir(parents=True, exist_ok=True)
        for v in VIEWS:
            (d / self.filename(v)).write_text(self.files[v])
        (d / "harness.json").write_text(json.dumps({"mask": self.mask, "version": self.version,
                                                    "parent": self.parent, "digest": self.digest,
                                                    "meta": self.meta}, indent=2))
        return d

    @classmethod
    def read(cls, d: str | Path) -> "HarnessArtifact":
        d = Path(d)
        meta = json.loads((d / "harness.json").read_text())
        art = cls(meta["mask"], {}, meta.get("version", 0), meta.get("parent"), meta.get("meta", {}))
        for v in VIEWS:
            art.files[v] = (d / art.filename(v)).read_text()
        return art
