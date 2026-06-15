"""LangGraph state (see tasks/00-overview.md §4)."""

from __future__ import annotations

from typing import TypedDict

from .schemas import Paper, PaperSummary


class DigestState(TypedDict, total=False):
    run_date: str                    # anchored to arXiv announcement day
    raw_candidates: list[Paper]      # fetch output
    filtered_papers: list[Paper]     # filter output
    summaries: list[PaperSummary]    # summarize output
    report_markdown: str
    report_plaintext: str
    delivery_status: dict            # {"email": "ok"/"err:...", "ilink": ...}
