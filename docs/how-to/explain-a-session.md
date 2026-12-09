# Explain a session

A session that taught nothing looks the same as a session with nothing to teach. `navyk explain` tells them apart. It runs the same steps the review runs on a transcript, without a model, and prints numbers and verdicts. It never prints session text, never writes to the queue, the problem record or the digests folder, and never starts a review.

## How do I run it?

```sh
navyk explain <session-id>
navyk explain <path-to-transcript>
navyk explain <session-id> --json
```

A session id is looked up in the queue, then in the reviewed list (both record the transcript path), then in every folder below the projects folders. There are two: the configured one (below the navyk home when `NAVYK_HOME` is set, or `NAVYK_PROJECTS_DIR`) and the default `~/.claude/projects`, where Claude Code keeps writing transcripts even when the navyk home is relocated. A path must lead to a file inside one of them, or the command stops with `E_EXPLAIN_OUTSIDE`. An id or path without a transcript stops with `E_EXPLAIN_NOT_FOUND`. The session does not need to be queued: this is also how you look at a session that was never reviewed.

## What does it print?

- **Transcript.** Tool calls, owner turns (main chain, plain text, not model-written), how many of them are long enough to quote (`evidence.min_chars`), the compaction summaries and injected entries that are skipped, and lines that look like a turn but are damaged.
- **Subagents.** How many subagent transcripts were read and how many could not be.
- **Digest.** Its size against `digest.max_chars`, the share of skill text, the tool calls this pass reads (a long session is read in several passes of `review.pass_tool_calls`), and the owner turns in the window: how many the digest kept, cut short and dropped. A dropped owner turn is a defect. The assistant and tool entries that were left out to fit are counted too.
- **Taint.** The outside sources found, such as `Bash:fetch`, `WebSearch`, `Read:outside-project` or `subagent:Agent:general-purpose`. A tainted session may only create or patch and every proposal needs a tool call as evidence. It is staged for you only when `policy.approval` is `tainted` or `on`. The next line, `local reads`, counts local files near the project (`local:Read`, `local:Bash`), which do not taint the session. See [how learning works](../explanation/how-learning-works.md).
- **Evidence.** The number of owner turns that can serve as a quote. A clean create or patch needs at least one. With none, the line says `no owner turn available`.
- **Review state.** `review.enabled` (and the off-switch file), `review.min_tool_calls`, `review.mid_session`, and where the session stands: queued with its attempts and deferrals, waiting because of a limit, or reviewed with its note.
- **Verdict and next step.** One line each.

## What do the verdicts mean?

| Verdict | Meaning |
| --- | --- |
| enough material | The session has owner turns in the digest and one of them can serve as a quote. |
| tainted: proposals are limited | As above, but outside content was used, so a proposal needs a tool call as evidence and carries no risky claim. It waits for your approval only when `policy.approval` is `tainted` or `on`. |
| session too short | Fewer tool calls than `review.min_tool_calls`. |
| no owner turns in the transcript | Only injected entries and summaries, so nothing can be quoted. |
| no owner turns survive the digest | The transcript has owner turns, but none reached the digest. This is a defect in navyk, please report it. |
| owner turns are too short to quote | Every owner turn is shorter than `evidence.min_chars`. |

## What do I do next?

The last line names the step: `navyk retry <id>` for a session that is given up, wait for one that backs off or waits in the queue, `navyk requeue --all-since <date>` for one that was reviewed with `no proposals`, or turn the review on. See [see what went wrong](see-what-went-wrong.md) for those commands.
