# 0036: Drafts live outside the .claude folder

Status: Accepted

## Context

The background reviewer runs `claude -p --permission-mode dontAsk` with `Read`, `Grep`, `Glob` and `Edit(//<drafts>/**)`, and saves its drafts with the Write tool. navyk kept the drafts in `~/.claude/navyk/drafts/<session>/`.

A first real run produced no proposal for any session. One review log said: `The Write tool was denied ("don't ask" mode) when I tried to save the draft file.` navyk marked the session reviewed with the note `no proposals`, and `navyk problems` showed nothing.

Two probes with a real `claude -p` and the same flags, with only the drafts folder changed:

| Drafts folder | Result |
| --- | --- |
| `<tmp>/.claude/navyk/drafts` | The write was denied. |
| `<tmp>/state/drafts` | The reply was "Done" and the file existed. |

So Claude Code denies every write below a folder called `.claude` in dontAsk mode, even with a matching allow rule. Reads below `.claude` are not affected: the digests there were read in every real log.

## Decision

- The drafts folder is resolved once at load time. A set `paths.drafts_root` wins. Otherwise an explicit `NAVYK_HOME` keeps the drafts below it (tests and relocated installs). Otherwise it is `$XDG_STATE_HOME/navyk/drafts`, or `~/.local/state/navyk/drafts`.
- The path has its symbolic links followed (`/private/tmp` on macOS). The allow rule and the prompt carry that same string, so what the tool sees is what the rule names.
- Digests stay in the navyk home, because reading there works. The curator and the evals use the same drafts folder.
- `navyk doctor` prints the drafts folder and fails the line with `E_DRAFTS_IN_CLAUDE` when it has a `.claude` component.
- Housekeeping removes the old `drafts/` folder of the navyk home when it is not the drafts folder in use.
- A reviewer that wrote no drafts and whose output matches `review.denied_patterns` is a permission failure: a problem row with `E_REVIEW_DENIED`, the attempt given back, and the session is not marked reviewed. The patterns now cover `was denied`, `"don't ask" mode`, `dont ask mode` and a write that is not allowed.
- `navyk requeue --all-since <date>` queues again every session reviewed with `no proposals` since that date. It needs the owner code. Sessions reviewed with the old behaviour cannot be told apart from honest empty reviews, so the date is the owner's choice.

## Consequences

- The drafts are no longer below the folder that the deny rules of `navyk setup` cover. Drafts were always untrusted input that the writer checks, so this adds no trust.
- A review that a permission rule denies is visible and retried, not silently empty.
- A pattern can match an honest review that talks about a denial. The cost is a deferral, at most `review.max_deferrals` times.
