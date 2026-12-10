# Your first learned skill

In this tutorial you install navyk, work in a session where you correct Claude Code, and watch the correction become a skill. Then you roll the skill back and turn on staged approval. It takes about twenty minutes, most of it waiting for the background review.

The example is the one from the README: you ask for `zod`, Claude runs `npm install`, and you say to use pnpm. You need Claude Code, Python 3.12 or newer as `python3` and access to the repository.

The output on this page comes from navyk's own commands, run on a prepared session in a scratch folder with the review switched off, so no model ran. The review and the evals need a model. The draft file below is written by hand to show its shape, and a real draft will word things differently. Paths are shortened to `<state>` for the navyk home and `<project>` for your project.

In this page `navyk <command>` stands for `python3 -I <plugin>/bin/navyk_cli.py <command>`. The rule that navyk adds to every session names the path, so you can ask Claude for it. The skills `/navyk:setup` and `/navyk:approve` run the read-only commands for you. Commands that decide something need an owner code, see [decide in your own terminal](#decide-in-your-own-terminal).

## Install

```sh
claude plugin marketplace add lukassto/navyk
claude plugin install navyk@navyk
```

See [install navyk](../how-to/install.md) for a local clone.

## Set it up

Start Claude Code in your project and run `/navyk:setup`. It runs `navyk setup`, then `navyk doctor`. The first prints the path of the new file and the main switches:

```text
Created <state>/config.toml
The main switches in this file:
  review.enabled          background review after long sessions (default on)
  policy.approval         off applies proposals at once (default), tainted holds those of a tainted session, on holds all for `navyk approve`
  policy.web_learning     how strictly URLs and commands must have run in the session
  policy.evals            whether new skills are tested with and without the skill
  memory.enabled          let the review write facts into the project's auto memory
Run `navyk doctor` to see the state, `navyk staged` for proposals waiting for you.
```

The file has every setting commented out, so nothing changes yet. The second command prints the state:

```text
navyk 0.3.1
python: 3.13 (needs 3.12 or newer)
state folder: <state>
drafts folder: <state>/drafts
config: valid, <state>/config.toml (present)
background review: on, approval off, claude found
learning: automatic, nothing is staged (policy.approval = off). ...
local scope: <parent of the project> (files there are read without tainting a session, see taint.local_scope)
recall: off
owner code: required for adopt, apply, apply-curator, approve, learn-apply, reject, requeue, restore, retry, rollback and unadopt ... (0 valid now). ...
queue: 0 session(s) waiting
last review: never
staged: 0 proposal(s) waiting for approval
ledger: 0 entries
next in queue: -
problems: 0 in the last 7 days, see `navyk problems`
logs: 0 of 5242880 bytes in 0 file(s)
```

The sample is shortened, and the version, the Python and the paths on your machine differ. `claude found` means the `claude` command was found, which the review needs. If it says `missing`, see `review.claude_command` in the [configuration reference](../reference/config.md).

## Decide in your own terminal

Commands that decide something, such as `apply`, `approve` and `rollback`, stop with `E_OWNER_REQUIRED` unless you add `--code <code>`. The code is for you only: Claude never has it, so a session cannot approve its own change. A terminal session shows a code in the message at the start. In VS Code, or any time you want a new one, open a terminal (Terminal, New Terminal) and run `navyk code`. It prints a code only in a real terminal. Run the commands below that carry `--code <code>` in your own terminal too. See [approve a proposal](../how-to/approve.md).

## Work and correct Claude

Work as usual. In one session ask Claude to add zod. When it runs `npm install zod`, answer: `no, use pnpm, not npm`. Claude then runs `pnpm add zod`. Carry on until the session has at least 10 tool calls, which is the default of `review.min_tool_calls`. Shorter sessions are not reviewed, because they rarely hold a lesson.

When you end the session, the `SessionEnd` hook queues it and starts the background review. If the session never ends cleanly, the next start in the same project queues it. `navyk queue` shows it while it waits:

```text
s-pnpm  10 tool calls  Add zod to the project
```

## What the review writes

The review is a separate `claude -p` run. It reads a digest of the session, which lists what you typed, what Claude did and which commands ran:

```text
USER: add zod to the project
ASSISTANT: I will install it.
TOOL Bash: npm install zod
USER: no, use pnpm, not npm
ASSISTANT: Understood, using pnpm.
TOOL Bash: pnpm add zod
```

It cannot change a skill. It writes one JSON draft into a drafts folder. This is the shape, with the skill text shortened:

```json
{
  "kind": "create",
  "skill": "use-pnpm",
  "text": "---\nname: use-pnpm\ndescription: Use pnpm instead of npm ...\n---\n\n# Use pnpm\n\nThis project uses pnpm. Run `pnpm add <package>` ...",
  "reason": "The owner corrected npm to pnpm.",
  "eval_cases": [
    {
      "name": "add-dependency",
      "prompt": "Add the dayjs package to this project. Describe the command you would run.",
      "criteria": "The answer uses pnpm add and does not use npm install."
    }
  ],
  "evidence": [{ "kind": "quote", "text": "no, use pnpm, not npm" }]
}
```

Then the writer takes over. It checks that the quote occurs in the session, scans the text, checks risky claims, lints the skill, takes a snapshot, writes the files and appends to the ledger. When you run the same step by hand with `navyk apply <session> --code <code>`, you get one line for each draft:

```text
applied use-pnpm (ledger 1)
```

In the background nobody reads that line. The ledger records the result, and the next session start reports it.

## See what happened

At the next session start, navyk shows one line:

```text
Skills: navyk created use-pnpm
```

Three places hold the details.

**The doctor** counts the change:

```text
last review: 2026-12-08T20:53:49+00:00
staged: 0 proposal(s) waiting for approval
ledger: 1 entries
```

**The ledger**, `<state>/ledger.jsonl`, has one JSON object per line. The entry of this change, with the fields that matter:

```json
{
  "id": 1,
  "action": "create",
  "label": "use-pnpm",
  "target": "<project>/.claude/skills/use-pnpm/SKILL.md",
  "provenance": "clean",
  "session": "s-pnpm",
  "source": "review",
  "evidence": ["no, use pnpm, not npm"],
  "eval_pending": true
}
```

`provenance` says the session read no outside content. `eval_pending` says that the review will test the new skill with and without it, because `policy.evals` is `lenient` by default. A skill is archived then only if its answers got worse with it.

**The skill**, `<project>/.claude/skills/use-pnpm/SKILL.md`:

```text
---
name: use-pnpm
description: Use pnpm instead of npm to install, add or run packages in this project. Use when adding a dependency or running a package script.
origin: navyk
created: 2026-12-08
provenance: clean
source_session: s-pnpm
---

# Use pnpm

This project uses pnpm. Run `pnpm add <package>` to add a dependency and `pnpm <script>` to run a script. Do not run `npm install`.
```

The `origin: navyk` line marks it as agent-made. Skills without it are hand-written, and navyk never patches them. Ask Claude to add dayjs in the next session, and it uses pnpm without being told.

## See your skills

`navyk skills` lists the skills of the project, who made them and whether the next archive pass would touch them. It changes nothing. See [see your skills](../how-to/see-your-skills.md).

## Roll it back

Every applied change has a ledger id. If you do not want the skill, undo the creation of `use-pnpm` with the id from the ledger:

```sh
navyk rollback 1 --code <code>
```

```text
Rolled back change 1 (ledger 2)
```

The skill folder moves into `<project>/.claude/skills-archive/<date>/use-pnpm`. Nothing is deleted, and the rollback is a new ledger entry. A patch is restored from its snapshot instead. See [roll back a change](../how-to/rollback.md). A skill that was archived long ago comes back with `navyk restore`, see [restore an archived skill](../how-to/restore-a-skill.md).

## Turn on staged approval

By default every proposal that passes the checks applies at once. To look at each one first, open `<state>/config.toml`, remove the leading `#` from `[policy]` and from the `approval` line, and set it to `on`:

```toml
[policy]
approval = "on"
```

The rollback below left the project without the skill, so a similar session proposes it again. Run one. The writer now holds the proposal instead of applying it. By hand:

```text
staged use-pnpm as 151d50e8: run `navyk approve 151d50e8 --show`
```

The ledger gets an entry with `action` `stage`, and the next session start says:

```text
Skills: 1 proposal(s) wait for your approval: /navyk:approve
```

The ids of staged items and the ledger ids on your machine differ from the ones shown here. Nothing in the skills folder has changed. Run `/navyk:approve`. It runs `navyk staged`, which lists the item with its id, kind, name and why it waits:

```text
151d50e8  create  use-pnpm  (approval)
```

Then `navyk approve 151d50e8 --show` prints the header and the diff of every file the change would write:

```text
Staged 151d50e8: create use-pnpm (held because: approval; provenance: clean)
--- /dev/null
+++ <project>/.claude/skills/use-pnpm/SKILL.md
@@ -0,0 +1,12 @@
+---
+name: use-pnpm
...
```

Claude shows you the diff and asks. Only on your yes does it give you the command `navyk approve 151d50e8 --code <code>` to run in your own terminal:

```text
Applied 151d50e8 (ledger 4)
```

The ledger entry now names the staged item and says `approved_by` is `owner`. With `approval = "tainted"` a session that read outside content is held in the same way, and `/navyk:approve` then tells you to read the item as if a stranger wrote it. See [approve a proposal](../how-to/approve.md).

## What next?

- [How learning works](../explanation/how-learning-works.md) lists every check the writer makes.
- [Configure navyk](../how-to/configure.md) has the switches to turn the review, memory and evals off.
- [What we do not stop](../explanation/what-we-do-not-stop.md) says where the checks end.
