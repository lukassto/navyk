# SPDX-License-Identifier: MIT
from navyk.core.rules import harmful_rules, record, rule_key


def test_the_key_ignores_case_and_spacing() -> None:
    assert rule_key("Use  uv") == rule_key("use uv")
    assert rule_key("use uv") != rule_key("use pip")


def test_votes_count_and_invalid_ones_do_not() -> None:
    stats: dict[str, dict[str, dict[str, object]]] = {}
    votes = [
        {"skill": "a", "rule": "r1", "verdict": "harmful", "evidence": "it broke"},
        {"skill": "a", "rule": "r1", "verdict": "helpful"},
        {"skill": "a", "rule": "r1", "verdict": "maybe"},
        {"skill": "", "rule": "r1", "verdict": "helpful"},
        {"skill": "a", "rule": "", "verdict": "helpful"},
    ]
    assert record(stats, votes, "t") == 2
    entry = stats["a"][rule_key("r1")]
    assert (entry["helpful"], entry["harmful"], entry["last_harm"]) == (1, 1, "it broke")


def test_harmful_rules_need_the_minimum_and_a_majority() -> None:
    stats: dict[str, dict[str, dict[str, object]]] = {}
    for _ in range(3):
        record(stats, [{"skill": "a", "rule": "bad", "verdict": "harmful"}], "t")
    for _ in range(2):
        record(stats, [{"skill": "a", "rule": "mixed", "verdict": "harmful"}], "t")
    for _ in range(3):
        record(stats, [{"skill": "a", "rule": "mixed", "verdict": "helpful"}], "t")
    flagged = harmful_rules(stats, 3)
    assert [r["rule"] for r in flagged] == ["bad"]
    assert harmful_rules(stats, 2)[0]["rule"] == "bad"
