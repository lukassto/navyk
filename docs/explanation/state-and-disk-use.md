# State and disk use

Everything navyk keeps has a bound, or is small by construction, or is history on purpose. This page lists each piece. The state folder is `~/.claude/navyk`, or `$NAVYK_HOME`.

## What is bounded, and by what?

| What | Where | Bound |
| --- | --- | --- |
| Queue of sessions to review | `queue.jsonl` | `review.queue_max` rows. A full queue takes no new session. |
| Reviewed sessions | `reviewed.jsonl` | The newest `review.reviewed_max` rows. |
| Ledger of every decision | `ledger.jsonl` | Not pruned. It is the audit trail, one short row per decision, and it is append-only on purpose. |
| Snapshots before a write | `snapshots/` | The newest `snapshots.keep`. |
| Hook log | `logs/hooks.log` | `logs.max_bytes` per file, `logs.keep` rotated files. |
| Problem record | `logs/problems.jsonl` | The same, and rotation keeps the newest rows. |
| Notifications | `logs/notifications.jsonl` | The same. One row per background event for the mod, see [see what navyk did](../how-to/see-what-navyk-did.md). |
| Per-pass logs | `logs/<session>.log`, `<session>.review.log` | Reviewer output is cut to `logs.capture_bytes` with a `[truncated N bytes]` marker, and a log over `logs.max_bytes` is clipped to its tail. |
| The whole logs folder | `logs/` | `logs.budget_bytes`, and no file older than `logs.max_age_days`. The oldest are deleted first, never a live log. |
| Digests | `digests/` | Removed after a successful review. One that is left behind is removed after `state.digest_max_age_days` once its session is no longer queued. |
| Drafts | `drafts/<session>/` outside any `.claude` folder, because Claude Code denies reviewer writes below `.claude`, see [design choices](design-choices.md#drafts-live-outside-the-claude-folder). The folder is `~/.local/state/navyk/drafts`, `$XDG_STATE_HOME/navyk/drafts`, the folder `paths.drafts_root` names, or `$NAVYK_HOME/drafts` when `NAVYK_HOME` is set. | Cleared after every pass. The old `drafts/` folder in the navyk home is removed by the cleanup. |
| Staged proposals | `staged/` | A pending proposal stays until you decide. The newest `state.closed_staged_keep` closed ones are kept. |
| Attempt, deferral and catch-up counters | In the queue row and in `curated/catchup-<project>` | One row per queued session, one small file per project. |
| Per-project markers | `seen/`, `curated/` | One small file per project and kind. |
| Rule votes | `rule-stats.json` | One entry per rule that a session voted on. It grows with the skills, not with time. |
| Lock | `review.lock` | One file. |
| Owner codes | `owner-codes.json` | Hashes only, at most `approval.codes_max` valid at once, each for `approval.code_minutes`. |
| Off switch | `auto-off` | One empty file that you create to stop background passes. |
| Recall index, if you opt in | `recall.db` | Each message is cut to `recall.max_passage_chars` and each session to `recall.max_session_chars`. The number of sessions is not capped. `navyk recall forget` deletes it, see [search past sessions](../how-to/search-past-sessions.md). |

## Who can read and change it?

navyk creates its state private to you. A state file is mode `0600` and every folder navyk makes for state (the navyk home, `logs/`, `staged/`, `snapshots/`, `curated/`, `drafts/` and their parents that did not exist) is `0700`. That covers the config, the owner codes, the queue, the ledger, the rule stats, the lock files, the snapshots and the logs of the detached passes. The mode is an explicit argument of every call that creates a file or a folder. The umask can only take bits away, and no step changes a mode behind your back.

Skills and memory files that navyk writes into a project are ordinary project files: `0644` and `0755` with your umask, and never writable by others. When navyk replaces a file that exists, it keeps that file's mode but removes write for the group and the world. A state file that is replaced is always made private.

State that an older version created is not changed silently. `navyk doctor` names every file or folder below the state home and the drafts folder that the group or the world can write to, at most `state.open_listed` of them, and prints `chmod -R go-rwx <folder>` as the one-line fix. `navyk setup` applies that change to those files and folders and says how many it changed, because the owner-code file must never stay writable by others.

## What is deleted, and what never is?

Only logs, leftover digests and the copies of old closed proposals are ever deleted, and the ledger keeps every decision of a closed proposal. Skills, the archive, the ledger and the snapshots within `snapshots.keep` are never deleted by these rules. A skill is archived, not deleted, see [how learning works](how-learning-works.md).

## When does the cleanup run?

At every session start and after every background pass. A cleanup that fails leaves the files as they are and tries again next time.
