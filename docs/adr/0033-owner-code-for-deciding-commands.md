# 0033: Deciding commands need an owner code

Status: Accepted

## Context

[Staged approval](0011-staged-approval.md) holds proposals from tainted sessions for the owner. But `navyk approve <id>` is an ordinary command. The agent that read a poisoned page can run it, so the session that was taken over could approve its own proposal. The same holds for `reject`, `rollback`, `restore`, `retry`, `apply` and `apply-curator`, which decide on staged items or change history.

A guard has to rest on something the model never receives. Claude Code runs the owner's own `!` commands and the agent's Bash calls the same way, so a marker in the environment cannot tell them apart.

## Options

- **a. A code shown only to the owner.** At session start the hook creates a random code and returns it in `systemMessage`. The Claude Code hooks reference describes that field as a "warning message shown to the user", and describes `additionalContext` and plain stdout as the ways into the model's context. navyk stores only a SHA-256 hash, and the deciding commands need `--code`.
- **b. Refuse inside a child or non-interactive run.** Claude Code does not mark the Bash calls of an agent differently from the owner's `!` commands, so there is nothing reliable to test. A TTY check fails the same way, because the agent's shell may or may not have one. Rejected.
- **c. A pending-approval file the owner flips outside the session.** The agent can write that file with the same Bash tool, so it proves nothing unless a permission rule stops it, and it adds a second step for the owner. Rejected.

## Decision

Option a.

- `approval.require_owner` is on by default. At every SessionStart except a compaction the hook issues a code: 16 hex digits from the operating system's secure source, valid `approval.code_minutes` (60), at most `approval.codes_max` (10) valid at once. A new session or `/clear` shows a new one.
- The code is in the `systemMessage` and nowhere else. It is not in `additionalContext`, and the hash file `owner-codes.json` in the navyk home never holds the code.
- `approve`, `reject`, `rollback`, `restore`, `retry`, `apply` and `apply-curator` take `--code`. Without a valid one they stop with `E_OWNER_REQUIRED` before any service runs. The message does not say whether the code was wrong or expired. `staged`, `approve <id> --show`, `doctor` and the other read commands stay open.
- The code stays valid for its whole lifetime instead of being used up. The owner approves several items with one command each, in a normal terminal.
- `navyk doctor` shows whether the proof is on and how many codes are valid. `setup` prints the permission rule below.
- The `approve` skill tells Claude to hand the owner the command and never to look for the code.

## What this does not stop

- An agent that can run any program can read `owner-codes.json` and write its own hash into it. Claude Code `Read` and `Edit` deny rules cover its file tools and the common file commands, but not a script that opens the file itself. The recommended rule is `{"permissions": {"deny": ["Read(~/.claude/navyk/**)", "Edit(~/.claude/navyk/**)"]}}`. The syntax is from the Claude Code permissions reference. Its warning says a Python script can still read a denied file, so the strong answer is the sandbox.
- Claude Code stores the output of a SessionStart hook, with the `systemMessage`, in the session transcript on disk. An agent that may read the transcripts under `~/.claude/projects` can find a code that has not expired. The short lifetime limits that. A `Read` deny rule for that folder closes the file tools.
- A code typed after `!` in Claude Code becomes part of the conversation. The owner should use a separate terminal, and the code then expires.
- An owner who is talked into running a command is not protected. See [what we do not stop](../explanation/what-we-do-not-stop.md).

## Consequences

- The tainted-session answer in the [threat model](../explanation/threat-model.md) now holds against an agent that only uses the navyk command line and the file tools.
- Every test and script that calls a deciding command passes a code. Tests use a fake environment with a counter for the random source and a fake clock for expiry.
- `approval.require_owner = false` restores the old behaviour and `doctor` says so.
