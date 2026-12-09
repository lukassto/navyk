# SPDX-License-Identifier: MIT
"""JSON Lines round trips over arbitrary rows, on the in-memory file system."""

from typing import Any

from hypothesis import given
from hypothesis import strategies as st

from navyk.adapters.jsonl import append_row, read_rows, write_rows
from tests.fakes.fs import MemoryFileSystem
from tests.fakes.properties import PROPERTY

VALUES = st.recursive(
    st.none() | st.booleans() | st.integers(-(2**53), 2**53) | st.text(),
    lambda inner: st.lists(inner, max_size=3) | st.dictionaries(st.text(), inner, max_size=3),
    max_leaves=6,
)
ROWS = st.lists(st.dictionaries(st.text(), VALUES, max_size=4), max_size=5)


@PROPERTY
@given(ROWS)
def test_rows_survive_a_write_and_a_read(rows: list[dict[str, Any]]) -> None:
    fs = MemoryFileSystem()
    write_rows(fs, "/x.jsonl", rows)
    assert read_rows(fs, "/x.jsonl") == rows


@PROPERTY
@given(ROWS, st.text(max_size=20))
def test_appended_rows_survive_damaged_lines(rows: list[dict[str, Any]], noise: str) -> None:
    fs = MemoryFileSystem()
    for row in rows:
        append_row(fs, "/x.jsonl", row)
        fs.append_text("/x.jsonl", noise.replace("\n", " ") + "{broken\n")
    assert read_rows(fs, "/x.jsonl") == rows


def test_line_separators_inside_a_value_do_not_split_the_row() -> None:
    fs = MemoryFileSystem()
    row = {"text": "a\u2028b\u0085c\x1cd\u2029e"}
    write_rows(fs, "/x.jsonl", [row])
    assert read_rows(fs, "/x.jsonl") == [row]
