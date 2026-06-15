"""Assemble, compile and run the LangGraph digest pipeline.

S0 linear graph:
    fetch_papers -> filter_papers -> summarize_papers -> assemble_report
(Conditional empty-result edge, dedup/persist and real delivery come later.)
"""

from __future__ import annotations

import time

from langgraph.graph import END, START, StateGraph

from config.settings import Settings, build_llm, build_notifiers

from . import nodes
from .sources import RssDailySource
from .state import DigestState


def build_graph(settings: Settings):
    source = RssDailySource(user_agent=settings.user_agent)
    llm = build_llm(settings)
    notifiers = build_notifiers(settings)

    g = StateGraph(DigestState)
    g.add_node("fetch_papers", nodes.make_fetch_node(source, settings))
    g.add_node("filter_papers", nodes.make_filter_node(settings))
    g.add_node("summarize_papers", nodes.make_summarize_node(llm))
    g.add_node("assemble_report", nodes.make_assemble_node())
    g.add_node("deliver", nodes.make_deliver_node(notifiers))

    g.add_edge(START, "fetch_papers")
    g.add_edge("fetch_papers", "filter_papers")
    g.add_edge("filter_papers", "summarize_papers")
    g.add_edge("summarize_papers", "assemble_report")
    g.add_edge("assemble_report", "deliver")
    g.add_edge("deliver", END)

    return g.compile()


def run(settings: Settings, run_date: str | None = None) -> DigestState:
    """Run the pipeline once. run_date anchors to arXiv announcement day;
    defaults to local date when not provided."""
    run_date = run_date or time.strftime("%Y-%m-%d")
    app = build_graph(settings)
    return app.invoke({"run_date": run_date})
