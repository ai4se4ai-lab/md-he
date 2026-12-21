"""Reproducible literature search: Scopus (Elsevier) and IEEE Xplore.

Credentials are read only from the process environment:
  ELSEVIER_API_KEY (alias ELS_API_KEY), IEEE_API_KEY (alias IEEE_XPLORE_API_KEY).
They are never written to disk, logs or caches.  Cached responses are keyed by
a hash of the query *without* the key, request URLs are redacted before any
logging, and exceptions are re-raised with redacted messages.

Usage:
  python literature/search.py run --queries literature/queries.yaml --out literature/results
  python literature/search.py dedupe --out literature/results
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

import httpx
import yaml

SCOPUS_URL = "https://api.elsevier.com/content/search/scopus"
IEEE_URL = "https://ieeexploreapi.ieee.org/api/v1/search/articles"
SCOPUS_ABS_URL = "https://api.elsevier.com/content/abstract/doi/"


def get_key(primary: str, alias: str) -> str | None:
    return os.environ.get(primary) or os.environ.get(alias) or None


def secrets() -> list[str]:
    return [v for v in (get_key("ELSEVIER_API_KEY", "ELS_API_KEY"), get_key("IEEE_API_KEY", "IEEE_XPLORE_API_KEY")) if v]


_PARAM = re.compile(r"(?i)(apikey|api_key|x-els-apikey|insttoken)=([^&\s\"']+)")
_HDR = re.compile(r"(?i)(x-els-apikey|x-els-insttoken|authorization)(['\"]?\s*[:=]\s*['\"]?)([^'\"\s,}]+)")


def redact(text: str) -> str:
    s = str(text)
    for v in secrets():
        s = s.replace(v, "[REDACTED]")
    s = _PARAM.sub(lambda m: f"{m.group(1)}=[REDACTED]", s)
    s = _HDR.sub(lambda m: f"{m.group(1)}{m.group(2)}[REDACTED]", s)
    return s


class RedactedError(RuntimeError):
    pass


def _get(url: str, params: dict, headers: dict, timeout: float = 60.0) -> dict:
    try:
        r = httpx.get(url, params=params, headers=headers, timeout=timeout)
    except httpx.HTTPError as e:
        raise RedactedError(redact(f"{type(e).__name__}: {e}")) from None
    if r.status_code != 200:
        raise RedactedError(redact(f"HTTP {r.status_code} from {url.split('?')[0]}: {r.text[:300]}"))
    return r.json()


def _cache_path(out: Path, source: str, query: str, start: int) -> Path:
    h = hashlib.sha256(f"{source}|{query}|{start}".encode()).hexdigest()[:24]
    return out / "cache" / source / f"{h}.json"


def scopus(query: str, out: Path, max_results: int = 200) -> list[dict]:
    key = get_key("ELSEVIER_API_KEY", "ELS_API_KEY")
    if not key:
        raise RedactedError("ELSEVIER_API_KEY not set (BLOCKED)")
    recs, start = [], 0
    while start < max_results:
        cp = _cache_path(out, "scopus", query, start)
        if cp.exists():
            d = json.loads(cp.read_text())
        else:
            d = _get(SCOPUS_URL, {"query": query, "start": start, "count": 25, "view": "STANDARD"},
                     {"X-ELS-APIKey": key, "Accept": "application/json"})
            cp.parent.mkdir(parents=True, exist_ok=True)
            cp.write_text(redact(json.dumps(d)))
            time.sleep(0.2)
        entries = d.get("search-results", {}).get("entry", [])
        if not entries or "error" in entries[0]:
            break
        for e in entries:
            recs.append({"source": "scopus", "title": e.get("dc:title", ""), "doi": e.get("prism:doi"),
                         "year": (e.get("prism:coverDate") or "")[:4], "venue": e.get("prism:publicationName", ""),
                         "authors": e.get("dc:creator", ""), "cited_by": int(e.get("citedby-count") or 0),
                         "eid": e.get("eid"), "query": query})
        total = int(d.get("search-results", {}).get("opensearch:totalResults", 0))
        start += 25
        if start >= total:
            break
    return recs


def ieee(query: str, out: Path, max_results: int = 200) -> list[dict]:
    key = get_key("IEEE_API_KEY", "IEEE_XPLORE_API_KEY")
    if not key:
        raise RedactedError("IEEE_API_KEY not set (BLOCKED)")
    recs, start = [], 1
    while start <= max_results:
        cp = _cache_path(out, "ieee", query, start)
        if cp.exists():
            d = json.loads(cp.read_text())
        else:
            d = _get(IEEE_URL, {"querytext": query, "start_record": start, "max_records": 50, "apikey": key,
                                "format": "json"}, {"Accept": "application/json"})
            cp.parent.mkdir(parents=True, exist_ok=True)
            cp.write_text(redact(json.dumps(d)))
            time.sleep(0.3)
        arts = d.get("articles", [])
        for a in arts:
            recs.append({"source": "ieee", "title": a.get("title", ""), "doi": a.get("doi"),
                         "year": str(a.get("publication_year", "")), "venue": a.get("publication_title", ""),
                         "authors": "; ".join(x.get("full_name", "") for x in a.get("authors", {}).get("authors", [])),
                         "cited_by": int(a.get("citing_paper_count") or 0), "query": query})
        if len(arts) < 50:
            break
        start += 50
    return recs


def ieee_abstracts_from_cache(out: Path) -> dict[str, str]:
    """IEEE search responses already carry abstracts; index them by lower-case DOI."""
    res = {}
    for f in (out / "cache" / "ieee").glob("*.json"):
        for a in json.loads(f.read_text()).get("articles", []):
            if a.get("doi") and a.get("abstract"):
                res[a["doi"].lower()] = a["abstract"]
    return res


def scopus_abstract(doi: str, out: Path) -> str | None:
    """doi may also be given as 'eid:<scopus eid>'."""
    key = get_key("ELSEVIER_API_KEY", "ELS_API_KEY")
    if not key:
        raise RedactedError("ELSEVIER_API_KEY not set (BLOCKED)")
    cp = _cache_path(out, "scopus_abstract", doi.lower(), 0)
    if cp.exists():
        d = json.loads(cp.read_text())
    else:
        url = (SCOPUS_ABS_URL.replace("/doi/", "/eid/") + doi[4:]) if doi.startswith("eid:") else SCOPUS_ABS_URL + doi
        d = _get(url, {}, {"X-ELS-APIKey": key, "Accept": "application/json"})
        cp.parent.mkdir(parents=True, exist_ok=True)
        cp.write_text(redact(json.dumps(d)))
        time.sleep(0.2)
    core = d.get("abstracts-retrieval-response", {}).get("coredata", {})
    return core.get("dc:description")


OPENALEX_URL = "https://api.openalex.org/works"


def openalex_abstract(doi: str | None, title: str, out: Path) -> str | None:
    """Public OpenAlex index (no key, generic client); abstracts come as an inverted index."""
    q = f"doi:{doi.lower()}" if doi else f"title:{title}"
    cp = _cache_path(out, "openalex", q, 0)
    if cp.exists():
        d = json.loads(cp.read_text())
    else:
        try:
            if doi:
                r = httpx.get(f"{OPENALEX_URL}/doi:{doi}", timeout=30, headers={"User-Agent": "literature-search/1.0"})
                d = r.json() if r.status_code == 200 else {}
            else:
                r = httpx.get(OPENALEX_URL, params={"filter": f"title.search:{title[:200]}", "per-page": 1},
                              timeout=30, headers={"User-Agent": "literature-search/1.0"})
                res = r.json().get("results", []) if r.status_code == 200 else []
                d = res[0] if res and norm_title(res[0].get("title") or "") == norm_title(title) else {}
        except httpx.HTTPError:
            return None
        cp.parent.mkdir(parents=True, exist_ok=True)
        cp.write_text(json.dumps(d))
        time.sleep(0.15)
    inv = d.get("abstract_inverted_index") or {}
    if not inv:
        return None
    pos = sorted((i, w) for w, idx in inv.items() for i in idx)
    return " ".join(w for _, w in pos)


def abstracts(dois: list[str], out: Path, titles: dict | None = None) -> dict:
    """Fetch abstracts for a screened shortlist (IEEE from cache, Scopus via Abstract Retrieval)."""
    have = ieee_abstracts_from_cache(out)
    rows, log = [], []
    for doi in dois:
        a, src = have.get(doi.lower()), "ieee"
        if not a:
            try:
                a, src = scopus_abstract(doi, out), "scopus"
            except RedactedError as e:
                a, src = None, "scopus-error"
        if not a:
            t = (titles or {}).get(doi, "")
            a, src = openalex_abstract(None if doi.startswith("eid:") else doi, t, out), "openalex"
        rows.append({"doi": doi, "abstract_source": src, "abstract": a})
        log.append({"doi": doi, "status": "ok" if a else "no abstract"})
    (out / "abstracts.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    return {"n": len(rows), "with_abstract": sum(bool(r["abstract"]) for r in rows), "log": log}


def norm_title(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


def dedupe(recs: list[dict]) -> list[dict]:
    seen, out = {}, []
    for r in recs:
        k = (r.get("doi") or "").lower() or norm_title(r["title"])
        if k in seen:
            seen[k]["sources"] = sorted(set(seen[k]["sources"]) | {r["source"]})
            continue
        r = {**r, "sources": [r["source"]]}
        seen[k] = r
        out.append(r)
    return out


def run(queries_file: Path, out: Path) -> dict:
    q = yaml.safe_load(Path(queries_file).read_text())
    out.mkdir(parents=True, exist_ok=True)
    allrecs, log = [], []
    for item in q["queries"]:
        for src, fn, field in (("scopus", scopus, "scopus"), ("ieee", ieee, "ieee")):
            if field not in item:
                continue
            try:
                r = fn(item[field], out, item.get("max", 200))
                log.append({"id": item["id"], "source": src, "n": len(r), "status": "ok"})
                allrecs += [{**x, "query_id": item["id"]} for x in r]
            except RedactedError as e:
                log.append({"id": item["id"], "source": src, "n": 0, "status": redact(str(e))})
    recs = dedupe(allrecs)
    (out / "records.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs))
    (out / "search_log.json").write_text(json.dumps({"date": time.strftime("%Y-%m-%d"), "log": log,
                                                     "raw": len(allrecs), "unique": len(recs)}, indent=2))
    return {"raw": len(allrecs), "unique": len(recs), "log": log}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "abstracts"])
    ap.add_argument("--shortlist", default=str(Path(__file__).with_name("shortlist.json")))
    ap.add_argument("--queries", default=str(Path(__file__).with_name("queries.yaml")))
    ap.add_argument("--out", default=str(Path(__file__).with_name("results")))
    a = ap.parse_args()
    try:
        if a.cmd == "abstracts":
            dois = [r.get("doi") or f"eid:{r['eid']}" for r in json.loads(Path(a.shortlist).read_text())
                    if r.get("doi") or r.get("eid")]
            sl = json.loads(Path(a.shortlist).read_text())
            titles = {(r.get("doi") or f"eid:{r['eid']}"): r["title"] for r in sl}
            print(json.dumps(abstracts(dois, Path(a.out), titles), indent=2))
        else:
            print(json.dumps(run(Path(a.queries), Path(a.out)), indent=2))
    except Exception as e:  # never print an unredacted trace
        print(redact(f"{type(e).__name__}: {e}"), file=sys.stderr)
        sys.exit(1)
