# 0030: Learning does not depend on SessionEnd, and a limit is not a content failure

Status: Accepted

## Context

A review needs the session to reach navyk. Many sessions never fire `SessionEnd`: a killed terminal, a window that stays open for days. Reviews also fail for reasons that have nothing to do with the session. A usage or weekly limit stops the reviewer, and a permission denial stops it from writing its drafts. Counting those against `review.max_attempts` gives up on a session that would review fine an hour later. Very long sessions have a third problem: one pass cannot read all of them.

## Decision

- **Catch-up.** At a `SessionStart` and at a `Stop` checkpoint, navyk queues earlier transcripts of the same project that look finished: untouched for `review.catchup_settle_seconds`, changed within `review.catchup_days`, long enough, never queued and never reviewed. It reads at most `review.catchup_scan_max` files newest first, queues at most `review.catchup_max`, and stops after `review.catchup_seconds`, so the hook stays inside its time limit. A transcript that was skipped as short or as a review run is remembered with its modification time and is not read again until it changes. The queue limit and the review switch apply as for every other path.
- **Mid-session review is on by default.** `review.mid_session` is `true`. A Stop checkpoint queues the session after `review.mid_session_every` new tool calls, a compaction after any new tool call, and never when no tool call is new. One pass runs at a time under the lock.
- **Incremental passes.** A pass reviews at most `review.pass_tool_calls` new tool calls after the offset stored in the queue row (`reviewed_tool_calls`). When the session has more, the rest goes back into the queue and the next pass continues there. No session is marked reviewed beyond what a pass read. The digest still cuts at `digest.max_chars` for a pass with unusually long messages. It cuts assistant and tool lines from the middle and keeps every owner turn of the pass (cut evenly to `digest.user_floor_chars` at the least), because a quote must be an owner turn ([ADR 0034](0034-evidence-is-the-owners-words-about-the-lesson.md)) and a digest without them blocks all learning. Compaction summaries (`isCompactSummary`, or text that starts with `digest.summary_prefix`) are model-written, so they are no owner turns, no evidence and show as one short line.
- **Deferral.** A reviewer run whose output matches `review.limit_patterns`, or `review.denied_patterns`, is a deferral. It gives its attempt back, records the reason in the queue row and waits `review.deferral_minutes`. After `review.max_deferrals` deferrals in all, no automatic pass picks the session up, so no chain of spawned passes is endless. A clean exit with no draft and a denial pattern counts too, because a denied write often ends without an error. The patterns are configuration because the output of the `claude` command is not a stable interface. `navyk doctor` and the session notice name the sessions that wait for these reasons.
- **Announcement.** A skill written mid-session is named at the next `UserPromptSubmit`, once. That event accepts `additionalContext` in the [hooks reference](https://code.claude.com/docs/en/hooks). `Stop` also accepts it but continues the conversation, which would start an unrequested turn.
- **Session start context.** The rule is followed by the names and one-line descriptions of the navyk-made skills, capped by `context.skills_max`, `context.skills_chars` and `context.description_chars`. Hidden characters and line breaks are folded away, and a description with injection phrasing is cut to its name.

## Consequences

- A session that nobody closed is learned from at the next start of the same project, and a long one in parts.
- A weekly limit costs a few retries, not the session.
- The default cost is higher: a review runs in the middle of long sessions. `review.mid_session = false` restores the old behaviour.
- The patterns can miss a new wording of a limit. The session then counts a normal failure, which is the old behaviour.
