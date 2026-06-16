"""Assemble PaperSummary list into markdown + plaintext digest.

Markdown groups papers by primary arXiv category; plaintext stays a flat,
IM-friendly list. (Direction-weighted grouping is an S4 concern.)
"""

from __future__ import annotations

from collections import OrderedDict

from .schemas import PaperSummary

_NO_CATEGORY = "其他"
_EMPTY_NOTICE = "今日无相关更新。"


def _primary_category(s: PaperSummary) -> str:
    return s.categories[0] if s.categories else _NO_CATEGORY


def _group_by_category(
    summaries: list[PaperSummary],
) -> "OrderedDict[str, list[PaperSummary]]":
    """Group by primary category, preserving first-appearance order."""
    groups: OrderedDict[str, list[PaperSummary]] = OrderedDict()
    for s in summaries:
        groups.setdefault(_primary_category(s), []).append(s)
    return groups


def build_markdown(summaries: list[PaperSummary], run_date: str) -> str:
    if not summaries:
        return f"# 论文日报 · {run_date}\n\n{_EMPTY_NOTICE}\n"
    lines = [f"# 论文日报 · {run_date}", "", f"今日相关论文 {len(summaries)} 篇。", ""]
    for category, items in _group_by_category(summaries).items():
        lines.append(f"## {category}（{len(items)} 篇）")
        lines.append("")
        for s in items:
            lines.append(f"### [{s.title}]({s.link})")
            lines.append("")
            lines.append(s.core_contribution)
            lines.append("")
    return "\n".join(lines)


def append_footer(
    markdown: str, plaintext: str, prefs_url: str, unsub_url: str
) -> tuple[str, str]:
    """Append the S6 self-service footer (preference + unsubscribe links).

    Pure string assembly — token signing happens upstream in the dispatch node
    so this stays presentation-only and easy to test.
    """
    md = (
        f"{markdown}\n\n---\n\n"
        f"[管理偏好]({prefs_url}) · [退订]({unsub_url})\n"
    )
    txt = (
        f"{plaintext}\n\n—\n"
        f"管理偏好：{prefs_url}\n"
        f"退订：{unsub_url}\n"
    )
    return md, txt


def build_plaintext(summaries: list[PaperSummary], run_date: str) -> str:
    if not summaries:
        return f"论文日报 · {run_date}\n\n{_EMPTY_NOTICE}"
    lines = [f"论文日报 · {run_date}（{len(summaries)} 篇）", ""]
    for i, s in enumerate(summaries, 1):
        lines.append(f"{i}. {s.title}")
        lines.append(f"   贡献：{s.core_contribution}")
        lines.append(f"   {s.link}")
        lines.append("")
    return "\n".join(lines)
