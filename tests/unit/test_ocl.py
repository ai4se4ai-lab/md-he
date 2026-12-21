import pytest

from mdahe.ocl import OCLUnsupported, evaluate, parse, parse_invariants


@pytest.mark.parametrize("expr", [
    "self.name.toUpper()", "Set{1,2}", "let x = 1 in x", "self->iterate(a; b = 0 | b)", "if true then 1 else 2 endif",
])
def test_unsupported_rejected(expr):
    with pytest.raises(OCLUnsupported):
        parse(expr)


def test_navigation_and_iterators(h0):
    wf = h0["Workflow:Programmer"]
    assert evaluate(h0, "self.states->size()", {"self": wf}) == 8
    assert evaluate(h0, "self.states->exists(s | s.kind = 'success')", {"self": wf}) is True
    assert evaluate(h0, "State.allInstances()->select(s | s.kind = 'task')->size()", {}) == 6
    assert evaluate(h0, "self.initial.capability.name", {"self": wf}) == "ReadInputs"
    assert evaluate(h0, "self.initial.prompt.oclIsUndefined()", {"self": wf}) is True


def test_invariant_file_parses():
    from mdahe.paths import METAMODEL_DIR
    invs = parse_invariants((METAMODEL_DIR / "constraints" / "harness.ocl").read_text())
    assert len(invs) >= 25
