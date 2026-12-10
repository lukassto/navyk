# Learn a skill from a source

`/navyk:learn` turns a directory, a notes file or the current conversation into a skill proposal, when you ask for it. The proposal is a draft. The same writer that handles review drafts decides on it, so it needs evidence, is scanned and linted, gets a snapshot and lands in the ledger. The skill never writes a skill file.

## How do I ask for it?

In a Claude Code session, run the command with your request as its arguments:

```text
/navyk:learn turn docs/release-notes.md into a skill about our release steps
```

Say what the skill is for. That sentence is your request, and the draft has to quote it. Claude reads the source with its normal read tools, so the reads appear in the session, then runs `navyk learn-draft <session>` and writes one `create` draft into the drafts folder it prints.

## How does the draft get decided?

Claude gives you a command to run in your own terminal:

```sh
navyk learn-apply <session> --code <code> --source docs/release-notes.md
```

The owner code comes from `navyk code` in your own terminal (it is also shown at the start of a terminal session), see [why](../explanation/design-choices.md#deciding-commands-need-an-owner-code). Claude never has it. Add one `--source` for every directory or file that you want treated as a source. Then the writer:

- accepts only `create` drafts,
- requires a quote of your request, and for a source also the tool call that read it, copied from the session,
- refuses a URL, remote code or other risky claim that did not run in the session or that you did not write,
- scans, lints and takes a snapshot, then records the change in the ledger with the source `learn`.

The output has one line per draft: applied, staged or refused with the reason.

## What counts as outside content?

A source outside the project, and outside the folders listed in `taint.trusted_roots`, is outside content. The draft is then tainted: it needs a tool call as evidence and may not carry URLs or commands at all. It waits for [approval](approve.md) when `policy.approval` is `tainted` or `on`. With the default `off` it is applied and marked tainted, and `navyk rollback <id> --code <code>` undoes it. A link that leads out of the project counts as outside. A source inside the project is treated like any other work in the session. If the session already used outside content for another reason, the same strict rules apply.

## What if my request is not found?

`navyk learn-draft` says how many learn requests it found in the session. It reads the arguments of the slash command, named in `learn.command_names`. If it found none, state the request again in a plain message and quote that message in the draft.

## What does it not do?

It creates new skills only. Patching an existing skill is the review's job, and a hand-written skill needs [adoption](adopt-a-skill.md) first. See [why](../explanation/design-choices.md#learning-from-a-source-on-request).
