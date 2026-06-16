"""Keyword-group DSL: parse / format roundtrip and header edge cases."""

from digest.schemas import KeywordGroup
from web.groups_dsl import format_groups, parse_groups


def test_parse_basic_groups_with_weights():
    text = "# agent 1.0\nagent\nmulti-agent\n\n# rl 0.8\nRLHF\n"
    groups = parse_groups(text)
    assert [(g.name, g.weight, g.keywords) for g in groups] == [
        ("agent", 1.0, ["agent", "multi-agent"]),
        ("rl", 0.8, ["RLHF"]),
    ]


def test_weight_optional_defaults_to_one():
    groups = parse_groups("# agent\nagent\n")
    assert groups[0].weight == 1.0


def test_group_name_may_contain_spaces():
    # Trailing float is the weight; the rest (with spaces) is the name.
    g = parse_groups("# agent loop 0.5\nharness\n")[0]
    assert g.name == "agent loop" and g.weight == 0.5
    # No trailing float => whole remainder is the name.
    g2 = parse_groups("# agent loop\nharness\n")[0]
    assert g2.name == "agent loop" and g2.weight == 1.0


def test_keywords_before_any_header_fall_into_default_group():
    groups = parse_groups("agent\nrl\n")
    assert len(groups) == 1
    assert groups[0].name == "默认" and groups[0].keywords == ["agent", "rl"]


def test_blank_lines_ignored():
    groups = parse_groups("\n\n# g\n\nagent\n\n")
    assert groups[0].keywords == ["agent"]


def test_format_then_parse_roundtrip():
    groups = [
        KeywordGroup(name="agent", keywords=["agent", "multi-agent"], weight=1.0),
        KeywordGroup(name="rl", keywords=["RLHF"], weight=0.8),
    ]
    reparsed = parse_groups(format_groups(groups))
    assert [(g.name, g.weight, g.keywords) for g in reparsed] == [
        ("agent", 1.0, ["agent", "multi-agent"]),
        ("rl", 0.8, ["RLHF"]),
    ]
