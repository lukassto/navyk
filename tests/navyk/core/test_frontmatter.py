# SPDX-License-Identifier: MIT
from navyk.core import frontmatter
from navyk.core.codes import ErrorCode
from navyk.core.result import Err, Ok

TEXT = "---\nname: x\ndescription: >-\n  Use when a\n  b happens\npinned: true\n---\n# Body\n"


def test_parse_reads_scalars_and_folded_blocks() -> None:
    meta, body = frontmatter.parse(TEXT)
    assert meta["name"] == "x"
    assert meta["description"] == "Use when a b happens"
    assert meta["pinned"] == "true"
    assert body == "# Body\n"


def test_parse_without_frontmatter() -> None:
    assert frontmatter.parse("# Body") == ({}, "# Body")
    assert frontmatter.split("---\nname: x") is None


def test_stamp_adds_missing_keys_only() -> None:
    done = frontmatter.stamp(TEXT, {"origin": "navyk", "name": "other"})
    assert isinstance(done, Ok)
    meta, body = frontmatter.parse(done.value)
    assert meta["origin"] == "navyk"
    assert meta["name"] == "x"
    assert body == "# Body\n"


def test_set_key_replaces_a_key_from_the_model() -> None:
    done = frontmatter.set_key(
        "---\nname: x\norigin: me\nprovenance: clean\n---\nbody\n", "provenance", "tainted"
    )
    assert isinstance(done, Ok)
    meta, body = frontmatter.parse(done.value)
    assert meta["provenance"] == "tainted"
    assert meta["origin"] == "me"
    assert body == "body\n"


def test_missing_frontmatter_is_an_error_code() -> None:
    for call in (frontmatter.stamp("no", {"a": "b"}), frontmatter.set_key("no", "a", "b")):
        assert isinstance(call, Err)
        assert call.failure.code is ErrorCode.SKILL_FRONTMATTER
