import pytest

from mdahe.dsl.compiler import DSLError, compile_texts, parse_view
from mdahe.dsl.formatter import format_model

VALID = {
    "Behaviour": "harness T version 0\nworkflow W initial A {\n state A task cap C visits 2\n state S success\n state F failure\n A --ok--> S\n}\n",
    "Information": "schema R version 1 { field x : List<TestId> at \"x\" }\n",
    "Capability": "capability C op \"read_inputs\" builtin effects [] { out requirement : Text }\n",
    "Operations": "budget llm 1 tokens 10 tools 1 tests 0 wall 10 exhaust F {\n}\ngovernance permissions [read_repo] scope [\"**\", \"!tests/**\"] {\n}\n",
}


def test_valid_example_compiles():
    m = compile_texts(VALID)
    assert m["State:A"].attrs["maxVisits"] == 2
    assert m["State:A"].refs["capability"] == ["Capability:C"]


@pytest.mark.parametrize("view,text", [
    ("Behaviour", "harness T version 0\nworkflow W initial A { state A tsk }"),
    ("Capability", "capability C op read_inputs builtin {}"),
    ("Operations", "budget llm x"),
])
def test_rejected_examples(view, text):
    with pytest.raises(DSLError):
        parse_view(view, text)


def test_unresolved_name_is_error():
    bad = dict(VALID)
    bad["Behaviour"] = bad["Behaviour"].replace("cap C", "cap Missing")
    with pytest.raises(DSLError, match="unresolved"):
        compile_texts(bad)


def test_roundtrip_h0(h0):
    assert compile_texts(format_model(h0)).canonical() == h0.canonical()


def test_roundtrip_h3(chain):
    h3 = chain[3]
    assert compile_texts(format_model(h3)).canonical() == h3.canonical()


def test_effects_with_memory_reference(chain):
    h2 = chain[2]
    assert "read_memory:PassedTests" in h2["Capability:RegressionCheck"].attrs["effects"]
