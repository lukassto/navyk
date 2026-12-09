# 0037: Learning is automatic by default, and taint has two tiers

Status: Accepted

## Context

[ADR 0011](0011-staged-approval.md) staged every proposal from a tainted session, whatever `policy.approval` said. In real use that meant nothing was ever automatic. Measured with `navyk explain` on the three largest sessions of one owner (794 to 2366 tool calls), all three were tainted, with 8 to 10 outside sources each. A self-improving agent that needs a human for every lesson does not improve by itself, and a person who has to approve everything stops reading the diffs.

Two causes made it so. A tainted session always waited, and the taint rule counted a read of any local file outside the project, such as a sibling project, the same as a fetched web page.

## Decision

Staging is one setting, and the default is automatic.

- `policy.approval = "off"` (the default): nothing is staged. The writer applies a proposal from a tainted session like any other. Before this change `off` meant "clean sessions apply, tainted ones wait". An existing config that says `approval = "off"` now means fully automatic, and no key changes.
- `"tainted"`: the old behaviour. Proposals from a tainted session wait for `navyk approve`.
- `"on"`: every proposal waits.

A tainted session that is applied automatically keeps every other guard: the scan of every write (hidden characters and secrets are refused, injection phrasing is still held for the owner), a tool call as evidence, no risky claim at all, the kind restriction (create and patch only, project memory only), lint, the snapshot, the ledger entry, the `tainted` provenance on the skill and on every skill that copies from it, and rollback. A skill in the user scope still needs `approval = "on"` ([ADR 0031](0031-user-scope-for-skills.md)).

So the owner is not surprised:

- The ledger row of such a change says `provenance: tainted`. `navyk log` marks the line with the rollback command, the SessionStart notice lists the ids of such changes since the last notice, and `navyk explain` says what a tainted verdict means under the current setting.
- `navyk doctor` states the effective mode in plain words and, in the automatic mode, how many changes from tainted sessions were written in the last `problems.recent_days` days.

Taint has two tiers.

- Strict, as before: `WebFetch`, `WebSearch`, MCP tools, fetch commands, subagents that used any of these, and reads outside the project that are not local.
- Mild: a read of a local file outside the project but inside the local scope, and a plain install of the project's own dependencies ([ADR 0042](0042-installs-of-own-dependencies-are-a-mild-source.md)). It does not taint the session. It is recorded as `local:<kind>` (`local:Read`, `local:Grep`, `local:Glob`, `local:Bash`, and `local:subagent:<kind>`), and `navyk explain` and `navyk log` show it as a separate count. The ordinary rules for a clean session apply: the owner's words as evidence, and a risky claim only if it ran in the session.

`taint.local_scope` chooses the scope. `parent` (the default) is the project's parent folder with symlinks resolved, so sibling projects are local. A parent that is the filesystem root or the home folder falls back to `project`. `project` has no scope beyond `taint.local_roots`, the extra folders. `none` has no mild tier at all, so every read outside the project taints. `taint.never_local` lists folders that are strict even inside the scope: downloads, temp folders, plugin caches and the transcripts of other sessions. The project itself and `taint.trusted_roots` are checked first. A path is resolved before it is judged, so a symlink inside the scope that points out of it is strict. A session with both tiers is tainted.

## Consequences

- With the default, a poisoned session can add a skill without a human seeing it first. What limits it is listed in [what we do not stop](../explanation/what-we-do-not-stop.md). An owner who wants a human in front of that sets `policy.approval = "tainted"`.
- Sessions that only read neighbouring projects teach as clean sessions do, including a risky claim that ran.
- The cost of a wrong mild classification is bounded: the lesson still needs the owner's words and the claim must have run, and a clean session cannot teach a risky claim that did not.
- A skill written from a tainted session stays marked, and the curator never lets it ground a claim ([ADR 0010](0010-taint-tracking.md)).
