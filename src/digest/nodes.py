"""LangGraph node factories.

Each factory captures injected dependencies (settings, source, llm) and
returns a node callable of (state) -> partial-state-update. Graph logic
never reads env directly (deps are injected in graph.py).
"""

from __future__ import annotations

import logging

from config.settings import Settings

from . import report
from .filters import filter_papers
from .sources import PaperSource
from .state import DigestState
from .summarizer import summarize_papers

logger = logging.getLogger(__name__)


def make_fetch_node(source: PaperSource, settings: Settings):
    def fetch_papers(state: DigestState) -> DigestState:
        run_date = state["run_date"]
        papers = source.fetch(settings.categories, run_date)
        logger.info("fetch: %d 篇候选（分类 %s）", len(papers), settings.categories)
        return {"raw_candidates": papers}

    return fetch_papers


def make_filter_node(settings: Settings):
    def filter_node(state: DigestState) -> DigestState:
        kept = filter_papers(
            state["raw_candidates"], settings.keyword_groups, top_n=settings.top_n
        )
        logger.info("filter: %d/%d 篇相关", len(kept), len(state["raw_candidates"]))
        return {"filtered_papers": kept}

    return filter_node


def make_summarize_node(llm):
    def summarize_node(state: DigestState) -> DigestState:
        summaries = summarize_papers(state["filtered_papers"], llm)
        logger.info("summarize: %d 篇已抽取", len(summaries))
        return {"summaries": summaries}

    return summarize_node


def make_assemble_node():
    def assemble_report(state: DigestState) -> DigestState:
        summaries = state.get("summaries", [])
        run_date = state["run_date"]
        md = report.build_markdown(summaries, run_date)
        txt = report.build_plaintext(summaries, run_date)
        # S0: deliver = print to stdout (no email/ilink yet).
        print(md)
        return {"report_markdown": md, "report_plaintext": txt}

    return assemble_report
