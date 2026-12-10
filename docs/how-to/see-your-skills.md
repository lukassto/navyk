# See your skills

`navyk skills` lists the skills of the current project with their origin, their use and what the next archive pass would do with them. It only reads. It writes no file and no ledger entry.

## How do I list them?

```sh
navyk skills
```

```text
deploy  agent-made  active  used 4x  idle 3 days, 2 sessions  last used 2026-12-05, 3x in 30 days, patched 1x, used again after the last patch: yes
notes  hand-written  stale  used 0x  idle 40 days, 12 sessions, kept because it is hand-written
use-pnpm  agent-made (pinned)  stale  used 1x  idle 22 days, 5 sessions, kept because it is pinned
old-helper  agent-made  will be archived next pass  used 0x  idle 61 days, 35 sessions
new-skill  agent-made  active  used 0x  idle 2 days, 1 sessions  on probation until 2026-12-12 and 3 more use(s)
An archive pass now would archive 1 and report 2 as stale.
```

Each line has:

- **Origin.** `agent-made` for skills with `origin: navyk`, otherwise `hand-written`. A skill can also be `pinned` or `locked`, which keeps navyk from changing it, see [pin or lock a skill](pin-and-lock-a-skill.md).
- **Use.** How often sessions loaded or read the skill, counted from the session transcripts.
- **Last use and recent use.** The date of the last use and the uses in the last `curator.usage_window_days` days (30 by default).
- **Patches.** For a skill the writer patched, how often, and whether a session used it again after the last patch. A skill with `curator.review_patches` patches and no use since shows `needs a review`. It is only a flag: nothing is archived because of it.
- **Idle.** Days since the last use or the creation, and the number of sessions started since. Without either date it says `unknown`.
- **Status.** `active`, `stale` once it is idle for `curator.stale_after_days`, or `will be archived next pass`.
- **Why it is kept.** For a stale skill the archive pass leaves alone, the reason: hand-written, pinned, locked, automatic archiving off, newer than the stale limit, or not idle long enough for the archive limits.

Below the list, `navyk skills` also flags `damaged:` skills (the `SKILL.md` cannot be read, has no frontmatter or fails the lint rules) and `stuck:` skills (a proposal waits for approval for longer than `problems.stuck_staged_days`).

## How good is a skill?

```sh
navyk skills --score
```

```text
The score is a heuristic proxy and can be wrong. It orders skills for a look and is one input to probation, never a sole reason to archive an old proven skill.
deploy  score 72
  form              100  no lint findings
  generality         65  reads like the log of one session: session-reference
  concreteness      100  has commands, paths and ordered steps
  findability       100  the description says when to use it
  usage              67  2 use(s) in the usage window
  stability         100  never patched
  redundancy         90  no skill with similar text
  effect        unknown  no eval result and no votes yet, not counted
```

Each agent-made skill gets eight parts from 0 to 100, each with a short reason, and one ordering number, the weighted mean of the parts that are known. Skills are listed weakest first. The curator inventory (`navyk inventory`) shows the same number as `score=` and lists weak skills first, so the curator looks at them before the good ones. `--json` gives the same data for scripts: per skill the `score` and a `parts` list with `part`, `value` (`null` when unknown), `reason`, `detail` and `text`.

- **form.** The lint result of the skill: errors give 0, warnings lower it.
- **generality.** Whether the text reads like one session's log: dates, session ids, "today", negative claims. It uses the patterns of `lint.*_patterns`.
- **concreteness.** Commands, paths and ordered steps.
- **findability.** Whether the description says when to use the skill, and whether its length is sensible.
- **usage.** Uses in `curator.usage_window_days`, and whether a patched skill was used again.
- **stability.** Patches against uses.
- **redundancy.** Token overlap with the other skills of the library, against `score.redundancy_threshold`.
- **effect.** The eval result and the rule votes. Without either, the part is `unknown`: it is left out of the mean and never counts as good.

The score is a heuristic proxy and it can be wrong. It orders skills for a look and is one input to [probation](skill-probation.md). It is never the sole reason to archive an old proven skill, and nothing is archived because of it alone. The weights and thresholds are in `[score]` of the config ([configure navyk](configure.md)).

`navyk skills` also shows the result of the eval of a skill, for example `eval: no gain, kept`, see [evals of new skills](evals.md). It also shows where a skill stands in probation: `on probation until 2026-12-12 and 3 more use(s)` or `proven`. The JSON listing has `probation`, `probation_until` and `probation_uses_left` per skill.

## What if a new skill does not show up in a session?

`navyk setup` and `navyk doctor` create `.claude/skills` in the project when it is missing, and say so once. The Claude Code [skills documentation](https://code.claude.com/docs/en/skills) states that Claude Code watches the skill folders and picks up an added, edited or removed skill within the current session, and that `/reload-skills` helps when a new skill does not appear. It does not say what happens when the skills folder itself did not exist when the session started, so after a first run, restart the session or run `/reload-skills` to be sure. That case is not verified here.

navyk does not depend on the pickup. When the review writes a skill in the middle of a session, the next prompt of that session gets one line that names the skill, through the `UserPromptSubmit` hook, once.

## How is the status decided?

The listing calls the same function as the archive pass, with the same settings, so it cannot disagree with it. A skill is archived only when it is agent-made, not pinned or locked, idle for `curator.archive_after_days` and for `curator.archive_after_sessions` sessions, older than `curator.stale_after_days`, and `curator.auto_archive` is on. See [configure navyk](configure.md) and [why](../explanation/design-choices.md#the-skills-listing-shares-the-archive-rules).

## How do I read it in a script?

```sh
navyk skills --json
```

The output has the `project`, a `skills` list with one object per skill (`name`, `origin`, `provenance`, `pinned`, `locked`, `uses`, `last_used`, `recent_uses`, `patches`, `last_patched`, `reused_after_patch` (`null` when never patched), `days_idle`, `sessions_idle`, `status`, `held_by`) and a `pass` object with `auto_archive`, the names the pass would `archive` and the names it would report as stale (`report_stale`). `status` is `active`, `stale`, `review` or `archive-next`. `pass.review` lists the skills flagged for review. `days_idle` and `sessions_idle` are `null` when unknown.

## How do I see what the curator would do?

```sh
navyk apply-curator --dry-run
```

It lists the skills the archive pass would archive, report as stale or flag for review, each with a reason, and the curator drafts that wait with whether the writer can plan them. It writes no file, no ledger entry and no snapshot, and needs no owner code. The writer can still hold or refuse a draft when it really judges it. After a real pass, `navyk log` shows one `curator pass` line with the counts and names.

To bring back a skill that was archived, see [restore an archived skill](restore-a-skill.md).
