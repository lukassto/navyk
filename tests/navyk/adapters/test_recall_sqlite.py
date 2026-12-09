# SPDX-License-Identifier: MIT
"""The real SQLite index in a temporary folder, with FTS5 and with the plain scan."""

import sqlite3
import stat
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from navyk.adapters.recall_sqlite import SqliteRecall, fts5_available
from navyk.core.recall import (
    MARK_CLOSE,
    MARK_OPEN,
    Passage,
    RecallDoc,
    RecallQuery,
    terms_of,
)
from navyk.ports.errors import PortError
from tests.fakes.properties import PROPERTY

MODES = [pytest.param(True, id="fts5"), pytest.param(False, id="scan")]


def _doc(session: str, project: str, day: str, *texts: str, tainted: bool = False) -> RecallDoc:
    return RecallDoc(session, project, day, "", tainted, tuple(Passage("user", t) for t in texts))


def _query(text: str, **kw: object) -> RecallQuery:
    return RecallQuery(terms_of(text, 12), **kw)  # type: ignore[arg-type]  # keyword table of tests


def _index(tmp_path: Path, *, fts: bool) -> SqliteRecall:
    index = SqliteRecall(str(tmp_path / "state" / "recall.db"), prefer_fts=fts)
    index.add_session(
        _doc("s1", "/w/navyk", "2026-11-01", "the sqlite database is locked", "use a busy timeout")
    )
    index.add_session(
        _doc("s2", "/w/navyk", "2026-12-01", "sqlite sqlite sqlite and wal", tainted=True)
    )
    index.add_session(_doc("s3", "/w/site", "2026-12-02", "css grid areas", "Ünïcode café notes"))
    return index


def test_this_python_has_fts5_or_the_fts_tests_below_are_skipped() -> None:
    assert fts5_available() in (True, False)


@pytest.mark.parametrize("fts", MODES)
def test_search_ranks_marks_and_dedupes_per_session(tmp_path: Path, *, fts: bool) -> None:
    if fts and not fts5_available():
        pytest.skip("this SQLite has no FTS5")
    index = _index(tmp_path, fts=fts)
    assert index.stats().fts5 is fts
    hits = index.search(_query("sqlite"))
    assert [h.session_id for h in hits] == ["s2", "s1"]
    assert f"{MARK_OPEN}sqlite{MARK_CLOSE}" in hits[0].snippet
    assert hits[0].tainted
    assert not hits[1].tainted
    assert [h.session_id for h in index.search(_query("sqlite", limit=1))] == ["s2"]
    assert index.search(_query("sqlite locked"))[0].session_id == "s1"
    assert index.search(_query("sqlite zzzz")) == []


@pytest.mark.parametrize("fts", MODES)
def test_filters_by_project_day_and_case(tmp_path: Path, *, fts: bool) -> None:
    if fts and not fts5_available():
        pytest.skip("this SQLite has no FTS5")
    index = _index(tmp_path, fts=fts)
    assert [h.session_id for h in index.search(_query("sqlite", project="/w/navyk"))] == [
        "s2",
        "s1",
    ]
    assert [h.session_id for h in index.search(_query("grid", project="site"))] == ["s3"]
    assert index.search(_query("grid", project="navyk")) == []
    assert [h.session_id for h in index.search(_query("sqlite", since="2026-11-15"))] == ["s2"]
    assert [h.session_id for h in index.search(_query("ÜNÏCODE"))] == ["s3"]
    assert index.search(_query("site_", project="te%")) == []


@pytest.mark.parametrize("fts", MODES)
def test_reindexing_replaces_a_session_and_forget_deletes(tmp_path: Path, *, fts: bool) -> None:
    if fts and not fts5_available():
        pytest.skip("this SQLite has no FTS5")
    index = _index(tmp_path, fts=fts)
    index.add_session(_doc("s1", "/w/navyk", "2026-11-01", "only wal now"))
    assert index.stats().passages == 4
    assert {h.session_id for h in index.search(_query("wal"))} == {"s1", "s2"}
    assert index.search(_query("timeout")) == []
    assert index.forget("navyk") == 2
    assert index.indexed_ids() == frozenset({"s3"})
    assert index.search(_query("sqlite")) == []
    assert index.forget("") == 1
    assert not (tmp_path / "state" / "recall.db").exists()
    assert index.stats().sessions == 0
    assert index.forget("") == 0


def test_forgotten_text_is_gone_from_the_file(tmp_path: Path) -> None:
    index = _index(tmp_path, fts=True)
    index.add_session(_doc("s9", "/w/gone", "2026-12-03", "uniquegoneword remains here"))
    index.forget("gone")
    assert b"uniquegoneword" not in (tmp_path / "state" / "recall.db").read_bytes()


def test_the_file_is_private_and_sessions_without_text_count_as_seen(tmp_path: Path) -> None:
    index = _index(tmp_path, fts=True)
    index.add_session(_doc("s4", "/w/navyk", "2026-12-04"))
    assert stat.S_IMODE((tmp_path / "state" / "recall.db").stat().st_mode) == 0o600
    assert "s4" in index.indexed_ids()
    assert index.stats().sessions == 3


def test_an_index_keeps_its_mode_and_an_empty_one_can_choose(tmp_path: Path) -> None:
    scan = _index(tmp_path, fts=False)
    again = SqliteRecall(str(tmp_path / "state" / "recall.db"), prefer_fts=True)
    assert again.stats().fts5 is False
    assert [h.session_id for h in again.search(_query("sqlite"))] == ["s2", "s1"]
    scan.forget("")
    assert SqliteRecall(str(tmp_path / "state" / "recall.db"), prefer_fts=True).stats().fts5 is (
        fts5_available()
    )


def test_an_absent_index_is_empty_and_is_not_created_by_reading(tmp_path: Path) -> None:
    index = SqliteRecall(str(tmp_path / "none" / "recall.db"), prefer_fts=False)
    assert index.search(_query("x")) == []
    assert index.indexed_ids() == frozenset()
    assert index.stats().sessions == 0
    assert not (tmp_path / "none").exists()


def test_a_damaged_file_is_a_port_error(tmp_path: Path) -> None:
    path = tmp_path / "recall.db"
    path.write_bytes(b"this is not a database" * 100)
    index = SqliteRecall(str(path))
    with pytest.raises(PortError):
        index.stats()
    with pytest.raises(PortError):
        index.add_session(_doc("s1", "/w", "2026-12-01", "x"))


def test_the_busy_timeout_reaches_sqlite(tmp_path: Path) -> None:
    index = SqliteRecall(str(tmp_path / "recall.db"), busy_seconds=1)
    index.add_session(_doc("s1", "/w", "2026-12-01", "locked"))
    holder = sqlite3.connect(tmp_path / "recall.db")
    holder.execute("BEGIN EXCLUSIVE")
    try:
        with pytest.raises(PortError, match="locked"):
            index.add_session(_doc("s2", "/w", "2026-12-01", "more"))
    finally:
        holder.rollback()
        holder.close()


@pytest.fixture(scope="module")
def shared(tmp_path_factory: pytest.TempPathFactory) -> SqliteRecall:
    return _index(tmp_path_factory.mktemp("recall"), fts=True)


@PROPERTY
@given(st.text(max_size=200))
def test_any_query_text_is_a_result_never_an_exception(shared: SqliteRecall, text: str) -> None:
    assert isinstance(shared.search(_query(text, project=text, since=text[:10])), list)


@PROPERTY
@given(st.lists(st.text(max_size=200), max_size=4))
def test_any_text_can_be_indexed_and_found_again_without_a_crash(
    shared: SqliteRecall, texts: list[str]
) -> None:
    shared.add_session(_doc("prop", "/w/prop", "2026-12-05", *texts))
    for text in texts:
        terms = terms_of(text, 3)
        if terms:
            assert isinstance(shared.search(RecallQuery(terms)), list)
