"""Unit tests for the pure keyword filter (no network / no LLM)."""

from digest.filters import filter_papers, score_paper, _build_patterns
from digest.schemas import Paper

KEYWORDS = {
    "agent": ["agent", "multi-agent", "tool use"],
    "rl": ["reinforcement learning", "RL", "PPO"],
    "harness": ["harness", "scaffolding"],
}


def _paper(pid: str, title: str, abstract: str = "") -> Paper:
    return Paper(
        arxiv_id=pid,
        title=title,
        abstract=abstract,
        link=f"https://arxiv.org/abs/{pid}",
        announced_date="2026-06-15",
    )


def test_hit_keeps_paper():
    papers = [_paper("1", "A study of agent frameworks")]
    assert len(filter_papers(papers, KEYWORDS)) == 1


def test_no_hit_drops_paper():
    papers = [_paper("1", "A study of protein folding in yeast")]
    assert filter_papers(papers, KEYWORDS) == []


def test_word_boundary_no_false_positive():
    # "RL" must not match inside "world"; "agent" must not match "agents'..."? -> it should match agent stem boundary
    papers = [_paper("1", "Understanding the world model", "purely about worlds")]
    assert filter_papers(papers, KEYWORDS) == []


def test_case_insensitive():
    papers = [_paper("1", "REINFORCEMENT LEARNING at scale")]
    assert len(filter_papers(papers, KEYWORDS)) == 1


def test_hyphen_and_space_flex():
    patterns = _build_patterns(KEYWORDS)
    # "multi-agent" keyword should match "multi agent" text and vice versa
    p1 = score_paper(_paper("1", "a multi agent system"), patterns)
    p2 = score_paper(_paper("2", "a multi-agent system"), patterns)
    assert p1.score > 0 and p2.score > 0


def test_abstract_is_searched():
    papers = [_paper("1", "Generic title", "we use PPO to optimize policies")]
    assert len(filter_papers(papers, KEYWORDS)) == 1


def test_score_counts_distinct_keywords():
    patterns = _build_patterns(KEYWORDS)
    r = score_paper(
        _paper("1", "agent with reinforcement learning", "uses a harness"), patterns
    )
    assert r.score == 3
    assert set(r.matched) == {"agent", "reinforcement learning", "harness"}


def test_top_n_truncation_and_ordering():
    papers = [
        _paper("low", "agent"),                                  # score 1
        _paper("high", "agent reinforcement learning harness"),  # score 3
        _paper("mid", "agent PPO"),                              # score 2
    ]
    kept = filter_papers(papers, KEYWORDS, top_n=2)
    assert [p.arxiv_id for p in kept] == ["high", "mid"]


def test_top_n_tie_keeps_feed_order():
    papers = [
        _paper("first", "agent"),
        _paper("second", "harness"),
    ]
    kept = filter_papers(papers, KEYWORDS, top_n=5)
    assert [p.arxiv_id for p in kept] == ["first", "second"]
