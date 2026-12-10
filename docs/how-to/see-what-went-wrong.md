# See what went wrong

Background passes run without you. When one has a problem it leaves a row in `problems.jsonl` in the navyk logs folder, and nothing fails silently. This page shows how to read the rows and how to try a stuck session again.

## How do I see the problems?

```sh
navyk problems
```

The output is grouped by error code. Each group shows how many rows it has, the message, what to do about it and then one line per row: when, which pass and stage, the session, the attempt and what happens next.

```text
E_REVIEW_LIMIT (2): The reviewer for s1 stopped at a usage or rate limit.
  what to do: The session is tried again later (review.deferral_minutes) without using up an attempt. Run `navyk retry s1` after the limit resets.
  2026-12-08T10:00:00+00:00  review/reviewer  session s1  attempt 1  retry  -
  2026-12-08T11:00:00+00:00  review/reviewer  session s1  attempt 2  retry  -
```

- `navyk problems --session <id>` shows one session. After the problem rows it lists every pass of the session from its reviewed row: the tool calls the pass covered (for example 150 to 160), owner turns in the window, how many the digest kept and cut short, how many assistant and tool entries were left out, how many compaction summaries were skipped, the digest size and the outcome (drafts written, refused with their codes, or no proposals). Numbers and codes only, never text. `review.pass_stats_keep` passes are kept. With `--json` only the problem rows are printed.
- `navyk problems --limit 50` shows the newest 50 rows. The default is `problems.default_limit`.
- `navyk problems --json` prints the rows for scripts.

A pass that was killed between creating `review.lock` and writing its owner into it leaves an empty lock. After `review.lock_empty_seconds` (120 by default) navyk treats such a lock, or one it cannot read, as stale, takes it over and records `E_REVIEW_LOCK_STALE`. A lock with an owner is respected for `review.lock_stale_seconds`. A younger empty lock belongs to a pass that is starting up and is respected.

Text that came from a draft, a skill name, a queue title or a transcript is shown with control characters (escape sequences, line breaks, bidirectional and zero-width characters) replaced by `?`, so it cannot rewrite your terminal or forge a line of output.

A row holds codes, ids, counts and names. It never holds transcript text, skill content or a secret. The stages are `queue`, `lock`, `reviewer`, `read`, `judge`, `plan`, `scan`, `write`, `state`, `eval` and `index`. The outcome is `retry` when navyk tries again, `given_up` when it does not, and `skipped` for a problem that needs no retry, such as a damaged row.

## How do I find out why a session taught nothing?

`navyk explain <session-id>` runs the review's steps on the transcript without a model and prints numbers and a verdict: owner turns found and kept, digest size, taint, evidence and the next step. See [explain a session](explain-a-session.md).

## How do I see the problems in order with everything else?

`navyk log` merges the problem rows with reviews, changes, proposals and requeues into one timeline, newest last. See [see what navyk did](see-what-navyk-did.md).

## What does doctor show?

`navyk doctor` adds these lines:

- the number of problems of the last `problems.recent_days` days,
- sessions that wait because of a usage limit, a permission denial or a missing login (`claude` is not logged in: run `claude` and log in, then `navyk retry <session-id>`),
- sessions that are given up, with the command to try them again,
- damaged rows in the queue, the reviewed list, the ledger or a staged proposal, which are skipped (one problem row per file and count, not one per command; a line cut off by a crash is counted once, and the next row is written on a line of its own),
- whether the background review is on, or off because of `review.enabled` or the `auto-off` file,
- when there are problems, the next step: `navyk log --since 7d`,
- the size of the logs folder against `logs.budget_bytes`,
- a warning for each state file or folder that other users can write to (the first `state.open_listed`, then a count) and the line `chmod -R go-rwx <folder>` that fixes it. `navyk setup` makes them private for you, see [state and disk use](../explanation/state-and-disk-use.md#who-can-read-and-change-it).

The same stuck reviews are named in the notice at the start of a session. When `config.toml` is not valid, the session start says so (the key and `navyk doctor`) and navyk does nothing else in that session. The message goes to you only, not into the model's context.

## How do I try a stuck session again?

```sh
navyk retry <session-id>
```

This needs the [owner code](owner-code.md) (`--code <code>`). It gives the session its attempts back and starts its review. It respects the pass lock and the off-switch: when another pass runs, the session stays queued with fresh attempts and the next session start picks it up. The reset is written to the ledger as a `retry` entry. A session that is not in the queue cannot be retried. A reviewed session is queued again when it grows.

The reviewed row records the work exactly. `tool_calls` and `reviewed_tool_calls` both hold the number of tool calls the reviews of the session covered so far, and `attempts` holds the tries the last pass needed, so a pass that worked at once shows 1. `navyk log` shows the covered calls and attempts of a review, and a waiting session as "reviewed so far of all calls".

A review that stopped at a usage or rate limit, at a permission denial or because `claude` is not logged in is tried again by itself after `review.deferral_minutes`, at most `review.max_deferrals` times, without using up an attempt. After that it waits for `navyk retry`. A missing login needs you: run `claude` and log in first.

Any other failure uses up an attempt and holds the session for `review.retry_minutes`, so a failure that passes is not retried within a second. The problem row names the reason: it timed out, it crashed, it printed nothing, or it reported an error. After `review.max_attempts` attempts the session is given up until `navyk retry`.

## What does it mean when `navyk apply` fails?

`navyk apply <session-id> --code <code>` exits 1 when every draft was refused (`E_APPLY_REFUSED`, with one `refused` line per draft above it) and when another run applies the same session or has already applied it (`E_APPLY_BUSY`, nothing is written). It exits 0 when it applied or staged at least one draft, and when there was nothing to do.

## How do I review sessions again that found nothing by mistake?

Sessions reviewed with `no proposals` look the same whether the review found nothing or could not write, for example because the drafts folder was wrong. After you fix the cause, you pick the date:

```sh
navyk requeue --all-since 2026-12-01
```

This queues again every session reviewed with `no proposals` since that date, whose transcript still exists, up to `review.queue_max`. The whole session is read again. It needs the owner code, respects the pass lock and the off-switch, and writes one `requeue` entry per session to the ledger. `navyk doctor` shows the drafts folder in use and fails when it is below a `.claude` folder.

A review whose output says a write was denied, with no drafts written, is not marked reviewed. It is recorded as `E_REVIEW_DENIED` and tried again later. The queue row remembers the drafts folder of the denial. When the folder in use differs later and is outside `.claude`, the wait and the deferral count are cleared and the next pass picks the session up. A limit deferral keeps its wait.

## How do I find a damaged skill or a stuck proposal?

`navyk skills` adds a line for each skill whose `SKILL.md` cannot be read, has no frontmatter or fails the lint rules, and one line for proposals that wait for approval longer than `problems.stuck_staged_days`. See [see your skills](see-your-skills.md) and [approve a proposal](approve.md).

## How big can the logs get?

They cannot grow without bound. [State and disk use](../explanation/state-and-disk-use.md) lists every file with its limit, and [why](../explanation/design-choices.md#bounded-logs-and-a-problem-record) explains the decision.
