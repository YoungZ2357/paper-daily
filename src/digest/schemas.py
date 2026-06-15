"""Shared Pydantic data models (see tasks/00-overview.md §4)."""

from __future__ import annotations

import re

from pydantic import BaseModel, Field

_VERSION_SUFFIX = re.compile(r"v\d+$")


def normalize_arxiv_id(raw: str) -> str:
    """Strip URL prefix and trailing version (vN) to get a stable dedup key.

    Examples
    --------
    >>> normalize_arxiv_id("http://arxiv.org/abs/2401.12345v2")
    '2401.12345'
    >>> normalize_arxiv_id("oai:arXiv.org:2401.12345")
    '2401.12345'
    """
    ident = raw.strip()
    # Drop any URL / OAI prefix, keep the last path-ish segment.
    ident = ident.rsplit("/", 1)[-1]
    ident = ident.rsplit(":", 1)[-1]
    ident = _VERSION_SUFFIX.sub("", ident)
    return ident


class Paper(BaseModel):
    """A single arXiv candidate paper (from a PaperSource)."""

    arxiv_id: str  # normalized (no version suffix) — used as dedup key
    title: str
    authors: list[str] = Field(default_factory=list)
    abstract: str
    link: str
    categories: list[str] = Field(default_factory=list)
    announced_date: str  # arXiv announcement day (YYYY-MM-DD), not local date


class PaperSummary(BaseModel):
    """LLM-extracted core contribution for one paper."""

    arxiv_id: str
    title: str
    link: str
    categories: list[str] = Field(default_factory=list)
    core_contribution: str  # 1–3 句中文核心贡献
