# Install the party plugin

`navyk-party` is an optional second plugin of the navyk marketplace. It makes a skill event visible and audible: one line in the accent colour, `✨ Skill created: <name>` or `✨ Skill updated: <name>`, and a short chime. navyk works the same without it, see [ADR 0025](../adr/0025-an-optional-party-plugin.md).

## Install it

Add the marketplace as described in [install navyk](install.md), then:

```sh
claude plugin install navyk-party@navyk
```

## What triggers it?

The mod reacts to what Claude Code shows as a tool call. In each case the call must have ended without an error.

| Trigger | Line |
| --- | --- |
| The agent writes a new `.claude/skills/<name>/SKILL.md` with the Write tool | `✨ Skill created: <name>` |
| The agent edits that file with Edit or Write, for example when the agent patches a skill file directly | `✨ Skill updated: <name>` |
| `navyk approve <id>` prints `Applied <id> ...` (the `/navyk:approve` skill runs it) | `✨ Skill change applied: <id>` |
| `navyk apply <session>` prints `applied <name> (ledger ...)`, which is what a hand review with `/navyk:skill-review` runs | `✨ Skill change applied: <name>` |
| `navyk restore <name>` prints `Restored <name> ...` | `✨ Skill restored: <name>` |

The line replaces the tool row. The expanded view (ctrl+o or `--verbose`) keeps the original row. The chime plays once per call.

## What does not trigger it?

- Skills that the background review writes after a session. navyk's deterministic writer runs in its own process, and no tool call shows it. The plain notice `Skills: navyk created <name>` at the next session start is all you get, because the mod API has no way to decorate it.
- `navyk approve <id> --show`, `reject` and `rollback`, because nothing was written or the line would be misleading.
- `approve` shows the proposal id, not the skill name, because the command prints no name. Look the skill up with `navyk skills`, see [see your skills](see-your-skills.md). A proposal that only staged for approval prints no `applied` line and so shows nothing. The `apply` line can also name a memory entry, because the writer reports both the same way.

## Turn it off

Uninstall it. navyk itself is not touched:

```sh
claude plugin uninstall navyk-party@navyk
```

## Change the colour or the sound

Edit the `CONFIG` block at the top of `party/hooks/register.tsx`. To regenerate the chime, run `uv run python -m scripts.make_chime`.

## Run the test

The repository has no Node tooling. The test runs with Claude Code itself:

```sh
claude plugin validate party
claude plugin test party
```
