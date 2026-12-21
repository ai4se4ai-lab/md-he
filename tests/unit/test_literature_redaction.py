import importlib.util
from pathlib import Path

import httpx
import pytest

spec = importlib.util.spec_from_file_location("litsearch", Path(__file__).parents[2] / "literature" / "search.py")
lit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lit)

DUMMY_E, DUMMY_I = "dummyELSkey0123456789abcdef", "dummyIEEEkey9876543210"


@pytest.fixture(autouse=True)
def creds(monkeypatch):
    monkeypatch.setenv("ELSEVIER_API_KEY", DUMMY_E)
    monkeypatch.setenv("IEEE_API_KEY", DUMMY_I)


def test_redacts_values_params_and_headers():
    s = (f"GET https://ieeexploreapi.ieee.org/api/v1/search/articles?querytext=x&apikey={DUMMY_I}&format=json "
         f"headers={{'X-ELS-APIKey': '{DUMMY_E}'}} other=apikey=abc123")
    r = lit.redact(s)
    assert DUMMY_E not in r and DUMMY_I not in r and "abc123" not in r
    assert "apikey=[REDACTED]" in r


def test_aliases(monkeypatch):
    monkeypatch.delenv("IEEE_API_KEY")
    monkeypatch.setenv("IEEE_XPLORE_API_KEY", "aliasvalue123456")
    assert lit.get_key("IEEE_API_KEY", "IEEE_XPLORE_API_KEY") == "aliasvalue123456"
    assert "aliasvalue123456" not in lit.redact("key aliasvalue123456")


def test_error_paths_and_cache_are_redacted(tmp_path, monkeypatch):
    def fake_get(url, params=None, headers=None, timeout=None):
        req = httpx.Request("GET", url, params=params, headers=headers)
        raise httpx.ConnectError(f"failed {req.url} {headers}", request=req)
    monkeypatch.setattr(lit.httpx, "get", fake_get)
    with pytest.raises(lit.RedactedError) as e:
        lit.ieee("q", tmp_path)
    assert DUMMY_I not in str(e.value) and DUMMY_E not in str(e.value)
    with pytest.raises(lit.RedactedError) as e:
        lit.scopus("q", tmp_path)
    assert DUMMY_E not in str(e.value)

    class R:
        status_code = 200
        def json(self):
            return {"articles": [{"title": "T", "doi": "10.1/x", "publication_year": 2025,
                                  "note": f"echo apikey={DUMMY_I}"}]}
    monkeypatch.setattr(lit.httpx, "get", lambda *a, **k: R())
    lit.ieee("q2", tmp_path)
    for p in tmp_path.rglob("*.json"):
        t = p.read_text()
        assert DUMMY_I not in t and DUMMY_E not in t


def test_missing_credentials_blocked(monkeypatch, tmp_path):
    monkeypatch.delenv("ELSEVIER_API_KEY")
    with pytest.raises(lit.RedactedError, match="BLOCKED"):
        lit.scopus("q", tmp_path)
