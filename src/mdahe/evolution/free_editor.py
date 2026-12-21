"""FREE arm: an LLM editor rewrites the harness text freely; only conventional checks gate it.

The editor receives the current harness as its four DSL views, the language reference, the change intent
(summary, interface names and the current environment documentation, as in E2-seq) and returns the views it
changes.  It may repair an answer twice using the DSL parser's diagnostics, the same feedback the E2-seq
DSL-U arm receives.  The full verifier is never consulted (the arm is unchecked); the controller's replay
still decides acceptance.  The editor produces no memory migrations: free text carries no migration plan.
"""
from __future__ import annotations

from ..harness import HarnessArtifact


class FreeEditor:
    name = "free-text-dsl-v1"

    def __init__(self, provider, seed: int = 0, temperature: float = 0.0, max_tokens: int = 6000, repairs: int = 2):
        self.p, self.seed, self.temperature, self.max_tokens, self.repairs = \
            provider, seed, temperature, max_tokens, repairs
        self.contract_name = "S0"   # set by the controller at every boundary
        self.k = 0

    def _ask(self, prompt: str) -> tuple[str, int]:
        self.k += 1
        c = self.p.complete([{"role": "user", "content": prompt}], seed=self.seed * 1000 + self.k,
                            temperature=self.temperature, max_tokens=self.max_tokens)
        return c.text or "", (c.input_tokens or 0) + (c.output_tokens or 0)

    def realize(self, intent: dict, artifact: HarnessArtifact, arm) -> tuple[HarnessArtifact | None, dict]:
        from ..experiments.seqedit import _parse_views, _text_prompt, reference
        cur = artifact if artifact.mask == "1111" else HarnessArtifact.from_model(artifact.build(), "1111",
                                                                                 artifact.version)
        info: dict = {"intent": intent["id"], "representation": "free_text", "migrations": [], "tokens": 0,
                      "attempts": []}
        fb = None
        for k in range(self.repairs + 1):
            prompt = _text_prompt(cur, intent["id"], self.contract_name, "a textual domain-specific language", fb,
                                  self.seed, reference("dsl"))
            txt, tok = self._ask(prompt)
            info["tokens"] += tok
            changed = _parse_views(txt)
            if not changed:
                err = ["no view returned in the required fenced format"]
            else:
                art = HarnessArtifact("1111", {**cur.files, **changed}, artifact.version + 1, artifact.digest)
                err = art.dsl_check()
                if not err:
                    try:
                        art.build()
                    except Exception as e:  # noqa: BLE001 - any build failure is a rejected answer
                        err = [f"{type(e).__name__}: {str(e)[:300]}"]
                if not err:
                    info["attempts"].append({"attempt": k, "errors": []})
                    return art, info
            info["attempts"].append({"attempt": k, "errors": err[:12]})
            fb = err
        info.update(error="; ".join(info["attempts"][-1]["errors"])[:300], kind="edit")
        return None, info
