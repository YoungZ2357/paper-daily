"""LangGraph node factories.

Each factory captures injected dependencies (settings, source, llm) and
returns a node callable of (state) -> partial-state-update. Graph logic
never reads env directly (deps are injected in graph.py).
"""

from __future__ import annotations

import logging
import tempfile
from pathlib import Path

from config.settings import Settings

from . import report
from .filters import filter_papers
from .notifiers import Notifier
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
        logger.info("assemble: 日报 %d 篇", len(summaries))
        return {"report_markdown": md, "report_plaintext": txt}

    return assemble_report


def make_deliver_node(notifiers: list[tuple[str, Notifier]]):
    """Deliver the digest over each channel, isolating per-channel failures.

    The full markdown report is written to a temp file and offered as an
    attachment; channels that don't use it (email embeds the report) ignore it.
    """

    def deliver(state: DigestState) -> DigestState:
        run_date = state["run_date"]
        subject = f"论文日报 · {run_date}"
        markdown = state["report_markdown"]
        plaintext = state["report_plaintext"]

        attachment_path = _write_report_file(markdown, run_date)

        status: dict[str, str] = {}
        for name, notifier in notifiers:
            try:
                notifier.send(
                    subject=subject,
                    markdown=markdown,
                    plaintext=plaintext,
                    attachment_path=attachment_path,
                )
                status[name] = "ok"
                logger.info("deliver[%s]: ok", name)
            except Exception as exc:  # isolate: one channel must not block another
                status[name] = f"err:{exc}"
                logger.error("deliver[%s]: 失败 %s", name, exc)

        if not notifiers:
            logger.warning("deliver: 未配置任何投递渠道（检查 SMTP / ClawBot 配置）")
        return {"delivery_status": status}

    return deliver


def _write_report_file(markdown: str, run_date: str) -> str:
    path = Path(tempfile.gettempdir()) / f"paper-daily-{run_date}.md"
    path.write_text(markdown, encoding="utf-8")
    return str(path)
