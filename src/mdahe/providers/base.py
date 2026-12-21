"""Model providers: a stochastic kernel (live model) and deterministic replay.

All providers return :class:`Completion` with measured token counts when the
backend reports them.  ``ReplayProvider`` implements the deterministic replay
semantics: for a supplied response log keyed by request hash, the same
request always yields the same response; an unknown request is an error.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path

import httpx


@dataclass
class Completion:
    text: str
    input_tokens: int | None
    output_tokens: int | None
    seconds: float
    model: str
    request_hash: str
    cached: bool = False
    error: str | None = None


def request_hash(model: str, messages: list[dict], options: dict) -> str:
    blob = json.dumps({"model": model, "messages": messages, "options": options}, sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()


def approx_tokens(text: str) -> int:
    """Deterministic tokenizer approximation used for context budgeting.

    ~4 characters per token for English/code.  Actual consumption is taken
    from the backend's reported counts when available (recorded separately).
    """
    return max(1, (len(text) + 3) // 4)


class Provider:
    name = "base"

    def complete(self, messages: list[dict], *, seed: int = 0, temperature: float = 0.0,
                 max_tokens: int = 1024, role: str = "programmer") -> Completion:
        raise NotImplementedError


class OllamaProvider(Provider):
    """Local Ollama server (OpenAI-compatible models served on the local GPU)."""

    def __init__(self, model: str, host: str | None = None, num_ctx: int = 16384, timeout: float = 600.0,
                 think: bool | None = False):
        self.model = model
        self.host = host or os.environ.get("OLLAMA_HOST", "http://localhost:11434")
        if not self.host.startswith("http"):
            self.host = "http://" + self.host
        self.num_ctx, self.timeout, self.think = num_ctx, timeout, think
        self.name = f"ollama:{model}"

    def model_info(self) -> dict:
        try:
            r = httpx.post(f"{self.host}/api/show", json={"model": self.model}, timeout=30)
            d = r.json()
            return {"model": self.model, "digest": d.get("digest") or d.get("details", {}).get("parent_model", ""),
                    "details": d.get("details", {}), "modified_at": d.get("modified_at")}
        except Exception as e:  # pragma: no cover - network
            return {"model": self.model, "error": repr(e)}

    def complete(self, messages, *, seed=0, temperature=0.0, max_tokens=1024, role="programmer") -> Completion:
        options = {"seed": seed, "temperature": temperature, "num_predict": max_tokens, "num_ctx": self.num_ctx}
        h = request_hash(self.model, messages, options)
        payload = {"model": self.model, "messages": messages, "stream": False, "options": options}
        if self.think is not None:
            payload["think"] = self.think
        t0 = time.perf_counter()
        try:
            r = httpx.post(f"{self.host}/api/chat", json=payload, timeout=self.timeout)
            r.raise_for_status()
            d = r.json()
            return Completion(d.get("message", {}).get("content", ""), d.get("prompt_eval_count"),
                              d.get("eval_count"), time.perf_counter() - t0, self.model, h)
        except Exception as e:
            return Completion("", None, None, time.perf_counter() - t0, self.model, h, error=repr(e))


class RecordingProvider(Provider):
    """Wraps a provider and appends every request/response to a JSONL log."""

    def __init__(self, inner: Provider, log_path: str | Path):
        self.inner, self.log = inner, Path(log_path)
        self.log.parent.mkdir(parents=True, exist_ok=True)
        self.name = inner.name

    def complete(self, messages, **kw) -> Completion:
        c = self.inner.complete(messages, **kw)
        with self.log.open("a") as f:
            f.write(json.dumps({"request_hash": c.request_hash, "model": c.model, "text": c.text,
                                "input_tokens": c.input_tokens, "output_tokens": c.output_tokens,
                                "seconds": c.seconds, "error": c.error, "role": kw.get("role")}) + "\n")
        return c


class ReplayProvider(Provider):
    """Deterministic replay of recorded responses (keyed by request hash)."""

    def __init__(self, log_path: str | Path, model: str):
        self.model, self.name = model, f"replay:{model}"
        self.table: dict[str, dict] = {}
        for line in Path(log_path).read_text().splitlines():
            d = json.loads(line)
            self.table.setdefault(d["request_hash"], d)

    def complete(self, messages, *, seed=0, temperature=0.0, max_tokens=1024, role="programmer",
                 num_ctx: int | None = None) -> Completion:
        """Exact lookup by request hash; num_ctx is part of the live hash, so try the recorded settings."""
        options = {"seed": seed, "temperature": temperature, "num_predict": max_tokens}
        for ctx in ([num_ctx] if num_ctx else [16384, 8192, 32768, 4096]):
            key = request_hash(self.model, messages, {**options, "num_ctx": ctx})
            if key in self.table:
                d = self.table[key]
                return Completion(d["text"], d.get("input_tokens"), d.get("output_tokens"), 0.0, self.model, key,
                                  cached=True)
        raise KeyError("replay: request not in log")


class CachingProvider(Provider):
    """Cache identical visible inputs and settings (used for the fixed architect)."""

    def __init__(self, inner: Provider, cache_dir: str | Path):
        self.inner = inner
        self.dir = Path(cache_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.name = inner.name
        self.hits = 0

    def complete(self, messages, **kw) -> Completion:
        key = request_hash(getattr(self.inner, "model", self.inner.name), messages,
                           {k: kw.get(k) for k in ("seed", "temperature", "max_tokens")})
        p = self.dir / f"{key}.json"
        if p.exists():
            d = json.loads(p.read_text())
            self.hits += 1
            return Completion(d["text"], d.get("input_tokens"), d.get("output_tokens"), 0.0, d["model"], key, cached=True)
        c = self.inner.complete(messages, **kw)
        if c.error is None and c.text:
            tmp = p.with_suffix(".tmp")
            tmp.write_text(json.dumps({"text": c.text, "input_tokens": c.input_tokens,
                                       "output_tokens": c.output_tokens, "model": c.model}))
            tmp.replace(p)
        return c
