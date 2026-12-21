"""Parity of mdahe.benchmark.metrics.metrics_func with the pinned upstream function."""
import ast
import random

import pytest

from mdahe.benchmark.metrics import metrics_func
from mdahe.paths import UPSTREAM_DIR

SRC = UPSTREAM_DIR / "src" / "swe_ci" / "benchmark" / "summarize.py"


def upstream_metrics_func():
    if not SRC.exists():
        pytest.skip("pinned upstream checkout not present (run `mdahe benchmark prepare`)")
    tree = ast.parse(SRC.read_text())
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "metrics_func")
    ns: dict = {}
    # trusted pinned source (b2a0620); only the pure function is compiled, no imports executed
    exec(compile(ast.Module([fn], []), str(SRC), "exec"), ns)  # noqa: S102
    return ns["metrics_func"]


def test_worked_example():
    r = metrics_func(4, 8, [6, 5, 8], 4)
    assert r["EvoScore(γ=1)"] == pytest.approx((0.5 + 0.25 + 1 + 1) / 4) == pytest.approx(0.6875)
    assert (r["Resolved"], r["Zero_reg."], r["ZRR"]) == (1.0, 0.0, 0.0)


def test_boundary_cases():
    assert metrics_func(3, 5, [], 4)["EvoScore(γ=1)"] == 0              # empty -> padded with initial
    assert metrics_func(5, 5, [5, 5], 2)["Resolved"] == 1.0             # target == initial
    assert metrics_func(0, 4, [0, 2], 2)["EvoScore(γ=1)"] == pytest.approx(0.25)   # zero initial
    assert metrics_func(4, 8, [2], 1)["EvoScore(γ=1)"] == pytest.approx(-0.5)      # drop below baseline
    assert metrics_func(4, 8, [12], 1)["EvoScore(γ=1)"] == pytest.approx(1.0)      # over-target clipped
    assert metrics_func(4, 8, [5, 6, 7, 8, 8], 2)["Resolved"] == 0.0              # truncated to horizon


def test_randomized_parity():
    up = upstream_metrics_func()
    rng = random.Random(7)
    for _ in range(3000):
        init = rng.randint(0, 30)
        target = init + rng.randint(0, 30)
        seq = [rng.randint(-3, target + 5) for _ in range(rng.randint(0, 25))]
        h = rng.choice([None, 1, 5, 20, 30]) if seq else rng.choice([1, 5, 20])
        assert metrics_func(init, target, seq, h) == up(init, target, seq, h)
