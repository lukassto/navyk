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

- `navyk problems --session <id>` shows one session. After the problem rows it lists every pass of the session from its reviewed row: owner turns in the window, how many the digest kept and cut short, how many assistant and tool entries were left out, how many compaction summaries were skipped, the digest size and the outcome (drafts written, refused with their codes, or no proposals). Numbers and codes only, never text. `review.pass_stats_keep` passes are kept. With `--json` only the problem rows are printed.
- `navyk problems --limit 50` shows the newest 50 rows. The default is `problems.default_limit`.
- `navyk problems --json` prints the rows for scripts.

A row holds codes, ids, counts and names. It never holds transcript text, skill content or a secret. The stages are `queue`, `lock`, `reviewer`, `read`, `judge`, `plan`, `scan`, `write`, `state`, `eval` and `index`. The outcome is `retry` when navyk tries again, `given_up` when it does not, and `skipped` for a problem that needs no retry, such as a damaged row.

## How do I find out why a session taught nothing?

`navyk explain <session-id>` runs the review's steps on the transcript without a model and prints numbers and a verdict: owner turns found and kept, digest size, taint, evidence and the next step. See [explain a session](explain-a-session.md).

## How do I see the problems in order with everything else?

`navyk log` merges the problem rows with reviews, changes, proposals and requeues into one timeline, newest last. See [see what navyk did](see-what-navyk-did.md).

## What does doctor show?

`navyk doctor` adds these lines:

- the number of problems of the last `problems.recent_days` days,
- sessions that wait because of a usage limit or a permission denial,
- sessions that are given up, with the command to try them again,
- damaged rows in the queue, the reviewed list, the ledger or a staged proposal, which are skipped,
- when there are problems, the next step: `navyk log --since 7d`,
- the size of the logs folder against `logs.budget_bytes`.

The same stuck reviews are named in the notice at the start of a session.

## How do I try a stuck session again?

```sh
navyk retry <session-id>
```

This gives the session its attempts back and starts its review. It respects the pass lock and the off-switch: when another pass runs, the session stays queued with fresh attempts and the next session start picks it up. The reset is written to the ledger as a `retry` entry. A session that is not in the queue cannot be retried. A reviewed session is queued again when it grows.

A review that stopped at a usage or rate limit, or at a permission denial, is tried again by itself after `review.deferral_minutes`, at most `review.max_deferrals` times. After that it waits for `navyk retry`.

## How do I review sessions again that found nothing by mistake?

Before navyk kept its drafts outside the `.claude` folder, a denied write left a session marked reviewed with `no proposals`, and nothing was reported. Such sessions look the same as honest empty reviews, so you pick the date:

```sh
navyk requeue --all-since 2026-12-01
```

This queues again every session reviewed with `no proposals` since that date, whose transcript still exists, up to `review.queue_max`. The whole session is read again. It needs the owner code, respects the pass lock and the off-switch, and writes one `requeue` entry per session to the ledger. `navyk doctor` shows the drafts folder in use and fails when it is below a `.claude` folder.

A review whose output says a write was denied, with no drafts written, is not marked reviewed. It is recorded as `E_REVIEW_DENIED` and tried again later.

## How do I find a damaged skill or a stuck proposal?

`navyk skills` adds a line for each skill whose `SKILL.md` cannot be read, has no frontmatter or fails the lint rules, and one line for proposals that wait for approval longer than `problems.stuck_staged_days`. See [see your skills](see-your-skills.md) and [approve a proposal](approve.md).

## How big can the logs get?

They cannot grow without bound. [State and disk use](../explanation/state-and-disk-use.md) lists every file with its limit, and [ADR 0032](../adr/0032-bounded-logs-and-a-problem-record.md) explains the decision.
