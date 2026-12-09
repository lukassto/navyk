# 0040: Learning from a source on request goes through the same writer

Status: Accepted

## Context

The review learns from finished sessions. An owner may also want to hand navyk a directory, a notes file or the current conversation and say: make a skill from this. That is a second way into the library, and a source is more exposed than a session: a directory of notes may come from someone else, and its text is exactly what a poisoned page looks like to a model.

## Options

- **a. A second write path** that trusts the request. Rejected: it would skip every check that the review path has.
- **b. A skill that lets the model write the skill file.** Rejected: only the writer changes skills.
- **c. A draft that the same judge decides on**, with the source's reach added to the taint rules.

## Decision

Option c.

- `/navyk:learn` is a skill that only the owner starts. Claude reads the source with its normal tools, so the reads are in the session, runs `navyk learn-draft <session>` and writes one draft into a drafts folder outside `.claude` ([ADR 0036](0036-drafts-live-outside-the-claude-folder.md)).
- `navyk learn-apply <session> [--source <path>]` needs the owner code ([ADR 0033](0033-owner-code-for-deciding-commands.md)). It reads the transcript of the session by its id, builds the facts as for a review, and sends every draft through the same judge, scan, lint, evidence check, staging and ledger. The source of the entry is `learn`.
- The owner's request is the argument text of the learn command. It is added to the owner's words of the session because Claude Code marks the command echo as a command and not as plain text.
- Evidence is that request, quoted, plus the tool call that read the source when there is one. A draft without them is refused.
- A source outside the project and the trusted roots is strict taint, whether the transcript shows the read or only the owner names the path. A path is resolved first, so a link out of the project counts as outside. A tainted draft always waits for approval and may not carry URLs or commands.
- Only `create` drafts are accepted. A patch needs the read-before-write guard of the review, and a hand-written skill needs adoption first ([ADR 0039](0039-adopting-hand-written-skills.md)).

## Consequences

- There is no new write path. Every limit that holds for a review draft holds here.
- The owner has to run one command in their own terminal for each draft. That is the cost of keeping the code away from the model.
- The learn request is found only when the session records the slash command in the usual form. If it does not, the owner states the request in a plain message and the draft quotes that.
