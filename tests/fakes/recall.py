# SPDX-License-Identifier: MIT
"""An in-memory recall index. It follows the port contract, so services run without SQLite."""

from navyk.core.recall import (
    RecallDoc,
    RecallHit,
    RecallPassage,
    RecallQuery,
    RecallStats,
    RecallWindow,
    make_snippet,
    occurrences,
    project_matches,
)
from navyk.ports.errors import PortError
from tests.fakes.small import FAILED

WORDS = 24


class MemoryRecall:
    def __init__(self, *, fts5: bool = True) -> None:
        self.docs: dict[str, RecallDoc] = {}
        self.fts5 = fts5
        self.fail = False
        self.queries: list[RecallQuery] = []

    def _check(self) -> None:
        if self.fail:
            raise PortError(FAILED)

    def add_session(self, doc: RecallDoc) -> None:
        self._check()
        self.docs[doc.session_id] = doc

    def search(self, query: RecallQuery) -> list[RecallHit]:
        self._check()
        self.queries.append(query)
        scored: list[tuple[int, RecallHit]] = []
        for doc in self.docs.values():
            if not project_matches(doc.project, query.project) or doc.day < query.since:
                continue
            best = self._best(doc, query)
            if best:
                snippet = make_snippet(best[1], query.terms, WORDS)
                hit = RecallHit(doc.session_id, doc.project, doc.day, snippet, doc.tainted, best[2])
                scored.append((best[0], hit))
        scored.sort(key=lambda row: -row[0])
        return [hit for _, hit in scored][: query.limit]

    @staticmethod
    def _best(doc: RecallDoc, query: RecallQuery) -> tuple[int, str, int] | None:
        found = [
            (occurrences(p.text, query.terms), p.text, number)
            for number, p in enumerate(doc.passages, start=1)
            if all(t in p.text.casefold() for t in query.terms)
        ]
        return max(found, default=None, key=lambda row: row[0])

    def window(self, session_id: str, first: int, last: int) -> RecallWindow | None:
        self._check()
        doc = self.docs.get(session_id)
        if doc is None:
            return None
        shown = tuple(
            RecallPassage(number, p.role, p.text)
            for number, p in enumerate(doc.passages, start=1)
            if first <= number <= last
        )
        return RecallWindow(
            doc.session_id, doc.project, doc.day, doc.tainted, len(doc.passages), shown
        )

    def forget(self, project: str) -> int:
        self._check()
        gone = [i for i, d in self.docs.items() if project_matches(d.project, project)]
        for session in gone:
            del self.docs[session]
        return len(gone)

    def stats(self) -> RecallStats:
        self._check()
        found = [d for d in self.docs.values() if d.passages]
        return RecallStats(len(found), sum(len(d.passages) for d in found), self.fts5)

    def indexed_ids(self) -> frozenset[str]:
        self._check()
        return frozenset(self.docs)
