# SPDX-License-Identifier: MIT
from navyk.core.codes import ErrorCode
from navyk.core.proposals import parse_proposal, to_json
from navyk.core.result import Err, Ok

GOOD = {
    "kind": "patch",
    "skill": "deploy",
    "old": "a",
    "new": "b",
    "evidence": [{"kind": "quote", "text": "something that happened"}],
}


def test_a_valid_proposal_round_trips() -> None:
    parsed = parse_proposal(
        {**GOOD, "eval_cases": [{"name": "n", "prompt": "p", "criteria": "c"}, {"x": 1}]}, 1000, 3
    )
    assert isinstance(parsed, Ok)
    again = parse_proposal(to_json(parsed.value), 1000, 3)
    assert isinstance(again, Ok)
    assert again.value == parsed.value
    assert parsed.value.file == "SKILL.md"
    assert len(parsed.value.eval_cases) == 1


def test_cases_are_capped() -> None:
    cases = [{"prompt": "p", "criteria": "c"}] * 5
    parsed = parse_proposal({**GOOD, "eval_cases": cases}, 1000, 2)
    assert isinstance(parsed, Ok)
    assert len(parsed.value.eval_cases) == 2


def test_invalid_shapes_are_error_codes() -> None:
    bad = [
        "text",
        {"kind": "delete"},
        {**GOOD, "old": 3},
        {**GOOD, "new": "x" * 2000},
        {**GOOD, "evidence": "no"},
        {**GOOD, "evidence": [{"kind": "rumour", "text": "x"}]},
        {**GOOD, "evidence": ["x"]},
        {**GOOD, "from_skills": "a"},
    ]
    for raw in bad:
        result = parse_proposal(raw, 1000, 3)
        assert isinstance(result, Err), raw
        assert result.failure.code is ErrorCode.PROPOSAL_INVALID


def test_written_text_and_name() -> None:
    parsed = parse_proposal({**GOOD, "text": "t", "description": "d"}, 1000, 3)
    assert isinstance(parsed, Ok)
    assert parsed.value.written_text() == ("t", "b", "d")
