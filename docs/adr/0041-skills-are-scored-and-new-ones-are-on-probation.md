# 0041: Skills are scored and new ones are on probation

Status: Accepted

## Context

Learning is automatic, so a skill can reach a project without a person reading it. The writer checks a skill when it is written. Nothing looked at it again, and the curator judged skills by idleness alone: a harmful skill that sessions kept loading looked healthy.

## Decision

- A pure function in `core/skill_score.py` rates an agent-made skill in eight parts from 0 to 100 (form, generality, concreteness, findability, usage, stability, redundancy, effect), each with a reason from the message catalog, and one ordering number: the weighted mean of the known parts. The effect part is unknown without an eval result or votes, left out of the mean and never counted as good. Weights and thresholds are in `[score]`. `navyk skills --score [--json]` shows it and the curator inventory carries it, weakest first. The score is a proxy and orders skills for a look. It is one input to probation and never a sole reason to archive an old proven skill.
- A new agent-made skill is on probation for `probation.days` or `probation.uses`, whichever comes later, longer for a tainted one. A sweep at each session start and after each background pass re-scans the skill with the current scanner and lint (an error-level finding archives it at once) and counts deterministic, model-free signals: harmful votes over distinct sessions with evidence, a negative eval verdict, corrections after a use and tool errors after a read (weak signals that need several sessions). Enough signals archive the skill through the normal writer, with source `probation` and reason codes in the ledger. After probation without findings it is marked `proven`, and then only an error-level re-scan can archive it.
- Hand-written, pinned and locked skills are never touched. A skill the owner restored is not checked again. `probation.enabled` and `probation.auto_archive` switch the sweep and the archiving off. The sweep runs under the pass lock, reads a bounded number of transcripts and stops at a time budget.
- Rule votes now note the session of a harmful vote with evidence, so distinct sessions can be counted.

## Consequences

- A good skill can be archived by a signal that was wrong, and a bad one can pass. The skill is recoverable with `navyk restore`, and the thresholds are in the config.
- An old agent-made skill with few counted uses shows as on probation after the upgrade, and is judged by the probation thresholds until it is used enough.
- The ledger gains the rows `proven` and `probation_flag`, and an archive row can carry `reasons`. Older versions show them as plain action lines.
