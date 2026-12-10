# Skill probation

A new agent-made skill is active at once, so learning stays automatic. For a short time it is on probation: navyk watches it for harm, and a skill that proves harmful is archived without waiting for you. Nothing is deleted, and you can bring the skill back.

## How long is probation?

A skill is on probation until `probation.days` (7) days have passed and it was used `probation.uses` (3) times, whichever comes later. A skill that was written from a session that used outside content (provenance `tainted`) is watched for `probation.tainted_days` (21) days and `probation.tainted_uses` (6) uses. `navyk skills` shows the state: `on probation until 2026-12-12 and 3 more use(s)`, or `proven` ([see your skills](see-your-skills.md)).

After probation without findings the skill is marked `proven` in the ledger. Skills that are hand-written, pinned or locked are never judged or touched.

## What does navyk check?

A sweep runs at each session start (not after a compaction), after each background review and after each curator pass. It uses no model, reads at most `probation.max_transcripts` of the newest transcripts, and stops after `probation.sweep_seconds`. It runs under the pass lock and skips quietly when another pass holds it.

- **Re-scan.** The skill is scanned and linted again with the current rules: hidden characters, injection phrasing, secrets, lint errors, and risky claims in a tainted skill. One error-level finding archives the skill at once.
- **Harmful votes.** Reviewer votes that a rule was harmful, counted over distinct sessions and only with evidence (`probation.votes_sessions`).
- **Eval.** A negative result (`negative`: worse with the skill) of an eval that ran. `no-gain`, an inconclusive result and a missing result never count.
- **Corrections.** Sessions where the owner's next turn after the skill was used starts with a correction phrase from `probation.correction_phrases`. It is a weak signal that counts only over `probation.correction_sessions` distinct sessions.
- **Tool errors.** Sessions where `probation.error_hits` of the next `probation.error_window` tool results after the skill was read failed, over `probation.error_sessions` sessions.

Each signal that reaches its threshold counts once. During probation `probation.harm_points` (2) signals archive the skill, so a weak signal alone never does. A tainted skill needs `probation.tainted_harm_points` (1) and one session fewer per signal. A skill whose probation ended with findings, and so is not proven, uses the stricter `probation.settled_*` numbers. A proven skill is archived only by an error-level re-scan.

## What happens when a skill is archived?

It goes through the normal writer: a snapshot, a move to `.claude/skills-archive/<date>/`, and a ledger entry with source `probation` and the reason codes (`scan-hidden`, `scan-injection`, `scan-secret`, `scan-lint`, `scan-risky`, `votes`, `eval`, `correction`, `errors`). The next session start says which skill and why, and `navyk log` shows the row. To bring it back:

```sh
navyk restore deploy
```

A skill you restored is not checked by probation again. With `probation.auto_archive = false` the sweep only reports, once per finding. With `probation.enabled = false` it does nothing.

## What can go wrong?

The signals are proxies and can be wrong. A correction phrase can be about something else, and tool errors can have other causes. That is why weak signals need several sessions and why the score ([see your skills](see-your-skills.md)) is only an ordering, never a reason to archive a proven skill. See what probation does not catch in [what we do not stop](../explanation/what-we-do-not-stop.md), and the design in [why](../explanation/design-choices.md#skills-are-scored-and-new-ones-are-on-probation).
