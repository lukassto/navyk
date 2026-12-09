# 0035: Subagents teach without tainting every session

Status: Accepted

## Context

[ADR 0010](0010-taint-tracking.md) made every subagent call taint the session, because a subagent's answer comes back as a plain tool result. Someone who works with subagents all day then has only tainted sessions, and every lesson waits for approval. At the same time the reader dropped the subagents' own turns (`isSidechain`), so what a subagent did was invisible.

Claude Code keeps a subagent's transcript next to the session: `<session>.jsonl` has a folder `<session>/subagents/` with one `agent-<agent id>.jsonl` per subagent and a small `agent-<agent id>.meta.json`. The result of the Agent call in the main chain carries the `agentId`. The `SubagentStop` hook exists and receives `agent_transcript_path` and `last_assistant_message`.

## Decision

- `taint.agent_types` is empty by default. A call of the Agent tool no longer taints on its own. A person can still list agent types, or `"*"`, to get the old rule.
- The review reads every subagent transcript of the session: the agents named in the results of the main chain's Agent calls and every `agent-*.jsonl` in the folder. Their tool calls go through the same classification as the main chain's (web tools, MCP tools, fetch commands, reads outside the project). A hit taints the session and is named `subagent:<source>`.
- A subagent that was started but whose transcript is missing or unreadable taints the session as `subagent:unreadable`, and one `E_SUBAGENT_UNREADABLE` row goes to the problem record. The session fails closed.
- Lessons may rest on subagent work. What a subagent wrote is assistant-side text. The "user" turn of a subagent file is the prompt the model wrote for it and is not read at all. A quote counts as the owner's words only when it is a user turn of the main chain ([ADR 0034](0034-evidence-is-the-owners-words-about-the-lesson.md)). Tool inputs of subagents count as tool calls that ran, so a command they ran can ground a claim, and any fetching command taints first.
- The digest shows the last `digest.subagent_lines` lines of subagent work, marked `SUBAGENT`, and none of their prompts.
- The `SubagentStop` hook is not used. The transcript is complete when the session ends, the review reads the folder anyway, and a hook that queued paths would add a second source of truth and a way to miss agents that never reached the hook. If it is added later it may only queue and must never write.
- The recall index applies the same rule when it labels a session `tainted`.

## Consequences

- Sessions with many harmless subagents can teach without staging.
- A subagent that browses the web taints the session, as the main chain would.
- A subagent's text can still carry planted content into a lesson only through the owner-quote rule, which it cannot satisfy.
- Subagent files are read whole at review time. Hooks at `SessionEnd` and checkpoints still read the main chain only, up to the tool call cap.
