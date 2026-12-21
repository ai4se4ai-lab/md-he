"""Deterministic scripted "model" for the offline regression-memory fixture.

FIXTURE ONLY.  This is not a language model.  It encodes a simple, documented
behaviour that reproduces the running example's failure mode:

* It implements the discount codes named by the tests in the *requirement*
  and in any ``## lost`` evidence section.
* By default it rewrites ``price`` to handle only those codes (it fixes the
  newest failing test and drops earlier behaviour -> regression).
* It preserves existing behaviour ("careful") only when the prompt contains
  non-empty regression evidence (``## lost`` with IDs) or a reviewed plan.
* If the source code is not in the prompt (displaced by context limits) it
  cannot produce a valid edit and answers in prose (-> invalid_output).

Measurements produced with this provider are fixture measurements and are
never mixed with benchmark tables.
"""
from __future__ import annotations

import re

from ..providers.base import Completion, Provider, approx_tokens, request_hash

SPEC = {
    "TEN": "return round(total * 0.9, 2)",
    "BULK": "return round(total * 0.8, 2) if total >= 100 else total",
    "VIP": "return round(total * 0.75, 2)",
    "GOLD": "return round(total * 0.7, 2)",
    "STUDENT": "return round(total * 0.85, 2)",
}
TEST_RE = re.compile(r"tests/test_pricing\.py::test_(\w+)")


def _section(text: str, header: str) -> str:
    i = text.find(header)
    if i < 0:
        return ""
    rest = text[i + len(header):]
    j = rest.find("\n## ")
    return rest if j < 0 else rest[:j]


def _codes(text: str) -> set[str]:
    return {m.upper() for m in TEST_RE.findall(text) if m.upper() in SPEC}


class ScriptedFixtureProvider(Provider):
    name = "scripted-fixture"

    def __init__(self):
        self.model = "scripted-fixture-v1"
        self.calls = 0

    def complete(self, messages, *, seed=0, temperature=0.0, max_tokens=1024, role="programmer") -> Completion:
        self.calls += 1
        prompt = messages[-1]["content"]
        h = request_hash(self.model, messages, {"seed": seed})
        text = self._respond(prompt)
        return Completion(text, approx_tokens(prompt), approx_tokens(text), 0.0, self.model, h)

    def _respond(self, prompt: str) -> str:
        if '"files"' in prompt or "Return JSON" in prompt:
            return '{"files": ["pricing.py"]}'
        if "short numbered plan" in prompt:
            return "1. Keep every existing discount branch.\n2. Add the missing code.\n3. Previously passing tests must keep passing."
        req = _section(prompt, "Requirement:")
        req = req.split("\n\n")[0] if req else ""
        lost = _section(prompt, "## lost")
        lost_codes = _codes(lost)
        careful = bool(lost_codes) or "## plan (reviewed)" in prompt
        requested = _codes(req) | lost_codes
        m = re.search(r"### pricing\.py\n((?:\s*\d+\| .*\n?)+)", prompt)
        if not m:
            return "I need to see pricing.py to make this change."
        src = "\n".join(re.sub(r"^\s*\d+\| ?", "", l) for l in m.group(1).rstrip("\n").splitlines())
        existing = set(re.findall(r'code == "(\w+)"', src))
        codes = (existing | requested) if careful else requested
        if not codes:
            return "No change is needed."
        start = src.find("def price")
        if start < 0:
            return "Cannot locate price()."
        search = src[start:].rstrip("\n")
        body = ['def price(total, code=None):', '    """Return the price after applying a discount code."""']
        for c in sorted(codes):
            body += [f'    if code == "{c}":', f"        {SPEC[c]}"]
        body.append("    return total")
        return f"FILE: pricing.py\n<<<<<<< SEARCH\n{search}\n=======\n" + "\n".join(body) + "\n>>>>>>> REPLACE\n"
