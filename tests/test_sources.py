"""Feed parsing tests using local sample XML (no network)."""

from pathlib import Path

from digest.sources import parse_feed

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
