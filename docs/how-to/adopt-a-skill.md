# Adopt a hand-written skill

navyk never touches a skill without `origin: navyk` in its frontmatter. That protects what you wrote. When you want navyk to be able to patch one of your skills, you adopt it.

## How do I adopt a skill?

```sh
navyk adopt deploy --code <code>
```

The owner code comes from `navyk code` in your own terminal, see [approve a proposal](approve.md). The command works on `.claude/skills/deploy` of the project and does this, in order:

1. refuses a skill that is pinned, locked, already managed or has an `origin` key of any value,
2. refuses a folder or a `SKILL.md` that is a symbolic link,
3. refuses a skill with hidden characters, a secret-like string or a lint error, because every later patch is linted whole,
4. takes a snapshot of the skill folder,
5. adds `origin: navyk`, `provenance: clean`, `adopted: <date>` and, if missing, `created: <date>`,
6. writes a ledger entry with the action `adopt`.

The body is not changed. `navyk rollback <ledger id> --code <code>` restores the exact earlier text.

## What can navyk do afterwards?

Everything it does to its own skills: the background review may patch the skill with evidence from a session, the curator may report it as stale and, when `curator.auto_archive` is on, archive it after it was idle long enough. Every change goes through the writer as before. Adoption sets `created` only when it was missing, so an old skill keeps its date.

## How do I stop it?

```sh
navyk unadopt deploy --code <code>
```

It removes `origin`, `provenance` and `adopted` and leaves the text as it is now, patches included. It works only on skills that `navyk adopt` took over. To keep a skill but stop all changes, set `pinned: true` or `locked: true` in its frontmatter by hand.

## What are the risks?

- Adopted text becomes input of the review: the reviewer reads it and may patch it. Patches are scanned and evidence-checked, but a patch is still a change to your skill.
- An adopted skill can be archived by the curator once it is idle. Pin it if you want it to stay.
- Text that your skill already holds, such as injection-like phrasing, is not a reason to refuse the adoption, because you wrote it. Later patches are scanned for what they add. Run [`navyk audit`](audit-skills.md) first to see what a skill holds.
- A skill folder that is a link is refused, and a skill in a folder that you do not own should not be adopted.

See [why](../explanation/design-choices.md#adopting-hand-written-skills-is-an-owner-decision).
