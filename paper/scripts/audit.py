"""Offline audit: claims ledger rows reference existing files; no credential-like strings in paper/."""
import csv, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; REPO = ROOT.parent
errs = []
for row in csv.DictReader(open(ROOT / "audit" / "claims.csv")):
    src = row["source"]
    if not src.startswith(("arXiv", "doi:", "http")) and not (REPO / src.split("#")[0]).exists():
        errs.append(f"{row['id']}: missing source {src}")
pat = re.compile(r"(?i)(apikey|api_key)\s*[=:]\s*[A-Za-z0-9]{12,}|[0-9a-f]{32}")
for p in ROOT.rglob("*"):
    if p.is_file() and p.suffix in {".tex", ".bib", ".csv", ".md", ".py", ".json"} and pat.search(p.read_text(errors="ignore")):
        errs.append(f"possible credential in {p.relative_to(ROOT)}")
print("\n".join(errs) or "audit ok"); sys.exit(1 if errs else 0)
