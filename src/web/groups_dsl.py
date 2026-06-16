"""Lightweight text DSL for editing keyword groups in the preference form (S6.1).

Format::

    # agent 1.0          <- group header: '#' + name + optional trailing weight
    agent
    multi-agent

    # rl 0.8
    reinforcement learning

Rules: a '#' line opens a group; if its last token parses as a float (and a
name remains), that's the group weight, else weight defaults to 1.0 and the
whole remainder is the name (so names may contain spaces, e.g. "# agent loop").
Non-empty, non-'#' lines are keywords for the current group; keywords before
any header fall into a "默认" group. Blank lines are ignored.

Pure functions — no I/O — so they unit-test trivially and keep the channel-
agnostic core (PreferenceStore.apply) free of presentation concerns.
"""

from __future__ import annotations

from digest.schemas import KeywordGroup

_DEFAULT_GROUP = "默认"


def parse_groups(text: str) -> list[KeywordGroup]:
    groups: list[KeywordGroup] = []
    current: KeywordGroup | None = None

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            name, weight = _parse_header(line[1:].strip())
            current = KeywordGroup(name=name, keywords=[], weight=weight)
            groups.append(current)
        else:
            if current is None:
                current = KeywordGroup(name=_DEFAULT_GROUP, keywords=[], weight=1.0)
                groups.append(current)
            current.keywords.append(line)
    return groups


def _parse_header(header: str) -> tuple[str, float]:
    tokens = header.split()
    if len(tokens) >= 2:
        try:
            weight = float(tokens[-1])
            return " ".join(tokens[:-1]), weight
        except ValueError:
            pass
    return header, 1.0


def format_groups(groups: list[KeywordGroup]) -> str:
    """Serialize groups back to DSL text for form prefill (inverse of parse)."""
    blocks: list[str] = []
    for g in groups:
        header = f"# {g.name}" if g.weight == 1.0 else f"# {g.name} {g.weight:g}"
        blocks.append("\n".join([header, *g.keywords]))
    return "\n\n".join(blocks)
