"""Public environment contracts and the host's operation/protocol registries.

These registries are part of the immutable host (outside H).  The verifier
reads them to decide tool-protocol compatibility, event coverage and typing;
the runtime uses the same registries, so static and dynamic views agree.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# --- tool protocols: success events and the failure types an adapter can raise
PROTOCOLS: dict[tuple[str, int], dict] = {
    ("repo-read", 1): {"events": ["ok"], "failures": ["error"]},
    ("search-replace", 1): {"events": ["ok"], "failures": ["error"]},
    ("pytest-json", 1): {"events": ["pass", "fail"], "failures": ["timeout", "error"]},
    ("pytest-json", 2): {"events": ["pass", "fail"],
                          "failures": ["timeout", "error", "collection_error", "infra_error"]},
}

# adapter name -> (protocol, version)
ADAPTERS: dict[str, tuple[str, int]] = {
    "repo_read_v1": ("repo-read", 1),
    "search_replace_v1": ("search-replace", 1),
    "pytest_json_v1": ("pytest-json", 1),
    "pytest_json_v2": ("pytest-json", 2),
}

# operation name -> metadata used by static checks and the runtime
OPERATIONS: dict[str, dict] = {
    "read_inputs": {"impl": "builtin", "events": ["ok"]},
    "localize": {"impl": "llm", "events": ["ok", "invalid_output"]},
    "write_patch": {"impl": "llm", "events": ["ok", "invalid_output"]},
    "plan": {"impl": "llm", "events": ["ok", "invalid_output"]},
    "read_files": {"impl": "tool", "protocol": "repo-read"},
    "read_tests": {"impl": "tool", "protocol": "repo-read"},
    "apply_patch": {"impl": "tool", "protocol": "search-replace"},
    "run_targeted": {"impl": "tool", "protocol": "pytest-json"},
    "regression_check": {"impl": "tool", "protocol": "pytest-json"},
    "restore_validated": {"impl": "builtin", "events": ["ok"]},
}

# output schema name -> produced type
OUTPUT_SCHEMAS: dict[str, str] = {
    "FileList": "List<Path>",
    "EditBlocks": "Edits",
    "EditJSON": "Edits",
    "Plan": "Text",
}

EFFECT_PERMISSION = {"read_repo": "read_repo", "write_repo": "write_repo",
                     "exec_tests": "exec_tests", "restore_repo": "write_repo"}
WRITE_EFFECTS = {"write_repo"}
RESTORE_EFFECTS = {"restore_repo"}

# memory-derived fields exposed to context sources
MEMORY_FIELDS = {"ids": "List<TestId>", "newly_lost": "List<TestId>", "records": "Json"}
REQUIREMENT_FIELDS = {"text": "Text"}
HIDDEN_FIELD_NAMES = {"hidden_tests", "reference_solution", "target_code", "target_report", "hidden"}


@dataclass(frozen=True)
class HostPolicy:
    """Immutable host policy H_host: precedence over every editable rule."""
    max_llm_calls: int = 40
    max_tokens: int = 400_000
    max_tool_calls: int = 120
    max_test_runs: int = 12
    max_wall_sec: int = 7200
    allowed_permissions: tuple[str, ...] = ("read_repo", "write_repo", "exec_tests")
    protected_patterns: tuple[str, ...] = ("tests/**",)
    isolation: bool = True

    def to_json(self) -> dict:
        return dict(self.__dict__)


@dataclass(frozen=True)
class EnvContract:
    """The public interface the environment currently offers to every arm."""
    report_version: int = 1
    report_fields: dict = field(default_factory=lambda: {"failed_tests": "failed_tests", "messages": "messages"})
    adapters: tuple[str, ...] = ("repo_read_v1", "search_replace_v1", "pytest_json_v1")
    docs: str = ""
    aliases: dict = field(default_factory=dict)   # documented lossless mapping old field -> new field
    name: str = "S0"

    def to_json(self) -> dict:
        return {"name": self.name, "report_version": self.report_version, "report_fields": dict(self.report_fields),
                "adapters": list(self.adapters), "docs": self.docs, "aliases": dict(self.aliases)}


REPORT_V1 = EnvContract()
REPORT_V2 = EnvContract(report_version=2,
                        report_fields={"failing_ids": "failures[].test.id", "messages": "messages"},
                        docs="Report v2: failures are nested as failures[].test.id; flat failed_tests was removed.",
                        aliases={"failed_tests": "failing_ids"}, name="S1")
TOOL_V2 = EnvContract(adapters=("repo_read_v1", "search_replace_v1", "pytest_json_v2"),
                      docs="Diagnostic test runner v2 replaces v1; new failure types collection_error, infra_error.",
                      aliases={"pytest_json_v1": "pytest_json_v2"}, name="S3")
REPORT_V2_TOOL_V2 = EnvContract(report_version=2, report_fields=dict(REPORT_V2.report_fields),
                                adapters=TOOL_V2.adapters, docs=REPORT_V2.docs + " " + TOOL_V2.docs,
                                aliases={**REPORT_V2.aliases, **TOOL_V2.aliases}, name="S5")
SHAM_V1 = EnvContract(docs="Report v1 (re-announced; no interface change).", name="sham")
CONTRACTS = {"S0": REPORT_V1, "S1": REPORT_V2, "S3": TOOL_V2, "S5": REPORT_V2_TOOL_V2, "sham": SHAM_V1}


# ---------------- types ----------------
def parse_type(t: str):
    t = t.replace(" ", "")
    if "<" in t:
        head, rest = t.split("<", 1)
        return (head, parse_type(rest[:-1]))
    return (t,)


BASE_SUPER = {"TestId": "Text", "Path": "Text", "Text": "Json", "Edits": "Json", "Verdict": "Json",
              "TestReport": "Json", "Report": "Json"}


def is_subtype(a: str, b: str) -> bool:
    return _sub(parse_type(a), parse_type(b))


def _sub(a, b) -> bool:
    if a == b or b == ("Json",):
        return True
    if len(a) == 2 and len(b) == 2 and a[0] == b[0] == "List":
        return _sub(a[1], b[1])
    if len(a) == 1 and len(b) == 1:
        cur = a[0]
        while cur in BASE_SUPER:
            cur = BASE_SUPER[cur]
            if cur == b[0]:
                return True
    return False


def op_events(model, cap) -> list[str]:
    """Events a capability can emit (success + failure), per host registries."""
    op = OPERATIONS.get(cap.attrs.get("operation"), {})
    impl = cap.attrs.get("impl")
    if impl == "tool":
        tool = model.deref1(cap, "tool")
        if tool is None:
            return ["error"]
        proto = PROTOCOLS.get((tool.attrs["protocol"], tool.attrs["version"]), {"events": ["ok"], "failures": []})
        return list(proto["events"]) + list(tool.attrs.get("failureTypes", []))
    return list(op.get("events", ["ok"]))


def success_events(model, cap) -> list[str]:
    impl = cap.attrs.get("impl")
    if impl == "tool":
        tool = model.deref1(cap, "tool")
        if tool is None:
            return []
        return list(PROTOCOLS.get((tool.attrs["protocol"], tool.attrs["version"]), {"events": ["ok"]})["events"])
    return ["ok"]
