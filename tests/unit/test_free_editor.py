"""FREE arm: free-text DSL edits, parser feedback for repairs, no verifier."""
from mdahe.dsl.compiler import load_dir
from mdahe.evolution.controller import arm_from_id
from mdahe.evolution.free_editor import FreeEditor
from mdahe.evolution.proposer import intent
from mdahe.harness import HarnessArtifact
from mdahe.paths import REPO, RULES_DIR
from mdahe.rewrite.engine import RuleLibrary, apply_composite


class _Seq:
    """Returns the scripted answers in order and records the prompts."""

    def __init__(self, answers):
        self.answers, self.prompts = list(answers), []

    def complete(self, messages, **kw):
        self.prompts.append(messages[-1]["content"])

        class C:
            input_tokens = output_tokens = 1
        c = C()
        c.text = self.answers.pop(0)
        return c


def _h0():
    return HarnessArtifact.from_model(load_dir(REPO / "harnesses" / "programmer" / "H0"), "1111")


def _fenced(art, views):
    return "\n\n".join(f"```\n# VIEW: {v}\n{art.files[v]}\n```" for v in views)


def test_free_arm_is_unchecked():
    a = arm_from_id("FREE")
    assert a.evolve and not a.checked and a.mask == "1111"


def test_free_editor_applies_text_and_repairs_on_parser_feedback():
    h0 = _h0()
    target = HarnessArtifact.from_model(
        apply_composite(h0.build(), RuleLibrary(RULES_DIR), "ReportSchemaMigration", {}).model, "1111")
    changed = [v for v in target.files if target.files[v] != h0.files[v]]
    broken = "```\n# VIEW: Information\nthis is not the language\n```"
    p = _Seq([broken, _fenced(target, changed)])
    ed = FreeEditor(p, seed=0)
    ed.contract_name = "S1"
    art, info = ed.realize(intent("ReportSchemaMigration"), h0, arm_from_id("FREE"))
    assert art is not None and info["migrations"] == []
    assert [a["errors"] == [] for a in info["attempts"]] == [False, True]
    assert "rejected by the checker" in p.prompts[1]          # repair prompt carries parser diagnostics
    assert "Report v2" in p.prompts[0]                         # current environment documentation is shown
    assert art.build().by_name("ReportSchema", "Report").attrs["version"] == 2


def test_free_editor_gives_up_after_repairs():
    p = _Seq(["no fence"] * 3)
    art, info = FreeEditor(p, seed=0).realize(intent("PlanReview"), _h0(), arm_from_id("FREE"))
    assert art is None and len(info["attempts"]) == 3
