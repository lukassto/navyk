# Roll back a change

Every change is in the ledger, `ledger.jsonl` in the navyk home, one JSON object per line. Each applied change has an `id`, the target, the snapshot and the session it came from.

## How do I undo one?

```sh
python3 -I <plugin>/bin/navyk_cli.py rollback <ledger id> --code <code>
```

`--code` is an owner code from `navyk code`, run in your own terminal (in VS Code: Terminal, New Terminal), see [approve a proposal](approve.md). Every deciding command needs it, see [approve a proposal](approve.md#how-do-i-apply-or-drop-one).

- A patch or an archived skill is restored from its snapshot.
- A skill or memory fact that the change created is moved into the archive (`.claude/skills-archive/<date>/`, or `memory-archive/<date>/` next to the memory folder). Nothing is deleted.
- The rollback is a new ledger entry. The ledger and the archive are never rolled back, rewritten or deleted.

A change can be rolled back once, and a second try gives `E_ROLLBACK_DONE`. If the snapshot was pruned (`snapshots.keep`), you get `E_ROLLBACK_NO_SNAPSHOT`. If a file was edited after the change, or a later change touched it, you get `E_ROLLBACK_CHANGED` and nothing is written, see below.

## What does a rollback overwrite?

The files in the snapshot, with their content from before the change. The ledger entry of each change records a hash of the files it wrote. If a file no longer matches, for example because you edited it by hand or a later change patched the same skill, the rollback stops with `E_ROLLBACK_CHANGED` and lists the files. Look at them first. To restore the snapshot anyway and lose those edits, add `--force`:

```sh
python3 -I <plugin>/bin/navyk_cli.py rollback <ledger id> --code <code> --force
```

Snapshots are `tar.gz` files in the navyk home. A rollback of an archive action puts the skill back and leaves the archived copy, so the skill then exists in both places.

To bring back a skill from the archive without a snapshot, see [restore an archived skill](restore-a-skill.md).

See [design choices](../explanation/design-choices.md#rollback) for the reasoning.
