"""Feed parsing tests using local sample XML (no network)."""

from pathlib import Path

import httpx
import pytest

from digest.schemas import Paper
from digest.sources import RssDailySource, merge_duplicates, parse_feed

FIXTURE = Path(__file__).parent / "fixtures" / "sample_arxiv_rss.xml"


def _papers():
    raw = FIXTURE.read_bytes()
    return parse_feed(raw, fallback_date="2026-06-15")


def test_parses_all_entries():
    assert len(_papers()) == 3


def test_arxiv_id_normalized_no_version():
    ids = {p.arxiv_id for p in _papers()}
    assert ids == {"2606.01234", "2606.05678", "2606.09999"}


def test_fields_populated():
    p = next(p for p in _papers() if p.arxiv_id == "2606.01234")
    assert p.title == "An Agentic Harness for Tool-Calling LLMs"
    assert "scaffolding" in p.abstract
    assert p.link == "https://arxiv.org/abs/2606.01234"
    assert "cs.AI" in p.categories
    assert p.announced_date == "2026-06-15"


def test_whitespace_collapsed():
    for p in _papers():
        assert "\n" not in p.abstract
        assert "  " not in p.title


def _p(arxiv_id, categories):
    return Paper(
        arxiv_id=arxiv_id,
        title="t",
        abstract="a",
        link=f"https://arxiv.org/abs/{arxiv_id}",
        categories=categories,
        announced_date="2026-06-15",
    )


def test_merge_duplicates_collapses_and_unions_categories():
    papers = [
        _p("2606.01234", ["cs.AI"]),
        _p("2606.05678", ["cs.LG"]),
        _p("2606.01234", ["cs.CL", "cs.AI"]),  # same id from another category feed
    ]
    merged = merge_duplicates(papers)
    assert [p.arxiv_id for p in merged] == ["2606.01234", "2606.05678"]
    # first-seen order preserved, new category appended, no duplicate
    assert merged[0].categories == ["cs.AI", "cs.CL"]


# --- retry / partial-success behavior (no real network or sleeps) ----------


@pytest.fixture
def no_sleep(monkeypatch):
    """Make retry backoff + polite interval instant during tests."""
    monkeypatch.setattr("digest.sources.time.sleep", lambda *_: None)


def _source(**kw):
    return RssDailySource(user_agent="test-agent", backoff_base_sec=0.0, **kw)


def _fake_get_factory(monkeypatch, behaviors):
    """Patch httpx.get; `behaviors[category]` is a list consumed per attempt.

    Each entry is an Exception to raise, an int status code, or bytes to return.
    """
    calls: dict[str, int] = {}

    def fake_get(url, **_):
        category = url.rstrip("/").rsplit("/", 1)[-1]
        idx = calls.get(category, 0)
        calls[category] = idx + 1
        step = behaviors[category][idx]
        if isinstance(step, Exception):
            raise step
        if isinstance(step, int):
            request = httpx.Request("GET", url)
            response = httpx.Response(step, request=request, content=b"")
            return response
        request = httpx.Request("GET", url)
        return httpx.Response(200, request=request, content=step)

    monkeypatch.setattr("digest.sources.httpx.get", fake_get)
    return calls


def test_retries_then_succeeds(monkeypatch, no_sleep):
    raw = FIXTURE.read_bytes()
    calls = _fake_get_factory(
        monkeypatch,
        {"cs.AI": [httpx.ConnectTimeout("timed out"), raw]},
    )
    papers = _source().fetch(["cs.AI"], run_date="2026-06-15")
    assert calls["cs.AI"] == 2  # one failure, one success
    assert len(papers) == 3


def test_failed_category_is_skipped_not_fatal(monkeypatch, no_sleep):
    raw = FIXTURE.read_bytes()
    timeout = httpx.ConnectTimeout("timed out")
    calls = _fake_get_factory(
        monkeypatch,
        {
            "cs.AI": [raw],  # succeeds first try
            "cs.SE": [timeout, timeout, timeout],  # exhausts all retries
        },
    )
    papers = _source(max_retries=3).fetch(["cs.AI", "cs.SE"], run_date="2026-06-15")
    assert calls["cs.SE"] == 3  # retried up to the limit
    assert len(papers) == 3  # cs.AI papers still returned despite cs.SE failing


def test_4xx_is_not_retried(monkeypatch, no_sleep):
    calls = _fake_get_factory(monkeypatch, {"cs.BAD": [404, 404, 404]})
    # 404 is non-transient: skipped after a single attempt, run survives.
    papers = _source().fetch(["cs.BAD"], run_date="2026-06-15")
    assert calls["cs.BAD"] == 1
    assert papers == []


def test_5xx_is_retried(monkeypatch, no_sleep):
    raw = FIXTURE.read_bytes()
    calls = _fake_get_factory(monkeypatch, {"cs.AI": [503, raw]})
    papers = _source().fetch(["cs.AI"], run_date="2026-06-15")
    assert calls["cs.AI"] == 2
    assert len(papers) == 3
