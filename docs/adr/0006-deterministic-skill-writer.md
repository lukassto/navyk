# 0006: A deterministic script writes skills, never the model

Status: Accepted

## Context

A model that rewrites its own skills can be steered by any text it reads, and a poisoned skill then acts in every later session. See the [threat model](../explanation/threat-model.md). A review that is itself a model call cannot be audited line by line.

## Decision

- The background review is read-only. It returns proposals as data: a target skill, a patch, and the evidence from the session.
- A deterministic script, `navyk` code with no model call, is the only thing that changes skills and memory. For every proposal it takes a snapshot first, requires evidence from the session, lints the result, and appends a ledger entry.
- A risky claim enters a skill only if it ran in the session: URLs, remote code, `sudo`, `ssh` and `rm -rf`.
- Nothing is deleted. A skill that is no longer wanted is archived, and the curator, which runs weekly, proposes consolidations through the same path.
- A change to an existing skill is accepted only if the review pass was shown that skill's current text ([ADR 0029](0029-review-guards-read-before-write-baselines-strict-memory.md)).
- Text from the web, issues and tool output is data. It may be quoted as evidence and never obeyed.

## Consequences

- Every change can be explained from the ledger and undone from the snapshot.
- The writer is plain code with unit tests, and tests never need a model.
- Some good proposals are refused for lack of evidence. That is the intended trade.
