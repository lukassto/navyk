# 0026: Recall is a local SQLite index with FTS5 and a plain-scan fallback

Status: Accepted

## Context

A person, and Claude on their behalf, often meets a problem that an earlier session already solved. The transcripts hold the answer, but they are a folder of large JSON Lines files with no search. The plugin runs on the standard library only ([ADR 0001](0001-python-standard-library-runtime.md)), has no daemon, and its hooks have a short time budget.

## Decision

- Past sessions are indexed in one SQLite file, `recall.db` in the navyk home, through the standard `sqlite3` module. No dependency is added.
- Search uses an FTS5 table with bm25 ranking and `snippet()` when the interpreter's SQLite has FTS5. Whether it has is checked at run time by creating a probe table, because compile options differ between builds. When it does not, or when `recall.fts5` is `off`, the same index answers with a `LIKE` scan over case-folded text, ranked by the number of matches and then by date, and the output and `navyk doctor` say so. An index keeps the mode it was made in until it is forgotten and rebuilt, so a setting cannot split one file into two kinds.
- The index sits behind a `RecallIndex` port (add a session, search, forget, stats, list the ids it has seen). The service takes only the port, the SQLite adapter is the only code that opens the file, and the tests use an in-memory fake and the real adapter in both modes.
- A query is never passed to FTS5 as typed. It is cut into words of letters and digits, operator words are dropped, and each word becomes one quoted phrase, so every word must occur in the same message. FTS5 syntax cannot fail on user input, and an unexpected SQLite error becomes the result code `E_RECALL_INDEX`.
- `navyk recall index` reads finished sessions from the Claude Code projects folder that the index has not seen, in batches (`recall.index_batch_max`), and leaves a transcript alone while it changed less than `recall.settle_seconds` ago. The SessionEnd hook adds the finished session after queueing it. The hook waits at most `recall.timeout_seconds` for the file and logs a failure through the hook log of [ADR 0021](0021-a-failed-hook-leaves-a-log-line.md).

## Consequences

- Search is fast and offline, and works the same on every platform that ships Python 3.12.
- Without FTS5 the scan is slower on a large index and has no relevance ranking. It reads at most 2000 candidate messages per query.
- A full forget deletes the file. A forget by project deletes the rows, overwrites freed pages (`secure_delete`), merges the FTS5 segments and compacts the file.
- Stemming and fuzzy matching are not offered. A search finds the words as written, ignoring case.
