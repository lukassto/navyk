# Memory facts

Besides skills, the background review can write short facts about you or your project into the auto memory of Claude Code. This page says what is written, where, the limits, and how to switch it off.

## What does navyk write?

One small file per fact, plus one line in the index `MEMORY.md`, in the memory folder of the project: `~/.claude/projects/<project>/memory/`. The project is the git root of the folder you worked in, or the folder itself when there is no repository. Claude Code loads that index at the start of every session. A fact file has a name, a one-line description, a type and a short body, and navyk marks it in its front matter with `origin: navyk`, the taint (`provenance`) and the session it came from (`source_session`).

The types are `user`, `project`, `feedback` and `reference`:

- `user` and `project` are written without a quote (`memory.auto_types`).
- `feedback` needs a quote of your own words in the session that contains a general word such as always, never or from now on (`memory.general_words`). The quote must really appear in your turns.
- `reference` is refused unless you add it to `memory.auto_types`.
- A session that used outside content may write `project` facts only.

## What are the limits?

- A fact body has at most `memory.max_chars` (1200) characters, because every session loads it.
- The index stays within `memory.index_max_lines` (200) lines and `memory.index_max_bytes` (25000) bytes, the amount Claude Code loads. A full index refuses the fact with `E_MEMORY_FULL`.
- A new fact that says nearly the same as a fact of navyk's own with the same type (word overlap above `memory.similarity`, 0.6) is merged into it.
- A fact you wrote by hand is never replaced (`E_MEMORY_HAND_WRITTEN`).

## What is scanned?

The writer scans every fact like a skill, with the memory patterns added, and refuses injection phrasing in a fact in every mode. A fact may not carry a URL, host name, IP address, e-mail address, shell line or risky claim, so nothing in memory can be followed or run (`E_MEMORY_LINK`). A fact waits for [approval](approve.md) under the same rules as a skill: always with `policy.approval = "on"`, and from a tainted session with `"tainted"`. A curator proposal for memory always waits.

## How do I see and undo a fact?

`navyk log` lists the change as a memory entry. `navyk rollback <id> --code <code>` restores the snapshot, see [roll back a change](rollback.md). The files are plain text, so you can read or edit them. navyk may merge a new fact into any fact that still has `origin: navyk`. Remove that line from a fact to take it over, and navyk leaves it alone. With `NAVYK_HOME` set, the memory folder is below `$NAVYK_HOME/projects`, see [configure navyk](configure.md).

## How do I switch it off?

Set `memory.enabled = false`. The writer then refuses every fact with `E_MEMORY_OFF`. Facts that exist stay where they are. The keys are in the [configuration reference](../reference/config.md).
