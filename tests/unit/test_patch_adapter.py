from mdahe.runtime.tools import Workspace, apply_edits, strip_line_numbers


def test_reindent_and_line_numbers(tmp_path):
    (tmp_path / "m.py").write_text("class A:\n    def f(self):\n        return 1\n\n    def g(self):\n        return 2\n")
    ws = Workspace(tmp_path)
    r = apply_edits(ws, [{"path": "m.py", "search": "def f(self):\n    return 1", "replace": "def f(self):\n    return 3"}])
    assert r["applied"] == ["m.py"]
    assert "        return 3" in (tmp_path / "m.py").read_text()
    r = apply_edits(ws, [{"path": "m.py", "search": "  5|     def g(self):\n  6|         return 2", "replace": "  5|     def g(self):\n  6|         return 4"}])
    assert r["applied"] == ["m.py"] and "return 4" in (tmp_path / "m.py").read_text()


def test_ambiguous_match_rejected(tmp_path):
    (tmp_path / "m.py").write_text("class A:\n    x = 1\nclass B:\n    x = 1\n")
    r = apply_edits(Workspace(tmp_path), [{"path": "m.py", "search": "x = 1", "replace": "x = 2"}])
    assert r["failed"] and (tmp_path / "m.py").read_text().count("x = 1") == 2


def test_tests_are_protected(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "t.py").write_text("a\n")
    r = apply_edits(Workspace(tmp_path), [{"path": "tests/t.py", "search": "a", "replace": "b"}])
    assert r["failed"][0]["reason"] == "blocked:protected"


def test_normalize_log_removes_durations():
    from mdahe.runtime.tools import normalize_log
    a = normalize_log("== 8 failed, 88 passed, 12 warnings in 1.39s == at 0x7f3a2b9c10d0")
    b = normalize_log("== 8 failed, 88 passed, 12 warnings in 1.42s == at 0x7f00aa001234")
    assert a == b


def test_test_source_extraction(tmp_path):
    from mdahe.runtime.interpreter import test_source
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "t.py").write_text("import pytest\n\nclass TestA:\n    @pytest.mark.parametrize('x', [1])\n    def test_f(self, x):\n        assert x == 2\n")
    src = test_source(tmp_path, "tests/t.py::TestA::test_f[1]")
    assert "parametrize" in src and "assert x == 2" in src
    assert test_source(tmp_path, "tests/t.py::TestA::missing") is None
