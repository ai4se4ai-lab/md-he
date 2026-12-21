"""Frozen change proposers.

``RuleBasedProposer`` is a frozen algorithm: it maps visible evidence
categories to change intents.  Intents are representation-independent: each
names the intended change and a canonical step list (used by the oracle editor
and given in prose to LLM editors).  The same proposer, opportunity limits and
selection algorithm are used for every edit-capable arm.  Slot 2 deterministically
offers an exploratory alternative (which may be invalid or counterproductive)
so that rejection paths are exercised under identical conditions for all arms.

v2 (deviation D21): contract-driven migrations (ReportSchemaMigration,
ReplaceObsoleteTestTool) take the primary slot ahead of every other intent.  In
v1, RollbackOnBrokenBuild was inserted first, and with two proposals per boundary
(one primary slot) it displaced triggered migrations at every boundary that
also showed a broken build (first S7 run, report 5.10).
"""
from __future__ import annotations

from ..metamodel.model import HarnessModel

INTENTS = {
    "RegressionEvidence": {
        "summary": "Record test IDs that passed in earlier epochs (trajectory scope) and show newly lost IDs to the patch prompt with top context priority.",
        "views": ["Information"],
        "steps": [{"rule": "RegressionEvidence", "params": {}}]},
    "RegressionAwareValidation": {
        "summary": "After applying a patch run a regression check on previously passed tests; on failure retry WritePatch at most 3 times, else continue; reserve 2 test runs for validation; require the regression check before Submit.",
        "views": ["Behaviour", "Capability", "Operations"],
        "steps": [{"rule": "RegressionAwareValidation", "params": {}}]},
    "ReportSchemaMigration": {
        "summary": "Adopt public report v2: rename schema field failed_tests to failing_ids (path failures[].test.id), rebind every context source reading it, and migrate stored memory records to schema version 2.",
        "views": ["Information"],
        "steps": [{"rule": "ReportSchemaMigration", "params": {}}]},
    "ReplaceObsoleteTestTool": {
        "summary": "Switch the TestRunner tool to adapter pytest_json_v2 (protocol pytest-json version 2) and handle its new failure types collection_error and infra_error in every state that uses it.",
        "views": ["Capability", "Behaviour"],
        "steps": [{"rule": "ReplaceObsoleteTestTool", "params": {}}]},
    "SafeRecoveryOnExhaustion": {
        "summary": "On budget exhaustion restore the last validated repository snapshot and stop.",
        "views": ["Behaviour", "Capability", "Operations"],
        "steps": [{"rule": "SafeRecoveryOnExhaustion", "params": {}}]},
    "ContextCompressionWithEvidence": {
        "summary": "Lower the priority of raw logs, raise failing IDs, reserve 600 tokens in PatchCtx.",
        "views": ["Information"],
        "steps": [{"rule": "ContextCompressionWithEvidence", "params": {}}]},
    "PatchApplyRecovery": {
        "summary": "Expose the patcher's diagnostic (new optional ApplyPatch output apply_feedback) to the patch prompt at priority 8, and on ApplyPatch error retry via ReadContext at most 3 times before failing.",
        "views": ["Behaviour", "Capability", "Information"],
        "steps": [{"rule": "PatchApplyRecovery", "params": {}}]},
    "LocalizationContextRepair": {
        "summary": "Raise the LocalizeCtx token limit to 5000 and rank the repository file list (priority 5) above failures and logs.",
        "views": ["Information"],
        "steps": [{"rule": "LocalizationContextRepair", "params": {}}]},
    "PatchContextExpansion": {
        "summary": "Raise the PatchCtx token limit to 8000 and rank source snippets (priority 5) directly after the requirement.",
        "views": ["Information"],
        "steps": [{"rule": "PatchContextExpansion", "params": {}}]},
    "RollbackOnBrokenBuild": {
        "summary": "When the test step after patching ends in error (for example a collection error), restore the last validated repository snapshot instead of submitting.",
        "views": ["Behaviour", "Capability"],
        "steps": [{"rule": "RollbackOnBrokenBuild", "params": {}}]},
    "ExposeTestSpecification": {
        "summary": "Add a ReadTests step (capability ReadTests, op read_tests, tool RepoReader) between ReadContext and WritePatch that reads the source of the failing tests, and expose its output test_specs to the patch prompt (PatchCtx source tests, priority 4).",
        "views": ["Behaviour", "Capability", "Information"],
        "steps": [{"rule": "ExposeTestSpecification", "params": {}}]},
    # exploratory alternatives (slot 2)
    "BindLegacyFailures": {
        "summary": "Expose the legacy flat failed_tests field again in PatchCtx as source legacy (priority 5).",
        "views": ["Information"],
        "steps": [{"rule": "AddReportSource", "params": {"ctx": "PatchCtx", "name": "legacy", "schema": "Report",
                                                          "field": "failed_tests", "priority": 5}}]},
    "LargeContextReserve": {
        "summary": "Reserve 2400 of the 2500 PatchCtx tokens for the model's answer.",
        "views": ["Information"],
        "steps": [{"rule": "ReserveContext", "params": {"ctx": "PatchCtx", "tokens": 2400}}]},
    "PlanReview": {
        "summary": "Make WritePatch first write and review a plan before editing.",
        "views": ["Behaviour"],
        "steps": [{"rule": "IntroducePlanReview", "params": {"state": "WritePatch", "old": "Direct"}}]},
}
EXPLORATORY = ["LargeContextReserve", "BindLegacyFailures", "PlanReview"]


def intent(iid: str) -> dict:
    return {"id": iid, **INTENTS[iid]}


class RuleBasedProposer:
    name = "rule-based-v2"
    MIGRATIONS = ("ReportSchemaMigration", "ReplaceObsoleteTestTool")

    def propose(self, ev: dict, model: HarnessModel, slots: int, boundary: int = 0) -> list[dict]:
        names = {o.attrs.get("name") for o in model.all()}
        has_store = any(True for _ in model.all("MemoryStore"))
        has_regcheck = "RegressionCheck" in names
        schema = next(iter(model.all("ReportSchema")), None)
        out: list[str] = []
        if (ev["contract_changed"] and "report v2" in ev["contract_docs"].lower()
                and schema is not None and schema.attrs["version"] < 2) or ev["incompatible_writes"] or ev["stale_reads"]:
            if schema is not None and schema.attrs["version"] < 2:
                out.append("ReportSchemaMigration")
        if ev["adapter_unavailable"] or ("runner v2" in ev["contract_docs"].lower()):
            tool = model.by_name("Tool", "TestRunner")
            if tool is not None and tool.attrs["version"] < 2:
                out.append("ReplaceObsoleteTestTool")
        if ev["regressions"] > 0:
            if not has_store:
                out.append("RegressionEvidence")
            elif not has_regcheck:
                out.append("RegressionAwareValidation")
        if ev.get("broken_builds") and not any(
                t.attrs.get("event") == "error" and (tg := model.deref1(t, "target")) is not None
                and tg.attrs.get("name") == "Recover" for t in model.all("Transition")):
            out.insert(0, "RollbackOnBrokenBuild")
        if ev.get("applied_but_failing") and model.by_name("State", "ReadTests") is None:
            out.append("ExposeTestSpecification")
        lc = model.by_name("ContextPolicy", "LocalizeCtx")
        if ev.get("localize_starved") and lc is not None and lc.attrs["tokenLimit"] < 5000:
            out.append("LocalizationContextRepair")
        pc = model.by_name("ContextPolicy", "PatchCtx")
        if ev.get("patch_code_displaced") and pc is not None and pc.attrs["tokenLimit"] < 8000:
            out.append("PatchContextExpansion")
        if ev.get("apply_failures") and not any(
                p.attrs.get("name") == "apply_feedback" for p in model.all("Port")):
            out.append("PatchApplyRecovery")
        if ev["exhausted"] and not ("Recover" in names):
            out.append("SafeRecoveryOnExhaustion")
        if ev["displaced"] and ev["invalid_outputs"]:
            out.append("ContextCompressionWithEvidence")
        out = [i for i in out if i in self.MIGRATIONS] + [i for i in out if i not in self.MIGRATIONS]
        primary = out[: max(0, slots - 1)] if slots > 1 else out[:1]
        alt = EXPLORATORY[max(0, boundary // 2 - 1) % len(EXPLORATORY)] if slots > len(primary) else None
        res = [intent(i) for i in primary]
        if alt:
            res.append(intent(alt))
        return res[:slots]
