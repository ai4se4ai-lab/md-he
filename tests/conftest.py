import sys
from pathlib import Path

import pytest

from mdahe.dsl.compiler import load_dir
from mdahe.paths import REPO, RULES_DIR
from mdahe.rewrite.engine import RuleLibrary, apply_composite


@pytest.fixture(scope="session")
def lib():
    return RuleLibrary(RULES_DIR)


@pytest.fixture()
def h0():
    return load_dir(REPO / "harnesses" / "programmer" / "H0")


@pytest.fixture()
def chain(h0, lib):
    """H0..H3 of the running example produced by the rule library."""
    h1 = apply_composite(h0, lib, "RegressionEvidence", {}).model
    h2 = apply_composite(h1, lib, "RegressionAwareValidation", {}).model
    h3 = apply_composite(h2, lib, "ReportSchemaMigration", {}).model
    return h0, h1, h2, h3


@pytest.fixture(scope="session")
def python():
    return sys.executable
