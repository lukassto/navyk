# See what navyk did

Background passes run without you. `navyk log` answers two questions: what did navyk do today, and why did it do nothing. It merges the records navyk already keeps into one timeline and only reads them.

## How do I see the timeline?

```sh
navyk log
```

One line per event, newest last: the time, the kind, the first eight characters of the session id, a short text and, when there is one, the error code.

```text
2026-12-08 08:00  review    abcdef12  reviewed: 42 tool calls, 1 attempt(s), no_proposals, 1 untrusted source(s), 0 local source(s)
2026-12-08 09:30  change    abcdef12  refused a proposal use-pnpm  [E_SCAN_SECRET]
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

## What do I see and hear when navyk works in the background?

The background review and the probation sweep run in their own process, so no tool call shows them. The writer therefore appends one row per event to `logs/notifications.jsonl` in the navyk home, and the mod reads that file when a session starts and when a turn ends. A mod can read files through `$.fs`, so nothing else is needed.

For every kind of event that is new since the last look, the mod uses the channels the mods documentation promises in the VS Code panel, most reliable first:

1. **A line under the answer.** The `turn.complete` handler of the main conversation returns it as `text`. It says what happened and how to look at it or undo it, for example `navyk updated the skill github-repo-release-ownership. See navyk log, undo with navyk rollback <id>.` The chime plays in the same handler call, so the sound and the text cannot part.
2. **The status line** above the prompt, one line per mod, holding the latest kind.
3. **A toast** above the prompt, as a bonus, because it disappears after a few seconds and is hidden while a permission request or a dialog shows.
4. **A history line** (`$.ui.log`, which Claude does not read), only at session start, where there is no text channel.

The hook message at the start of a session is not shown in VS Code, which is why the mod and `navyk code` exist.

| Kind | What happened | Toast and status line | Line under the answer | Sound |
| --- | --- | --- | --- | --- |
| `created` | The writer created a skill | `✨ Skill created: <names>` | `navyk created the skill <names>. See navyk log, undo with navyk rollback <id>.` | chime |
| `updated` | The writer patched a skill or wrote a file in it | `✨ Skill updated: <names>` | `navyk updated the skill <names>. See navyk log, undo with navyk rollback <id>.` | chime |
| `restored` | A skill came back from the archive | `✨ Skill restored: <names>` | `navyk restored the skill <names>. See navyk log.` | chime |
| `staged` | A change waits for your approval | `✨ Skill change waits for your approval: <names>` | `navyk staged a change to <names>, it waits for your approval: /navyk:approve.` | chime |
| `archived` | The curator or the probation sweep archived a skill | `○ Skill archived: <names>` | `navyk archived the skill <names>. See navyk log, bring it back with navyk restore <name>.` | softer chime |
| `problem` | A background pass gave up | `○ navyk needs a look, run navyk problems: <code>` | `navyk needs a look (<code>). Run navyk problems.` | softer chime |

Each batch of one kind is one line with at most three names and `and N more`. When a row has no safe name, the line gives a count instead.

Several windows: the time of the last row shown lives in `$.store`, which every local session of the plugin shares. The first session that finishes a turn or starts after a row was written shows it, plays the chime and moves the marker in one call, so an event is shown once in total. It appears in the window that took it, which is not always the one you are looking at. If you only hear a chime, run `navyk log --since today`.

The calm mark `○` and the shorter toast mark archived and problem events. Nothing is red, because red reads as an error. Toasts, status lines and the lines under the answer are plain text, so the mod cannot colour them. The coloured lines of the table above stay for what happens in your session.

Rules that keep it quiet:

- At most one chime every 30 seconds, tool call chimes included, and one chime for a whole batch.
- Changes you made or approved by hand (`navyk approve`, `restore`, `rollback`) write no row, because you were there. A proposal the writer refused is routine guard work and writes no row either. Only a problem at a stage such as the queue, the reviewer, the lock or the state files does.
- The first session start after an install takes the history as seen. Rows older than a day are never shown.
- A row holds a time, a kind, a skill name, the source and an error code. A name that is not plain letters, digits, dots, dashes and underscores becomes `-`, and the mod checks every field again. Transcript and skill text never reach a toast.

The mod keeps the time of the last row it showed in its own store (`$.store`), and navyk never writes it. The file is a log like the others: it rotates at `logs.max_bytes` and keeps `logs.keep` files, see [state and disk use](../explanation/state-and-disk-use.md). If the file is missing, unreadable or larger than 1 MiB, the mod shows nothing and the session carries on.

The code and the colour of the lines for your own session are in `plugin/hooks/register.tsx`, and `uv run python -m scripts.make_chime` regenerates the chime.

## How do I switch it off?

- The plugin option `events` off (`/plugin`, then navyk, see [plugin options](plugin-options.md)) keeps the mod from reading the file. The coloured tool lines and the chime for what happens in your session stay.
- The plugin option `party` off switches the whole mod off.
- `[notify] enabled = false` in `config.toml` stops navyk from writing rows. `kinds` limits them, for example `kinds = ["created", "problem"]`, and `quiet_stages` lists the problem stages that stay silent. `name_max` caps a name. The keys are in the [configuration reference](../reference/config.md).
- Setting `gain` and the gap in the `EVENTS` block of `plugin/hooks/events.ts` changes the volume (`quietGain` 0 keeps archived and problem events silent) and the spacing. The mod's tests run with `claude plugin test plugin`, see [why](../explanation/design-choices.md#background-events-reach-the-mod-through-a-file).

What is verified: the tests run on the plugin test kit, which stands in for the engine, and check the text per kind, no text without rows, the marker, the batch and hostile names. What is not verified: a real VS Code window. The documentation says the line under the answer, the status line and the toast render there, but an earlier version that used only the toast and the history line produced a chime and nothing visible in a real panel, so check the line under the answer after an update and report it in an issue if it is missing.

## I only hear a chime and see nothing

Run `navyk log --since today`. The chime and the line come from the same call, but the window that took the event may not be the one you are looking at, and a toast is gone after a few seconds.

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
