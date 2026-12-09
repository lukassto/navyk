# Architecture

This page explains how navyk is built: the layers and which may import which, how a session becomes a change to a skill, and where state lives. The reasons for single choices are in the [decision records](../README.md#decisions).

## What are the layers?

The plugin is a Python package in `plugin/navyk/`, standard library only. Layers depend downward only, and `uv run poe layers` enforces it with import-linter ([ADR 0015](../adr/0015-layers-are-enforced.md)).

```text
entry      hooks, command line, background pass, composition root
adapters   the real ports: file system, process, ledger, queue, snapshots, clock
app        services over ports: pipeline, writer, staging, rollback, review, curator, notice
ports      one narrow Protocol per module
core       pure rules and models: scan, judge, risk, lint, digest, taint, plans
```

`adapters` and `app` sit side by side and do not import each other. `entry` imports everything and is the only place that wires real adapters into a `Deps` object.

| Layer | Holds | May import |
| --- | --- | --- |
| `navyk.core` | Models, the judge, the scan, the risk and lint rules, the digest, taint detection, plans. Pure functions, no I/O. | core |
| `navyk.ports` | One `Protocol` per module: file system, clock, process runner, environment, snapshot store, ledger, queue, reviewer runner, skill evaluator, recall index. | core, ports |
| `navyk.app` | Services that take a `Deps` object of ports. | core, ports, app |
| `navyk.adapters` | The real ports. The only code that imports `os`, `pathlib`, `subprocess`, `shutil`, `tarfile`, `tempfile` and `time`. | core, ports, adapters |
| `navyk.entry` | Hook handlers, the background pass, the command line and `compose`, the composition root. | everything |

The scripts in `plugin/bin/` hold no logic. They put `plugin/` on the import path and call `navyk.entry`. Expected failures are returned as a result with a stable [error code](../reference/error-codes.md), and exceptions are for bugs ([ADR 0008](../adr/0008-dependency-injection-and-results.md)). Configuration and every user-visible text live in `defaults.toml` and `en.toml`, see the [plugin layout](../reference/plugin-layout.md).

## How does a session become a change?

1. **Queue.** The `SessionEnd` hook queues the session when it had at least `review.min_tool_calls` tool calls and is not a review run itself. It then starts the background pass, unless the review is off, a pass is running or a limit is reached. Every `SessionStart` drains the queue too and queues earlier sessions of the project that ended without a `SessionEnd`. With `review.mid_session` on, a `Stop` checkpoint queues the running session too, and a pass reads at most `review.pass_tool_calls` new tool calls, the rest follows in the next pass. See the [hooks reference](../reference/hooks.md).
2. **Digest.** The transcript becomes a digest: the task, the commands and their outcome, the errors and the corrections. Hidden characters are made visible. The digest also records whether the session read outside content, which taints it ([ADR 0010](../adr/0010-taint-tracking.md)). The writer also keeps the plain facts of the session, who said what and which commands ran, to check quotes in step 5.
3. **Review.** A `claude -p` run with `Read`, `Grep`, `Glob` and a write limited to the drafts folder reads the digest and writes one JSON draft per proposal ([ADR 0014](../adr/0014-drafts-and-the-writer.md)).
4. **Parse.** The writer reads each draft as untrusted input. A draft that is not valid is refused with `E_PROPOSAL_INVALID`.
5. **Judge.** In a fixed order: the kind and taint policy, evidence against the session facts, memory rules, the scan, the risky-claim check and the eval cases of a new skill. A failure is an error code and the proposal is refused. The pure rules are in `navyk.core.judge`.
6. **Plan.** The change is prepared as a plan: which files are written or moved, inside the project's `.claude/skills/` or memory folder. Hand-written, pinned and locked skills are refused, a patch must match exactly one span, and the result must pass the lint rules.
7. **Route.** The plan is applied, or staged with its diff when `policy.approval` is `on`, when it is `tainted` and the session was tainted, or when the scan flagged the text ([ADR 0011](../adr/0011-staged-approval.md), [ADR 0037](../adr/0037-learning-is-automatic-by-default-and-taint-has-two-tiers.md)).
8. **Commit.** A snapshot is taken, the files are written and the change lands in the ledger with its evidence, provenance and snapshot. A failed write restores the snapshot. This is the only code path that changes skills and memory.
9. **Notice.** The next session start shows what the background passes did, in a short line.

Every proposal ends in exactly one ledger entry: applied, staged or refused. The details of each check are in [how learning works](how-learning-works.md).

## Where does the curator fit?

Once a week, `SessionStart` starts the curator for a project. A deterministic step archives agent-made skills that went unused, and a model pass writes drafts that merge overlapping ones. The drafts go through the same judge and plan steps as any other, but with no session evidence: see [what does the writer check](how-learning-works.md#what-does-the-writer-check).

## Where does state live?

Under `~/.claude/navyk/`, or `$NAVYK_HOME`: the config, the queue, the ledger, snapshots, drafts, digests, staged proposals, rule votes and logs. The skills and the archive stay in the project in `.claude/skills/` and `.claude/skills-archive/`, and memory facts in the project's Claude Code memory folder. The full list is in the [plugin layout](../reference/plugin-layout.md#where-does-state-live).
