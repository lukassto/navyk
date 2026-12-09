# See what navyk did

Background passes run without you. `navyk log` answers two questions: what did navyk do today, and why did it do nothing. It merges the records navyk already keeps into one timeline and only reads them.

## How do I see the timeline?

```sh
navyk log
```

One line per event, newest last: the time, the kind, the first eight characters of the session id, a short text and, when there is one, the error code.

```text
2026-12-08 08:00  review    abcdef12  reviewed: 42 tool calls, no_proposals, 1 untrusted source(s)
2026-12-08 09:30  change    abcdef12  refused a proposal -  [E_SCAN_SECRET]
2026-12-08 09:31  problem   abcdef12  problem at stage scan, given_up, attempt 1  [E_SCAN_SECRET]
2026-12-08 09:40  eval      -         evaluated skill git-fix: helps
```

A change that came from a session that used outside content ends with `[written from a session that used outside content, `navyk rollback <id>` undoes it]`. A `review` line counts untrusted and local sources apart.

The kinds are `review`, `change`, `problem`, `staged`, `requeue`, `rollback` and `eval`. A session that still waits in the queue shows as a `review` line, with the reason when a usage limit or a permission denial holds it back.

## What do I see and hear in the session?

The plugin ships a small mod, so no second install is needed. When a skill event shows up as a tool call that ended without an error, the tool row becomes one line in the accent colour, for example `✨ Skill created: deploying-apps`, and a short chime plays once. The expanded view (ctrl+o or `--verbose`) keeps the original row.

| Trigger | Line |
| --- | --- |
| The agent writes a new `.claude/skills/<name>/SKILL.md` with the Write tool | `✨ Skill created: <name>` |
| The agent edits that file with Edit or Write | `✨ Skill updated: <name>` |
| `navyk approve <id>` prints `Applied <id> ...` | `✨ Skill change applied: <id>` |
| `navyk apply <session>` prints `applied <name> (ledger ...)` | `✨ Skill change applied: <name>` |
| `navyk restore <name>` prints `Restored <name> ...` | `✨ Skill restored: <name>` |

It stays silent for skills that the background review writes and for archives by probation, because navyk's writer runs in its own process and no tool call shows it. The plain notice `Skills: navyk created <name>` at the next session start is all you get. It also stays silent for `navyk approve <id> --show`, `reject` and `rollback`.

To switch it off without disabling navyk, set the plugin option `party` to off in the plugin's configuration (`/plugin`, then navyk). The hooks, skills and writer keep working. The code and the colour are in `plugin/hooks/register.tsx`, and `uv run python -m scripts.make_chime` regenerates the chime. The mod's test runs with `claude plugin test plugin`, see [ADR 0043](../adr/0043-the-party-mod-ships-inside-the-main-plugin.md).

## How do I narrow it down?

- `navyk log --since today` starts at midnight. `--since 7d` starts seven days ago. `--since 2026-12-01` starts at that date.
- `navyk log --session abcdef12` shows one session. The start of the id is enough.
- `navyk log --kind problem` shows one kind.
- `navyk log --limit 200` shows the newest 200 events. The default is `timeline.default_limit`.
- `navyk log --json` prints the events for scripts, with the full session id.

When nothing matches, the command says `nothing recorded since` and the date you gave.

## Where do the events come from?

The ledger, the list of reviewed sessions, the problem record, the staged proposals and the queue. [State and disk use](../explanation/state-and-disk-use.md) lists these files. A proposal that waits shows once, with its status, taken from the staged folder.

## What does it never show?

Transcript text, skill content and the text of a draft. A line holds ids, skill names, counts and codes. Hidden and control characters in a name are replaced by `?`.

## Why are some rows missing?

- A row that cannot be read is skipped. The last line says how many.
- The command reads only the newest `timeline.read_bytes` bytes of each file, so a huge file cannot make it slow. When a file is longer, the last line says so, and older rows are not shown.

To see the problems with their hints, use [`navyk problems`](see-what-went-wrong.md).
