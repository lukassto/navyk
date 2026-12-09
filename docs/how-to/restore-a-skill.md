# Restore an archived skill

The curator archives agent-made skills that nobody used for a long time, and a rollback of a created skill shelves it in the archive too. `navyk restore` brings such a skill back. Nothing is deleted when a skill is archived, so the copy is always there.

## How do I restore one?

Run it in the project that held the skill:

```sh
navyk restore use-pnpm --code <code>
```

The code comes from `navyk code` in your own terminal, see [approve a proposal](approve.md#how-do-i-apply-or-drop-one).

```text
Restored use-pnpm from the archive of 2026-11-20 (ledger 7)
```

The skill folder is copied from `.claude/skills-archive/<date>/use-pnpm` to `.claude/skills/use-pnpm`, with every file in it. The archive copy stays. Use `navyk skills` first to see which skills exist, see [see your skills](see-your-skills.md).

## What does restore check?

It goes through the same writer path as every other change, see [why](../explanation/design-choices.md#restore-goes-through-the-writer):

- The name must be a valid skill name.
- No skill of that name may exist. Restore never overwrites, so it fails with `E_RESTORE_EXISTS` and leaves your skill alone.
- The archive must hold the skill (`E_RESTORE_MISSING`). A folder without a `SKILL.md` does not count.
- Every file of the archived skill is scanned for hidden characters and injection phrasing. One hit refuses the whole restore with `E_RESTORE_UNSAFE`, and nothing is written. Unlike a proposal, restored text is never staged for approval, because the owner asked for it and can read the archive first.
- A ledger entry with the action `restore` and the source `owner` is written. The skill keeps the provenance it had, so a tainted skill stays marked.

## What if the skill was archived more than once?

The archive keeps one folder per date. When several dates hold the name, restore takes the newest and says which dates exist:

```text
Restored use-pnpm from the archive of 2026-11-20 (ledger 7)
2 archived copies of use-pnpm exist (2026-11-20, 2026-11-01), the newest was restored
```

To get an older copy, move the folder you want to `.claude/skills/` by hand.

## Can I undo a restore?

Yes. The ledger entry is rolled back like any other with `navyk rollback <ledger id>`: the restored folder is moved into the archive again, see [roll back a change](rollback.md).
