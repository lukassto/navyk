# 0044: Background events reach the mod through a file, and `navyk code` gives the owner a code

Status: Accepted. Amends [ADR 0033](0033-owner-code-for-deciding-commands.md) and [ADR 0043](0043-the-party-mod-ships-inside-the-main-plugin.md).

## Context

The mod of [ADR 0043](0043-the-party-mod-ships-inside-the-main-plugin.md) reacts to tool calls of the session only. The background review and the probation sweep run in their own process and write skills without any tool call, so the owner never saw or heard them. The hook message `systemMessage` at session start is not shown in the VS Code panel (version 2.1.340), and `additionalContext` reaches the model only. So in VS Code the owner also never learned the owner code of [ADR 0033](0033-owner-code-for-deciding-commands.md).

## Options for the events

- **a. A file that Python appends to and the mod reads.** A mod has file access through `$.fs`, and an absolute path is used as given.
- **b. A command hook that plays a sound.** Command hooks run in their own process and show nothing in the VS Code panel. Kept as a fallback only: it was not needed, because the mod can read files.
- **c. The mod runs `navyk` through `$.process`.** It starts a process on every turn and gives the mod more power than reading one file. Rejected.

## Decision for the events

Option a.

- **One writer path.** `NotifyingLedger` wraps the ledger in the composition root, so every entry the writer records (create, patch, write_file, archive, restore, stage) also leaves a row, whichever service wrote it. `problems.record` leaves a `problem` row for a pass that gave up, except at the stages `notify.quiet_stages` lists (a refused proposal is routine).
- **The file.** `logs/notifications.jsonl` in the navyk home, appended through the `LogStore` port, so it rotates at `logs.max_bytes`, is never deleted by the age rule and counts in the folder budget. A row is `{ts, kind, name, source, code}`: milliseconds that grow with every row, one of `created`, `updated`, `archived`, `restored`, `staged`, `problem`, a skill name, the source (`review`, `curator`, `probation`, `eval`) and an error code. A name or source that is not plain `[A-Za-z0-9._-]` of at most `notify.name_max` characters becomes `-`, and a code that is not `E_...` becomes empty. No free text, so no transcript or skill text can reach a toast. Changes that the owner made or approved by hand write no row.
- **Config.** `notify.enabled`, `notify.kinds`, `notify.quiet_stages`, `notify.name_max` and `files.notifications`.
- **The mod.** `plugin/hooks/events.ts` reads the file on `session.start` and on `turn.complete` of the main loop. It skips the read when the file's size and modification time did not change, skips a file over 1 MiB, and checks every field of a row again. It shows one toast and one `$.ui.log` line per kind, and plays the chime once per batch, at most once per `chimeGapMs` (the tool call chime counts too). Archived and problem events use the calm mark `○`, a shorter toast and a softer chime (`quietGain`, 0 for none). Toasts and log lines are plain text and cannot be coloured, so the calm look is the mark and the sound, not a colour, and nothing is red.
- **The marker.** The mod keeps the `ts` of the last row it showed, with the file path, in its own `$.store`. Python never reads or writes it, and the mod never writes the Python file, so the two cannot race. A rotation does not matter because the marker is a time and not an offset. The first session start without a marker takes the history as seen. Rows older than a day are not shown. Two windows can show the same row once each, at worst.
- **Never crash.** Every step of the read is inside one `try`. A missing, unreadable or huge file means no toast.
- **Switches.** The plugin option `events` (default on) stops the mod from reading, `party` stops the whole mod, and `notify.enabled` stops the writing.

## Decision for the owner code

- `navyk code` prints a fresh code, from the same store, lifetime and cap as the session start code, only when standard input and standard output are both a terminal (`Environment.is_terminal`, `isatty` in the adapter). Otherwise it stops with `E_CODE_NO_TERMINAL` and a hint to open a terminal. The session start message stays as it was for terminals.
- ADR 0033 rejected a TTY check as the proof, and that stands: the check is not what makes a code valid. The code is still the proof, and the check only decides where a code may be printed. The shell of the agent's Bash tool has no terminal, so a plain `navyk code` there fails.
- A program that opens a pseudo terminal can pass the check. [What we do not stop](../explanation/what-we-do-not-stop.md) says so. The deny rule on the navyk home, the code lifetime and the cap, the snapshot and the ledger are what limit the damage. Nothing new is stored: only the existing hashes.
- Setup, `doctor`, the approve and rollback how-tos and the agent safety page tell the owner: in VS Code open a terminal and run `navyk code`.

## Consequences

- The owner sees and hears background changes in VS Code, and learns the code there.
- The mod is no longer a pure function of tool calls. It reads one file below the navyk home and writes one value to its own store. The tests of the mod use the plugin test kit, which stands in for the engine, so a real window was not tested.
- The mod depends on the file name and the home folder rules of the Python side. `tests/test_party.py` checks that the names match.
- An agent can still run `navyk code` through a pseudo terminal. This closes a convenience gap for the owner and does not close that hole.
