# SPDX-License-Identifier: MIT
import re

from navyk.core import memory
from navyk.core.codes import ErrorCode
from navyk.core.result import Err, Ok

GENERAL = re.compile(r"\b(always|immer|ab jetzt)\b", re.IGNORECASE)


def test_fact_format_matches_claude_code_memory() -> None:
    text = memory.render_fact("tabs", "Prefers tabs", "user", "Body.\n", {"origin": "navyk"})
    assert (
        text == "---\nname: tabs\ndescription: Prefers tabs\nmetadata:\n  type: user\n"
        "  origin: navyk\n---\n\nBody.\n"
    )


def test_description_is_one_line_and_short() -> None:
    assert memory.clean_description("a\n  b " + "x" * 300) == ("a b " + "x" * 300)[:200]


def test_similarity_and_twins() -> None:
    assert memory.similarity("owner prefers tabs always", "owner prefers tabs always") == 1.0
    assert memory.similarity("", "x") == 0.0
    existing = {
        "tabs.md": "---\ndescription: owner prefers tabs for indentation\n"
        "metadata:\n  type: user\n  origin: navyk\n---\n"
    }
    assert (
        memory.find_twin(existing, "user", "the owner prefers tabs for indentation", 0.6) == "tabs"
    )
    assert (
        memory.find_twin(existing, "project", "the owner prefers tabs for indentation", 0.6) is None
    )
    assert memory.find_twin(existing, "user", "something else entirely", 0.6) is None


def test_index_line_is_replaced_not_duplicated() -> None:
    first = memory.update_index("", "tabs", "d1", 200, 25000)
    assert isinstance(first, Ok)
    second = memory.update_index(first.value, "tabs", "d2", 200, 25000)
    assert isinstance(second, Ok)
    assert second.value.count("](tabs.md)") == 1
    assert "d2" in second.value


def test_index_refuses_to_outgrow_the_limit() -> None:
    full = "\n".join(f"- [n{n}](n{n}.md) d" for n in range(5)) + "\n"
    for lines, size in ((5, 25000), (200, 10)):
        result = memory.update_index(full, "new", "d", lines, size)
        assert isinstance(result, Err)
        assert result.failure.code is ErrorCode.MEMORY_FULL


def test_feedback_needs_general_words_that_really_were_said() -> None:
    owner = "Ab jetzt immer   Tabs benutzen."
    assert memory.quote_is_general("immer Tabs benutzen", owner, GENERAL)
    assert not memory.quote_is_general("Tabs benutzen", owner, GENERAL)
    assert not memory.quote_is_general("always tabs", owner, GENERAL)
    assert not memory.quote_is_general("", owner, GENERAL)


def test_type_helpers() -> None:
    assert memory.valid_type("user")
    assert not memory.valid_type("secret")


def test_a_name_with_a_trailing_newline_is_not_a_memory_name() -> None:
    assert memory.NAME.match("tabs")
    assert not memory.NAME.match("tabs\n")


def test_a_hand_written_fact_is_never_a_twin() -> None:
    hand = {
        "tabs.md": "---\ndescription: owner prefers tabs for indentation\n"
        "metadata:\n  type: user\n---\n"
    }
    assert memory.find_twin(hand, "user", "the owner prefers tabs for indentation", 0.6) is None
