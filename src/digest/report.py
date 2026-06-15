"""Assemble PaperSummary list into markdown + plaintext digest.

S0 keeps it simple: a flat list. S1 groups by direction/category.
"""

from __future__ import annotations

from .schemas import PaperSummary


def build_markdown(summaries: list[PaperSummary], run_date: str) -> str:
    lines = [f"# 论文日报 · {run_date}", "", f"今日相关论文 {len(summaries)} 篇。", ""]
    for i, s in enumerate(summaries, 1):
        cats = ", ".join(s.categories) if s.categories else "—"
        lines.append(f"## {i}. {s.title}")
        lines.append("")
        lines.append(f"- **核心贡献**：{s.core_contribution}")
        lines.append(f"- **分类**：{cats}")
        lines.append(f"- **链接**：{s.link}")
        lines.append("")
    return "\n".join(lines)


def build_plaintext(summaries: list[PaperSummary], run_date: str) -> str:
    lines = [f"论文日报 · {run_date}（{len(summaries)} 篇）", ""]
    for i, s in enumerate(summaries, 1):
        lines.append(f"{i}. {s.title}")
        lines.append(f"   贡献：{s.core_contribution}")
        lines.append(f"   {s.link}")
        lines.append("")
    return "\n".join(lines)
