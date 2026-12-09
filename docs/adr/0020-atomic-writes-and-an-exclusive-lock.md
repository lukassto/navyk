# 0020: Files are written atomically and the lock is created exclusively

Status: Accepted

## Context

`LocalFileSystem.write_text` used one fixed temporary name per file and no `fsync`. Two hooks writing the same file shared that name, and a crash could leave a renamed file whose data was not on disk. `app/lock.py` checked the lock file and then wrote it, so two Stop hooks that started together could both pass the check.

## Decision

- `write_text` writes a temporary file with a unique name in the folder of the target (created with `O_EXCL`), writes with `newline=""` so text is stored as given on every platform, flushes, calls `fsync`, copies the mode of an existing target (a new file gets the default mode and the umask), and renames it over the target with `Path.replace`. A failure removes the temporary file. The folder is synced afterwards where the platform allows it. The port still raises `PortError` only.
- A symbolic link at the target is replaced by a regular file and never written through. Links in the path are handled one level up, see [ADR 0023](0023-links-at-the-write-boundary.md).
- The port gains `create_exclusive(path, text) -> bool`, implemented with `O_CREAT | O_EXCL`. `lock.acquire` calls it. When the file exists and is younger than `review.lock_stale_seconds` the lock is busy. An older one is moved aside to a unique name first, which only one of two starts can do. The mover checks the age of the moved file: if it is fresh, it was the lock of a start that won in between, so it is put back and this start reports `E_REVIEW_BUSY`. Otherwise the stale file is removed and the lock created exclusively, and a start that loses that create also reports `E_REVIEW_BUSY`.
- `acquire` returns a token, the content of the lock file. `release` removes the lock only while it still holds that token, so a pass whose lock was taken over never removes its successor's lock. `refresh` rewrites the file before each long step (the reviewer, each eval) to renew its age.
- `review.lock_stale_seconds` (7200) must exceed `review.timeout_seconds` and `evals.timeout_seconds`, and config loading refuses a value that does not (`E_CONFIG_INVALID`). A running pass renews the lock only between steps, so a step that is allowed to run for the timeout never outlives the lock.
- The pass lock covers the review, the evals that follow it and the curator's archive pass, so evals and the curator never run next to a review. A lock that cannot be written for another reason than a running pass counts as an attempt of the session, so a chain of detached passes ends at `review.max_attempts`.
- The ledger takes an operating system lock (`flock` on `ledger.jsonl.lock`) around reading the last id and appending the row, so two processes never share an id, whatever else they hold. Snapshots are created with exclusive names, so two changes never share a file.
- `move` falls back to `shutil.move` when the rename fails with `EXDEV`, because a state folder and a project can lie on different devices.

## Consequences

- Two parallel writers never share a temporary file and a reader never sees half a file.
- One residual race remains: a start that moved a fresh lock aside by mistake puts it back with an exclusive create, and a third start that creates the lock in the instant between the move and the put-back wins, so the first holder runs without its lock. The window is two calls wide. The ledger and the snapshots stay consistent in that case, because they do not depend on the pass lock. Where the platform has no `flock` (Windows) the ledger step runs without it.
- A leftover `.name.<pid>.<random>.tmp` file can stay after a kill signal. It is never read and never reused.
- Tests: `tests/navyk/adapters/test_atomic.py` on a real folder with failure injection and threads, `tests/navyk/app/test_lock.py` with competing acquirers on the fake, and `tests/navyk/adapters/test_ledger_processes.py` with two real processes on one ledger.
