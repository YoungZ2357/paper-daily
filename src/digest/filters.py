"""Deterministic keyword filtering (pure functions, no network / no LLM).

S0: keep a paper if it hits any keyword in any group; score = number of
distinct keyword hits (used later for top-N truncation). Case-insensitive,
matched on word boundaries so "RL" does not match "world".

S4.1: weighted scoring + minimum-score threshold. Each matched keyword
contributes a weight (keyword override > group default > 1.0); a paper is
kept only when its weighted score is >= ``min_score``. This lets noisy
directions (e.g. "harness", whose terms are non-standard / generic) be
down-weighted so a lone weak hit is dropped unless a second signal supports
it. Defaults (no weights, ``min_score=1.0``) reproduce the S0 behaviour
exactly: weights are all 1.0, so the weighted score equals the hit count and
"keep if >= 1 hit" is unchanged.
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
    score: float               # weighted sum of distinct keyword hits
    matched: list[str]         # the keyword phrases that hit


def _build_patterns(
    keyword_groups: dict[str, list[str]],
) -> list[tuple[str, str, re.Pattern[str]]]:
    """Precompile keywords into ``(group, keyword, pattern)`` triples.

    The group name is carried so weights can be resolved per match.
    """
    patterns: list[tuple[str, str, re.Pattern[str]]] = []
    for group, keywords in keyword_groups.items():
        for kw in keywords:
            patterns.append((group, kw, _compile_keyword(kw)))
    return patterns


def _resolve_weight(
    group: str,
    keyword: str,
    group_weights: dict[str, float] | None,
    keyword_weights: dict[str, float] | None,
) -> float:
    """Weight for one matched keyword: keyword override > group > 1.0."""
    if keyword_weights and keyword in keyword_weights:
        return keyword_weights[keyword]
    if group_weights and group in group_weights:
        return group_weights[group]
    return 1.0


def score_paper(
    paper: Paper,
    patterns: list[tuple[str, str, re.Pattern[str]]],
    *,
    group_weights: dict[str, float] | None = None,
    keyword_weights: dict[str, float] | None = None,
) -> FilterResult:
    """Score one paper against precompiled keyword patterns.

    Score is the weighted sum over distinct matched keywords. With no
    weights supplied every weight is 1.0, so the score equals the hit count.
    """
    haystack = f"{paper.title}\n{paper.abstract}"
    matched: list[str] = []
    score = 0.0
    for group, kw, pat in patterns:
        if pat.search(haystack):
            matched.append(kw)
            score += _resolve_weight(group, kw, group_weights, keyword_weights)
    return FilterResult(paper=paper, score=score, matched=matched)


def filter_papers(
    papers: list[Paper],
    keyword_groups: dict[str, list[str]],
    top_n: int | None = None,
    *,
    group_weights: dict[str, float] | None = None,
    keyword_weights: dict[str, float] | None = None,
    min_score: float = 1.0,
) -> list[Paper]:
    """Filter to keyword-relevant papers, then truncate to top_n.

    A paper is kept when its weighted score is >= ``min_score``. Results are
    sorted by score (desc); ties keep original feed order (stable sort). If
    ``top_n`` is given, truncate to the first ``top_n`` after sorting.

    Defaults (no weights, ``min_score=1.0``) reproduce the S0 "keep if >= 1
    distinct hit" behaviour, since unweighted score == hit count.
    """
    patterns = _build_patterns(keyword_groups)
    scored = [
        score_paper(
            p,
            patterns,
            group_weights=group_weights,
            keyword_weights=keyword_weights,
        )
        for p in papers
    ]
    relevant = [r for r in scored if r.score >= min_score]
    relevant.sort(key=lambda r: r.score, reverse=True)  # stable: ties keep order
    if top_n is not None:
        relevant = relevant[:top_n]
    return [r.paper for r in relevant]
