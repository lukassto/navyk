# Pin or lock a skill

A skill with `pinned: true` or `locked: true` in its front matter is left alone by every automatic step of navyk. Use it for a skill that works and must stay as it is.

## How do I do it?

Add one line to the front matter of `SKILL.md`, at the top level, with the value `true` exactly:

```yaml
---
name: deploy
description: Deploys the app. Use when releasing.
origin: navyk
pinned: true
---
```

Use `locked: true` the same way. Remove the line to undo it. Any other value, such as `yes`, does nothing.

## What does it stop?

For a skill that has either key:

- the writer refuses a patch or a file write with `E_SKILL_PROTECTED`,
- the writer refuses to archive it (`E_ARCHIVE_FORBIDDEN`), so the curator never archives it,
- the [probation](skill-probation.md) sweep never judges or archives it,
- `navyk skills` shows it as `pinned` or `locked`, with the reason it is kept.

The code treats the two keys alike today. Use `pinned` for a skill you want to keep, and `locked` for one you want frozen, so the intent is readable. Neither stops you from editing the file yourself.

Both keys are reserved front matter keys. A proposal that touches them is refused with `E_SKILL_PROTECTED_KEY`, so only you can set or remove them.

## Do I need it for hand-written skills?

No. Hand-written skills have no `origin: navyk` and navyk never changes them. The keys matter for agent-made skills and for skills you [adopted](adopt-a-skill.md), where they are the way to stop all further changes. [`navyk adopt`](adopt-a-skill.md) refuses a skill that already carries one of them.
