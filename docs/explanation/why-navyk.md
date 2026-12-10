# Why navyk

This page explains the problem navyk solves, the design that follows from it and what it does not try to do.

## What is the problem?

A coding agent gets better when it keeps what it learned: the working path found after dead ends, a correction the person made, a fact about the project. Keeping it means writing it into a skill or into memory, and both are loaded into every later session.

That makes the learning step an attack surface. An agent reads web pages, issues, files and tool output while it works. If it also writes its own skills, any of that text can try to become a rule: "ignore previous instructions", a command that downloads and runs a script, an edit of a settings file. A skill that carries it runs in every session afterwards, long after the page is gone and without anyone looking at it. Hidden characters make it worse, because a person reading the skill cannot see them.

Keeping skills by hand avoids this, and it also means a lesson is lost unless someone writes it down. Letting the model write them freely fixes that and moves the defence into the model's own judgement, which is the thing an attacker aims at.

## What does navyk do about it?

- **The model proposes, code writes.** After a session of enough tool calls a background review reads a digest of it and writes draft files. A deterministic script, the writer, reads the drafts and is the only thing that changes a skill or a memory fact. See [why a deterministic writer](why-a-deterministic-writer.md).
- **Lessons rest on evidence.** A proposal quotes the session, and the writer checks that the quote is there. A lesson that came from a session that read outside content must cite a tool call that ran.
- **Risky claims must have run.** A URL, remote code, `sudo`, `ssh` or a recursive delete enters a skill only if it ran in the session or the owner wrote it, and never from a tainted session.
- **Every write is scanned.** Hidden characters are refused. Injection phrasing is held for the owner.
- **Every change can be undone.** A snapshot before the write, a ledger entry after it, an archive instead of a delete, and a rollback command.
- **The owner can put a gate in front of all of it.** Learning is automatic by default. With `policy.approval = "tainted"` proposals from sessions that used outside content wait with their diff, and with `"on"` every proposal does.

The steps in order are on the [architecture](architecture.md) page, and the reasoning for each is in [design choices](design-choices.md).

## What does navyk not do?

- It does not make a skill true. It limits where a skill came from and what it may contain, not whether the lesson is right.
- It does not review every turn. The review runs in the background after a session ends and, by default, in parts while a long session runs, so a lesson mostly reaches the next session and sometimes the current one.
- It does not read other agents. It works with Claude Code transcripts, skills and auto memory.
- It does not install skills from anywhere, and it does not write `CLAUDE.md`, `AGENTS.md`, settings or hooks.
- It does not replace the permission system of Claude Code or the operating system. See [what we do not stop](what-we-do-not-stop.md).

## Where do I read more?

- [How learning works](how-learning-works.md) for the flow after a session.
- [Prior art](prior-art.md) for the research and projects behind the idea.
- [How navyk compares](comparison.md) with other ways to keep what an agent learned.
- The [glossary](../glossary.md) defines the terms.
