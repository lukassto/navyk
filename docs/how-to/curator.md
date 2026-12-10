# The curator

The curator looks after the whole skill library of a project: it archives agent-made skills that nobody uses, reports stale and overlapping ones, and proposes merges. It runs once a week by itself, and you can run it by hand.

## When does it run by itself?

At a session start (a fresh start, not a resume or a compaction), when `curator.interval_days` (7) have passed since the last run of that project and the project has a skills folder. The first session only starts the clock. The pass runs in the background and logs to `navyk log`. `curator.auto_archive` switches the archive step off, `curator.auto_consolidate` the merge step.

## What does it archive?

Only skills with `origin: navyk` that are not [pinned or locked](pin-and-lock-a-skill.md). A skill is archived when all of this holds:

- it is older than `curator.stale_after_days` (14),
- it went unused for `curator.archive_after_days` (30) days, and
- at least `curator.archive_after_sessions` (30) sessions started since its last use or creation.

Hand-written skills are never archived. They are only reported, unless you [adopt](adopt-a-skill.md) one. Archived means moved to `.claude/skills-archive/`, and `navyk restore <name> --code <code>` brings it back.

## What does it only report?

A skill unused for `curator.stale_after_days` is reported as stale. A skill that was patched `curator.review_patches` (3) times and not used again after its last patch is flagged for review. `navyk skills` shows why each stale skill is kept, see [see your skills](see-your-skills.md).

## What does the model pass do?

It reads the inventory (`navyk inventory`) and writes draft proposals that merge overlapping agent-made skills and fix rules that misled sessions. It never changes a skill itself. The writer decides on each draft, and a curator `create` or memory proposal always waits for [approval](approve.md). Merged skills are archived, not deleted.

## How do I run it by hand?

In Claude Code run `/navyk:skill-curate`. It prints the inventory, writes drafts and reports. From a shell:

```sh
navyk apply-curator --dry-run
navyk apply-curator --code <code>
navyk curated
```

The dry run takes the same decisions as the real pass and writes nothing. `apply-curator` needs the [owner code](owner-code.md). `curated` restarts the weekly reminder. When the manual check is due, the notice at the start of a session says `weekly check is due: /navyk:skill-curate`. `curator.prompt_audit = "remind"` adds a reminder for the prompt audit of Claude Code.

## How do I turn it off?

Set `curator.auto_archive = false` and `curator.auto_consolidate = false`. The manual command still works. The keys are in the [configuration reference](../reference/config.md).
