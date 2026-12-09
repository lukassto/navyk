# SPDX-License-Identifier: MIT
"""The recall index in one SQLite file: FTS5 and bm25 when the build has them, else a scan."""

import contextlib
import os
import sqlite3
from collections.abc import Iterator
from pathlib import Path

from navyk.core.recall import (
    MARK_CLOSE,
    MARK_OPEN,
    RecallDoc,
    RecallHit,
    RecallQuery,
    RecallStats,
    make_snippet,
    match_expression,
    occurrences,
    project_matches,
)
from navyk.ports.errors import PortError

_PRIVATE = 0o600
_ELLIPSIS = "..."
# FTS5 limits snippet() to 64 tokens.
_MAX_TOKENS = 64
_SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    session_id TEXT PRIMARY KEY, project TEXT NOT NULL, day TEXT NOT NULL,
    title TEXT NOT NULL, tainted INTEGER NOT NULL, passages INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS passages (
    id INTEGER PRIMARY KEY, session_id TEXT NOT NULL, role TEXT NOT NULL, text TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS passages_session ON passages (session_id);
"""
_FTS_SCHEMA = """
CREATE VIRTUAL TABLE IF NOT EXISTS passages_fts
    USING fts5(text, content='passages', content_rowid='id');
CREATE TRIGGER IF NOT EXISTS passages_ai AFTER INSERT ON passages BEGIN
    INSERT INTO passages_fts (rowid, text) VALUES (new.id, new.text);
END;
CREATE TRIGGER IF NOT EXISTS passages_ad AFTER DELETE ON passages BEGIN
    INSERT INTO passages_fts (passages_fts, rowid, text) VALUES ('delete', old.id, old.text);
END;
"""
_FILTER = """
    AND (:since = '' OR s.day >= :since)
    AND (:project = '' OR s.project = :project OR s.project LIKE :tail ESCAPE '\\')
"""


def fts5_available() -> bool:
    """Tries to create an FTS5 table: the only check that cannot disagree with the build."""
    try:
        with contextlib.closing(sqlite3.connect(":memory:")) as probe:
            probe.execute("CREATE VIRTUAL TABLE probe USING fts5(x)")
    except sqlite3.Error:
        return False
    return True


def _escape_like(text: str) -> str:
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _filters(query: RecallQuery) -> dict[str, str]:
    return {
        "since": query.since,
        "project": query.project,
        "tail": "%/" + _escape_like(query.project.lstrip("/")),
    }


class SqliteRecall:
    def __init__(
        self, path: str, *, prefer_fts: bool = True, busy_seconds: int = 5, words: int = 24
    ) -> None:
        self._path = Path(path)
        self._prefer_fts = prefer_fts
        self._busy = busy_seconds
        self._words = words

    @contextlib.contextmanager
    def _open(self) -> Iterator[sqlite3.Connection]:
        """A connection with the schema in place and the file private. Errors become PortError."""
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            if not self._path.exists():
                os.close(os.open(self._path, os.O_WRONLY | os.O_CREAT, _PRIVATE))
            self._path.chmod(_PRIVATE)
            with contextlib.closing(sqlite3.connect(self._path, timeout=self._busy)) as conn:
                # Deleted text is overwritten on disk, not just unlinked inside the file.
                conn.execute("PRAGMA secure_delete = ON")
                conn.create_function("fold", 1, str.casefold, deterministic=True)
                conn.executescript(_SCHEMA)
                if self._fts_wanted(conn):
                    conn.executescript(_FTS_SCHEMA)
                yield conn
        except (sqlite3.Error, OSError) as error:
            raise PortError(str(error)) from error

    def _has_fts_table(self, conn: sqlite3.Connection) -> bool:
        row = conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'passages_fts'").fetchone()
        return row is not None

    def _fts_wanted(self, conn: sqlite3.Connection) -> bool:
        """An index keeps the mode it was made in, so a changed setting cannot split it in two."""
        if self._has_fts_table(conn):
            return True
        empty = conn.execute("SELECT COUNT(*) FROM passages").fetchone()[0] == 0
        return empty and self._prefer_fts and fts5_available()

    def add_session(self, doc: RecallDoc) -> None:
        with self._open() as conn, conn:
            conn.execute("DELETE FROM passages WHERE session_id = ?", (doc.session_id,))
            conn.execute(
                "INSERT OR REPLACE INTO sessions VALUES (?, ?, ?, ?, ?, ?)",
                (
                    doc.session_id,
                    doc.project,
                    doc.day,
                    doc.title,
                    int(doc.tainted),
                    len(doc.passages),
                ),
            )
            conn.executemany(
                "INSERT INTO passages (session_id, role, text) VALUES (?, ?, ?)",
                [(doc.session_id, p.role, p.text) for p in doc.passages],
            )

    def search(self, query: RecallQuery) -> list[RecallHit]:
        if not self._path.is_file() or not query.terms:
            return []
        with self._open() as conn:
            fts = self._has_fts_table(conn)
            rows = self._fts_rows(conn, query) if fts else self._scan_rows(conn, query)
        hits: dict[str, RecallHit] = {}
        for session_id, project, day, tainted, snippet in rows:
            hits.setdefault(session_id, RecallHit(session_id, project, day, snippet, bool(tainted)))
        return list(hits.values())[: query.limit]

    def _fts_rows(self, conn: sqlite3.Connection, query: RecallQuery) -> list[tuple[str, ...]]:
        sql = f"""
            SELECT s.session_id, s.project, s.day, s.tainted,
                   snippet(passages_fts, 0, :open, :close, :gap, :tokens)
            FROM passages_fts
            JOIN passages p ON p.id = passages_fts.rowid
            JOIN sessions s ON s.session_id = p.session_id
            WHERE passages_fts MATCH :match {_FILTER}
            ORDER BY bm25(passages_fts), s.day DESC
            LIMIT :cap
        """  # noqa: S608 - the only interpolation is the constant filter text above
        params = {
            **_filters(query),
            "match": match_expression(query.terms),
            "open": MARK_OPEN,
            "close": MARK_CLOSE,
            "gap": _ELLIPSIS,
            "tokens": min(self._words, _MAX_TOKENS),
            "cap": query.limit * 10,
        }
        return conn.execute(sql, params).fetchall()

    def _scan_rows(self, conn: sqlite3.Connection, query: RecallQuery) -> list[tuple[str, ...]]:
        like = " AND ".join(f"fold(p.text) LIKE :t{i} ESCAPE '\\'" for i in range(len(query.terms)))
        sql = f"""
            SELECT s.session_id, s.project, s.day, s.tainted, p.text
            FROM passages p JOIN sessions s ON s.session_id = p.session_id
            WHERE {like} {_FILTER}
            ORDER BY s.day DESC
            LIMIT 2000
        """  # noqa: S608 - the terms are bound parameters, only their count is interpolated
        params = {f"t{i}": f"%{_escape_like(t)}%" for i, t in enumerate(query.terms)}
        found = conn.execute(sql, {**params, **_filters(query)}).fetchall()
        # Most matches first. The sort is stable, so equal counts keep the newest first.
        found.sort(key=lambda row: -occurrences(row[4], query.terms))
        return [(*row[:4], make_snippet(row[4], query.terms, self._words)) for row in found]

    def forget(self, project: str) -> int:
        if not self._path.is_file():
            return 0
        with self._open() as conn:
            rows = conn.execute("SELECT session_id, project FROM sessions").fetchall()
        doomed = [sid for sid, stored in rows if project_matches(stored, project)]
        if not project:
            self._path.unlink(missing_ok=True)
            return len(doomed)
        with self._open() as conn:
            with conn:
                conn.executemany(
                    "DELETE FROM passages WHERE session_id = ?", [(i,) for i in doomed]
                )
                conn.executemany(
                    "DELETE FROM sessions WHERE session_id = ?", [(i,) for i in doomed]
                )
            if self._has_fts_table(conn):
                conn.execute("INSERT INTO passages_fts (passages_fts) VALUES ('optimize')")
                conn.commit()
            conn.execute("VACUUM")
        return len(doomed)

    def stats(self) -> RecallStats:
        if not self._path.is_file():
            return RecallStats(0, 0, self._prefer_fts and fts5_available())
        with self._open() as conn:
            sessions = conn.execute("SELECT COUNT(*) FROM sessions WHERE passages > 0").fetchone()[
                0
            ]
            passages = conn.execute("SELECT COUNT(*) FROM passages").fetchone()[0]
            return RecallStats(sessions, passages, self._has_fts_table(conn))

    def indexed_ids(self) -> frozenset[str]:
        if not self._path.is_file():
            return frozenset()
        with self._open() as conn:
            return frozenset(r[0] for r in conn.execute("SELECT session_id FROM sessions"))
