"""Paper sources (Strategy pattern).

PaperSource is the abstract interface; RssDailySource is the default for
"today's new papers" via arXiv RSS/Atom feeds. ApiSearchSource (search API,
backup) is deferred to S4.

Polite crawling: custom User-Agent + >=3s between per-category requests
(see tasks/00-overview.md §7).
"""

from __future__ import annotations

import logging
import random
import time
from abc import ABC, abstractmethod

import feedparser
import httpx

from .schemas import Paper, normalize_arxiv_id

logger = logging.getLogger(__name__)

# Current endpoint; verify against info.arxiv.org/help/rss.html (changes over time).
RSS_ENDPOINT = "https://rss.arxiv.org/rss/{category}"
# Base polite gap between per-category requests; a random jitter (0..JITTER) is
# added on top. Datacenter/VPS IPs get throttled harder than home connections,
# so we space requests out more and vary the timing to dodge burst detection.
MIN_REQUEST_INTERVAL_SEC = 5.0
REQUEST_JITTER_SEC = 3.0
# A single category's transient failure (ConnectTimeout etc. from the arXiv edge
# silently dropping SYNs) should be retried, then skipped — never abort the run.
MAX_RETRIES = 3
RETRY_BACKOFF_BASE_SEC = 2.0


class PaperSource(ABC):
    """Abstract source of candidate papers."""

    @abstractmethod
    def fetch(self, categories: list[str], run_date: str) -> list[Paper]:
        """Return candidate papers for the given categories / announcement day."""
        raise NotImplementedError


class RssDailySource(PaperSource):
    """Fetch today's new papers from arXiv per-category RSS feeds."""

    def __init__(
        self,
        user_agent: str,
        *,
        endpoint: str = RSS_ENDPOINT,
        min_interval_sec: float = MIN_REQUEST_INTERVAL_SEC,
        jitter_sec: float = REQUEST_JITTER_SEC,
        timeout_sec: float = 30.0,
        max_retries: int = MAX_RETRIES,
        backoff_base_sec: float = RETRY_BACKOFF_BASE_SEC,
    ) -> None:
        self._user_agent = user_agent
        self._endpoint = endpoint
        self._min_interval = min_interval_sec
        self._jitter = jitter_sec
        self._timeout = timeout_sec
        self._max_retries = max_retries
        self._backoff_base = backoff_base_sec

    def fetch(self, categories: list[str], run_date: str) -> list[Paper]:
        papers: list[Paper] = []
        for i, category in enumerate(categories):
            if i > 0:
                # polite crawling: base gap + jitter, varied per request
                time.sleep(self._min_interval + random.uniform(0, self._jitter))
            try:
                raw = self._fetch_category(category)
            except httpx.HTTPError as exc:
                # One category failing (e.g. the arXiv edge throttling this IP)
                # must not sink the whole run — skip it and keep what we have.
                logger.warning("fetch: 跳过分类 %s（重试后仍失败: %s）", category, exc)
                continue
            papers.extend(parse_feed(raw, fallback_date=run_date))
        return merge_duplicates(papers)

    def _fetch_category(self, category: str) -> bytes:
        url = self._endpoint.format(category=category)
        headers = {"User-Agent": self._user_agent}
        last_exc: httpx.HTTPError | None = None
        for attempt in range(self._max_retries):
            try:
                resp = httpx.get(
                    url, headers=headers, timeout=self._timeout, follow_redirects=True
                )
                resp.raise_for_status()
                return resp.content
            except (httpx.TransportError, httpx.HTTPStatusError) as exc:
                # Retry transient failures (connect/read timeouts, network errors,
                # 5xx); let 4xx (e.g. a bad category) propagate immediately.
                if (
                    isinstance(exc, httpx.HTTPStatusError)
                    and exc.response.status_code < 500
                ):
                    raise
                last_exc = exc
                if attempt + 1 < self._max_retries:
                    delay = self._backoff_base * (2**attempt) + random.uniform(0, 1)
                    logger.warning(
                        "fetch: %s 第 %d/%d 次失败（%s），%.1fs 后重试",
                        category,
                        attempt + 1,
                        self._max_retries,
                        exc,
                        delay,
                    )
                    time.sleep(delay)
        assert last_exc is not None  # loop ran at least once and never returned
        raise last_exc


def parse_feed(raw: bytes | str, *, fallback_date: str) -> list[Paper]:
    """Parse an arXiv RSS/Atom feed into Paper objects (pure, no network).

    Kept module-level so tests can feed local sample XML without hitting the
    network (see tests/test_sources.py).
    """
    parsed = feedparser.parse(raw)
    papers: list[Paper] = []
    for entry in parsed.entries:
        raw_id = entry.get("id") or entry.get("link", "")
        arxiv_id = normalize_arxiv_id(raw_id)
        if not arxiv_id:
            continue

        authors = [a.get("name", "") for a in entry.get("authors", []) if a.get("name")]

        categories = [t.get("term", "") for t in entry.get("tags", []) if t.get("term")]
        if not categories and entry.get("arxiv_primary_category"):
            term = entry["arxiv_primary_category"].get("term")
            if term:
                categories = [term]

        announced = _entry_date(entry) or fallback_date

        papers.append(
            Paper(
                arxiv_id=arxiv_id,
                title=_clean(entry.get("title", "")),
                authors=authors,
                abstract=_clean(entry.get("summary", "")),
                link=entry.get("link", "") or f"https://arxiv.org/abs/{arxiv_id}",
                categories=categories,
                announced_date=announced,
            )
        )
    return papers


def merge_duplicates(papers: list[Paper]) -> list[Paper]:
    """Collapse same-day cross-category duplicates by arxiv_id (pure).

    A paper can appear in several category feeds; we keep the first occurrence
    and union its categories (preserving first-seen order), so the candidate
    pool holds one entry per arxiv_id.
    """
    merged: dict[str, Paper] = {}
    for p in papers:
        existing = merged.get(p.arxiv_id)
        if existing is None:
            merged[p.arxiv_id] = p.model_copy(deep=True)
            continue
        for cat in p.categories:
            if cat not in existing.categories:
                existing.categories.append(cat)
    return list(merged.values())


def _entry_date(entry) -> str | None:
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if parsed:
        return time.strftime("%Y-%m-%d", parsed)
    return None


def _clean(text: str) -> str:
    """Collapse whitespace; arXiv abstracts often carry hard line breaks."""
    return " ".join(text.split())
