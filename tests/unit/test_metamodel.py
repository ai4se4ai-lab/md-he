from itertools import product

from mdahe.harness import HarnessArtifact
from mdahe.metamodel.ecore import from_xmi, save_ecore, to_xmi
from mdahe.metamodel.model import Obj, conformance
from mdahe.metamodel.spec import CLASSES, mask4_to_mask10


def test_h0_conforms(h0):
    assert conformance(h0) == []


def test_ecore_and_xmi_roundtrip(h0, tmp_path):
    save_ecore(tmp_path / "harness.ecore")
    assert "EClass" in (tmp_path / "harness.ecore").read_text()
    to_xmi(h0, tmp_path / "h0.xmi")
    assert from_xmi(tmp_path / "h0.xmi").canonical() == h0.canonical()


def test_dangling_reference_fails(h0):
    s = h0["State:Localize"]
    s.refs["capability"] = ["Capability:Deleted"]
    assert any("missing object" in d.message for d in conformance(h0))


def test_incompatible_reference_type_fails(h0):
    h0["State:Localize"].refs["capability"] = ["Tool:TestRunner"]
    assert any("expects Capability" in d.message for d in conformance(h0))


def test_multiplicity_and_enum(h0):
    h0["State:Localize"].attrs["kind"] = "maybe"
    h0["Workflow:Programmer"].refs["initial"] = []
    msgs = " ".join(d.message for d in conformance(h0))
    assert "is not StateKind" in msgs and "needs >= 1" in msgs


def test_uncontained_object_fails(h0):
    h0.add(Obj("Tool:Orphan", "Tool", {"name": "Orphan", "protocol": "x", "version": 1, "adapter": "a",
                                       "failureTypes": [], "permissions": []}))
    assert any("exactly one container" in d.message for d in conformance(h0))


def test_all_16_masks_build_identical_h0(h0):
    for bits in product("01", repeat=4):
        art = HarnessArtifact.from_model(h0, "".join(bits))
        assert art.build().canonical() == h0.canonical()


def test_mask_mapping_4_to_10():
    assert mask4_to_mask10("1000") == "1010000100"   # W,R,D behaviour
    assert mask4_to_mask10("0100") == "0001110000"   # P,X,K information
    assert mask4_to_mask10("0010") == "0100001000"   # C,U capability
    assert mask4_to_mask10("0001") == "0000000011"   # B,G operations
    assert mask4_to_mask10("1111") == "1" * 10


def test_every_class_has_dimension():
    assert all(c.dimension or c.name == "Harness" for c in CLASSES.values())
