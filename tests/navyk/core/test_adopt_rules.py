# SPDX-License-Identifier: MIT
"""The text rules of adoption and the protection of the key it sets."""

from navyk.core.adopt import adopted_text, released_text
from navyk.core.frontmatter import changed_protected, parse
from navyk.core.result import Err, Ok

HAND = "---\nname: x\ndescription: d. Use when y.\n---\nbody\n"


def test_adopting_then_releasing_keeps_name_description_and_body() -> None:
    adopted = adopted_text(HAND, "2026-12-09")
    assert isinstance(adopted, Ok)
    meta = parse(adopted.value)[0]
    assert (meta["origin"], meta["adopted"], meta["created"]) == (
        "navyk",
        "2026-12-09",
        "2026-12-09",
    )
    released = parse(released_text(adopted.value))
    assert released[0] == {"name": "x", "description": "d. Use when y.", "created": "2026-12-09"}
    assert released[1] == "body\n"


def test_a_text_without_frontmatter_cannot_be_adopted_and_is_left_alone_by_release() -> None:
    assert isinstance(adopted_text("body\n", "2026-12-09"), Err)
    assert released_text("body\n") == "body\n"


def test_a_patch_cannot_forge_or_clear_the_adopted_key() -> None:
    adopted = adopted_text(HAND, "2026-12-09")
    assert isinstance(adopted, Ok)
    assert (
        changed_protected(adopted.value, adopted.value.replace("adopted: 2026-12-09\n", ""))
        == "adopted"
    )
    assert changed_protected(HAND, HAND.replace("---\nbody", "adopted: 1\n---\nbody")) == "adopted"
