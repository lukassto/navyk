# 0032: Logs are bounded behind a port, and every problem leaves a row

Status: Accepted

## Context

Background passes run with nobody watching. A pass that fails leaves a line in a log that nobody reads, and a log that grows for a year fills a disk. Both need a rule: nothing fails silently, and nothing grows without bound.

## Decision

- **One port for logs.** `LogStore` has `append`, `write`, `read`, `prune` and `usage`. The adapter does the file work, the pure decisions (when to rotate, what to cut, what to delete) live in `core.logpolicy`. `hooks.log`, `problems.jsonl` and every per-pass log go through it.
- **Caps.** A live file rotates at `logs.max_bytes` and keeps `logs.keep` rotated files, so the newest rows survive. Captured reviewer output is cut to `logs.capture_bytes` with a `[truncated N bytes]` marker. A per-pass log written by a detached process is clipped to its last `logs.max_bytes` at prune time.
- **Budget and age.** The whole logs folder stays under `logs.budget_bytes`, and no log is older than `logs.max_age_days`. Pruning runs at every `SessionStart` and after every pass, oldest first, and never deletes a live log.
- **Logs are the one thing deleted.** Skills, the archive, the ledger and snapshots are never touched by this rule. Other state is bounded by counts, see [state and disk use](../explanation/state-and-disk-use.md): the oldest closed staged proposals and old leftover digests are removed, because the ledger keeps the decision and the change itself lives in the skill and its snapshot.
- **A problem record.** `problems.jsonl` in the logs folder gets one row per problem of a background pass: time, kind (`review`, `curate`, `eval`, `recall`), stage, error code, the catalog message, session, attempt, outcome (`retry`, `given_up`, `skipped`) and a subject. A row holds codes, ids, counts and names only. Parameters that are not short and plain are replaced, and the rest passes the redactor of the recall index. A problem that repeats for the same subject, such as an unreadable skill or damaged rows, is written once.
- **Commands.** `navyk problems` groups rows by code with the hint of the code, `--session` and `--json` filter and export. `navyk retry <session>` gives a stuck session its attempts back and starts its review under the pass lock. `navyk doctor` shows the problems of the last `problems.recent_days` days, the stuck sessions, the damaged state files and the size of the logs folder against its budget. `navyk skills` flags damaged skills and proposals that wait longer than `problems.stuck_staged_days`.

## Consequences

- A failure always has a row and a way to read it, and a disk cannot fill from logs.
- A row says what failed, never what a transcript said. To see more, read the per-pass log, which is cut to a few kilobytes.
- The `claude` output that fills per-pass logs is not parsed beyond the deferral patterns of [ADR 0030](0030-reliable-learning-across-sessions.md).
