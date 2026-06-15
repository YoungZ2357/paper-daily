"""Deterministic keyword filtering (pure functions, no network / no LLM).

S0: keep a paper if it hits any keyword in any group; score = number of
distinct keyword hits (used later for top-N truncation). Case-insensitive,
matched on word boundaries so "RL" does not match "world".
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .schemas import Paper


def _compile_keyword(keyword: str) -> re.Pattern[str]:
    """Build a case-insensitive, word-boundary regex for one keyword phrase.

    Internal whitespace is treated flexibly (one-or-more spaces / hyphen),
    so "multi agent", "multi-agent" and "multi  agent" all match.
    """
    tokens = re.split(r"[\s-]+", keyword.strip())
    body = r"[\s-]+".join(re.escape(tok) for tok in tokens if tok)
    return re.compile(rf"(?<!\w){body}(?!\w)", re.IGNORECASE)


@dataclass(frozen=True)
class FilterResult:
    paper: Paper
    score: int                 # number of distinct keyword hits
    matched: list[str]         # the keyword phrases that hit


def _build_patterns(
    keyword_groups: dict[str, list[str]],
) -> list[tuple[str, re.Pattern[str]]]:
    patterns: list[tuple[str, re.Pattern[str]]] = []
    for keywords in keyword_groups.values():
        for kw in keywords:
            patterns.append((kw, _compile_keyword(kw)))
    return patterns


def score_paper(
    paper: Paper,
    patterns: list[tuple[str, re.Pattern[str]]],
) -> FilterResult:
    """Score one paper against precompiled keyword patterns."""
    haystack = f"{paper.title}\n{paper.abstract}"
    matched = [kw for kw, pat in patterns if pat.search(haystack)]
    return FilterResult(paper=paper, score=len(matched), matched=matched)


def filter_papers(
    papers: list[Paper],
    keyword_groups: dict[str, list[str]],
    top_n: int | None = None,
) -> list[Paper]:
    """Filter to keyword-relevant papers, then truncate to top_n.

    Returns papers sorted by relevance score (desc); ties keep original
    feed order (stable sort). If ``top_n`` is given, truncate to the first
    ``top_n`` after sorting.
    """
    patterns = _build_patterns(keyword_groups)
    scored = [score_paper(p, patterns) for p in papers]
    relevant = [r for r in scored if r.score > 0]
    relevant.sort(key=lambda r: r.score, reverse=True)  # stable: ties keep order
    if top_n is not None:
        relevant = relevant[:top_n]
    return [r.paper for r in relevant]
