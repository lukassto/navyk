# 0014: The reviewer writes drafts, the writer reads them

Status: Accepted

## Context

[ADR 0006](0006-deterministic-skill-writer.md) says the model proposes and a script writes. The review must have a way to hand proposals over that gives the model no tool that can change a skill.

## Decision

- The reviewer runs as a headless `claude -p` call through the `ReviewerRunner` port. Its tools are `Read`, `Grep`, `Glob` and a file write limited to its own drafts folder (`review.allowed_tools`).
- It writes one JSON file per proposal into `<navyk home>/drafts/<session>/`, and optionally `votes.json`. It never runs a script and never touches `.claude/`.
- After the run, `navyk` reads the drafts, validates each field, and sends every proposal through one pipeline: judge (policy, evidence, scan, risk), plan (confinement, ownership, patch, lint), then apply or stage, then ledger. A draft that is not valid JSON is a refusal in the ledger like any other.
- The proposal fields, the evidence format and the rules the writer applies are described to the reviewer in `plugin/agents/skill-reviewer.md`, and to the owner in [how learning works](../explanation/how-learning-works.md).

## Consequences

- A prompt-injected reviewer can write only drafts, and every draft meets the same deterministic checks.
- The model call is behind one port, so no test calls a model.
