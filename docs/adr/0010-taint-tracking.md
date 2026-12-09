# 0010: Track whether a session read outside content

Status: Accepted, amended by [ADR 0037](0037-learning-is-automatic-by-default-and-taint-has-two-tiers.md)

## Context

A session that fetched a web page, ran an MCP tool or read a downloaded file may have read text written by an attacker. A lesson learned from such a session can be a lesson the attacker planted. Evidence that "it ran" does not help, because the agent may have been talked into running it.

## Decision

- The digest step records whether a session consumed untrusted content. A session is tainted when it used a tool in `taint.tools` (`WebFetch`, `WebSearch`), a tool whose name starts with a prefix in `taint.tool_prefixes` (`mcp__`), a subagent that itself used one of these sources or whose transcript cannot be read ([ADR 0035](0035-subagents-teach-without-tainting-every-session.md)), a shell command matching `taint.fetch_commands` (`curl`, `wget`, `git pull`, `gh`, `glab`, `npx` and other runs from a registry, global and remote installs, `ssh`, `nc`, Python HTTP calls and more, with quotes and backslashes removed first), a shell command in `taint.bash_readers` that names an absolute path outside the project, or a call of a tool in `taint.path_tools` (`Read`, `Grep`, `Glob`, `NotebookRead`) on a path outside the project and outside `taint.trusted_roots` while `taint.read_outside_project` is on. Paths are resolved first: `..` is folded, a relative path is relative to the project, and both the raw and the resolved spelling of the project count as inside.
- Proposals from a tainted session are tainted. For them:
  - no risky claim at all: a URL, remote code, `sudo`, `ssh` or a recursive delete is refused with `E_RISK_TAINTED`, even if it ran;
  - at least one piece of evidence must be a `tool_call` that ran in the session;
  - only `create` and `patch` of skills, and memory facts of type `project`, are allowed (`E_POLICY_TAINT_KIND`);
  - the proposal always goes through staged approval, whatever `policy.approval` says ([ADR 0011](0011-staged-approval.md)).
- With `policy.web_learning = "off"`, a tainted session teaches nothing.
- Provenance is recorded: skills and memory facts carry `provenance: clean` or `tainted` and `source_session` in their metadata, and every ledger entry carries `provenance` and `session`. A patch from a tainted session marks the skill tainted, and taint stays. A curator change that touches, merges or copies from a tainted skill is tainted. The pipeline compares the text with the tainted skills itself, because the `from_skills` list comes from the model. A tainted skill is never ground for a claim.

## Consequences

- A session that touched the web can still improve skills, but only with the owner's eyes on the diff.
- The trusted roots are only `~/.claude/skills` and `~/.claude/CLAUDE.md`. Plugin caches and other sessions' transcripts under `~/.claude` are outside content.
- Reading a file outside the project counts as outside content by default. A person who often reads sibling repositories can add their folders to `taint.trusted_roots`.
