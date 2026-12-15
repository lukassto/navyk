# Uninstall navyk

Removing the plugin stops the hooks and the background review. What navyk wrote stays until you remove it yourself, so you decide what to keep.

## Remove the plugin

```sh
claude plugin uninstall navyk@navyk
claude plugin marketplace remove navyk
```

The first command removes the plugin and its hooks, and the second removes the marketplace entry. If you still have the retired `navyk-party` plugin from an older version, remove it the same way with `claude plugin uninstall navyk-party@navyk`.

## Delete navyk's own state (optional)

navyk keeps its state in `~/.claude/navyk/`, or in `$NAVYK_HOME`. That folder holds the config, the ledger, the snapshots, the review queue and, if you turned recall on, `recall.db`, see [plugin layout](../reference/plugin-layout.md). The drafts of the reviewer are outside it, in `~/.local/state/navyk` (below `XDG_STATE_HOME` when that is set).

```sh
rm -rf ~/.claude/navyk
```

Deleting it removes the ledger and the snapshots, so you can no longer [roll back a change](rollback.md). Keep the folder if you might come back. Remove the drafts folder too, and the deny rule for `~/.claude/navyk/owner-codes.json` from your Claude Code settings when you added it, see [install navyk](install.md#how-do-i-protect-the-owner-code).

## What stays in your projects

Skills that navyk created or patched are ordinary files in `.claude/skills/` of each project, and archived ones are in `.claude/skills-archive/`. Claude Code keeps loading them without the plugin. Memory facts that the review wrote are in the project's auto memory folder.

To find the agent-made skills in a project, run this before you uninstall (`navyk` is shorthand, see the [command line reference](cli-reference.md#what-does-navyk-command-mean)):

```sh
navyk skills
```

The listing marks them `agent-made`. Without the plugin, search the front matter instead:

```sh
grep -l "origin: navyk" .claude/skills/*/SKILL.md
```

The ledger, `~/.claude/navyk/ledger.jsonl`, lists every change with its target and session, one JSON object per line. Read it before you delete the folder if you want to know what navyk touched. Delete a skill by removing its folder, or keep it: it is plain text that you can edit.
