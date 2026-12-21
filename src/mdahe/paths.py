"""Repository-relative paths (the package is used as an editable install)."""
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
LANG_DIR = REPO / "languages"
RULES_DIR = REPO / "rules"
METAMODEL_DIR = REPO / "metamodel"
EXPERIMENTS_DIR = REPO / "experiments"
ARTIFACTS_DIR = REPO / "artifacts"
FIXTURES_DIR = REPO / "src" / "mdahe" / "fixtures"
HARNESS_DIR = REPO / "harnesses"
UPSTREAM_DIR = REPO / "third_party" / "swe-ci-upstream"
DATA_DIR = REPO / "data" / "swe-ci"
