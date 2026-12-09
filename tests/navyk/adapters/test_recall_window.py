# SPDX-License-Identifier: MIT
"""The SQLite index gives windows of stored passages and the position of each hit."""

from pathlib import Path

import pytest

from navyk.adapters.recall_sqlite import SqliteRecall
from navyk.core.recall import Passage, RecallDoc, RecallQuery, terms_of

MODES = [pytest.param(True, id="fts5"), pytest.param(False, id="scan")]


def _index(tmp_path: Path, *, fts: bool) -> SqliteRecall:
    index = SqliteRecall(str(tmp_path / "recall.db"), prefer_fts=fts)
    texts = ["alpha", "beta", "gamma needle", "delta", "epsilon"]
    passages = tuple(Passage("user" if i % 2 == 0 else "assistant", t) for i, t in enumerate(texts))
    index.add_session(RecallDoc("a", "/w/a", "2026-12-01", "", tainted=False, passages=passages))
    index.add_session(
        RecallDoc(
            "b", "/w/b", "2026-12-02", "", tainted=True, passages=(Passage("user", "needle"),)
        )
    )
    return index


@pytest.mark.parametrize("fts", MODES)
def test_a_hit_knows_its_position_in_the_session(tmp_path: Path, *, fts: bool) -> None:
    index = _index(tmp_path, fts=fts)
    hits = {h.session_id: h for h in index.search(RecallQuery(terms_of("needle", 4)))}
    assert hits["a"].passage == 3
    assert hits["b"].passage == 1


@pytest.mark.parametrize("fts", MODES)
def test_a_window_is_a_numbered_slice(tmp_path: Path, *, fts: bool) -> None:
    found = _index(tmp_path, fts=fts).window("a", 2, 4)
    assert found is not None
    assert [(p.number, p.text) for p in found.passages] == [
        (2, "beta"),
        (3, "gamma needle"),
        (4, "delta"),
    ]
    assert found.total == 5
    assert found.project == "/w/a"
    assert not found.tainted


@pytest.mark.parametrize("fts", MODES)
def test_an_empty_window_still_reports_the_size(tmp_path: Path, *, fts: bool) -> None:
    found = _index(tmp_path, fts=fts).window("a", 1, 0)
    assert found is not None
    assert found.passages == ()
    assert found.total == 5


def test_unknown_sessions_and_a_missing_file_give_none(tmp_path: Path) -> None:
    assert SqliteRecall(str(tmp_path / "none.db")).window("a", 1, 3) is None
    assert _index(tmp_path, fts=True).window("zzz", 1, 3) is None
