# 0037: Lessons are linted for shape and skills carry usage signals

Status: Accepted

## Context

The writer already checks evidence, risky claims and the form of a skill. It did not check what a skill says. A review can still write a log of one session ("today the build failed, session 3f2a...") or a negative claim ("the linter does not work with this config") that goes stale and keeps later sessions from trying. The reviewer prompt named the preferred order of changes but not what to leave out.

The curator judged skills by idleness alone. A skill that the writer patched again and again, and that no session loaded afterwards, looked healthy to it.

## Decision

- The reviewer and curator prompts state what not to capture (environment-specific failures, one-off setup problems, claims that a tool does not work, transient errors, unresolved failures, the owner's frustration as a reason) and how a lesson is shaped (a class of problem with the way out, one fact in one place, a trigger in the description). The wording lives in `agents/` and in the message catalog. A test requires the sections.
- The writer lint gains three warnings: `session-reference` (today, this session, a dated "on 2026-12-01"), `session-id` and `negative-claim`. They are warnings, not errors, because a regular expression cannot tell a stale claim from a real constraint. The patterns and the hit count that warns are in `[lint]` of the defaults, so an operator can tune or switch them off (`lint.session_log_hits_min = 0`). They read the prose of the body and skip code blocks. A warning lands in the ledger entry of the write, as the other lint warnings do.
- Per skill, `navyk skills` and the curator inventory show the last use, the uses in the last `curator.usage_window_days` days, the number of patches, and whether a session used the skill again after its last patch. Uses come from the transcripts, as before (Skill calls, slash commands, reads of the skill file). Patches come from the ledger.
- An agent-made skill with at least `curator.review_patches` patches and no use after the last one is flagged for review. The flag changes nothing by itself: the curator sees it and may rewrite or fold the skill. Idleness rules for archiving are unchanged.
- `navyk apply-curator --dry-run` takes the same archive decisions and plans the waiting drafts without writing a file, a ledger row or a snapshot. It needs no owner code because it only reads.
- Every curator pass, scheduled or by hand, appends one `curate` row to the ledger: counts of skills seen, archived, merged, flagged and kept, the names, and one reason code per name. It holds no skill text. `navyk log` shows it.

## Consequences

- Warnings can be wrong. A skill that must say "never use X" keeps working: the pattern aims at claims of the form "X does not work".
- A background review session that reads a skill file counts as a use, as it did before. The reuse signal is therefore an upper bound.
- The ledger gains a row type that rollback ignores. An older version of navyk shows it in `navyk log` as a plain action line.
