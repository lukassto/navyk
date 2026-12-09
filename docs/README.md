# Documentation

navyk lets Claude Code learn skills safely: a background review proposes changes, and a deterministic writer is the only thing that applies them. These pages are grouped by what you want to do. The [glossary](glossary.md) defines the terms.

## Where do I start?

- **You want to know why navyk exists.** Read [why navyk](explanation/why-navyk.md), then [how learning works](explanation/how-learning-works.md) and the [threat model](explanation/threat-model.md).
- **You want to try it.** Follow [install navyk](how-to/install.md), then [your first learned skill](tutorials/first-learned-skill.md).
- **You are an AI coding agent.** Read [llms-agents.txt](../llms-agents.txt) first, then [the agent pages](agents/README.md). [llms.txt](../llms.txt) lists every page for an agent.
- **You maintain the repository.** Read [how releases work](how-to/release.md) and the [maintainer checklist for repository settings](how-to/repository-settings.md).

## Tutorials

- [Your first learned skill](tutorials/first-learned-skill.md)

## For agents

- [Using navyk as an AI coding agent](agents/README.md)
- [Safety](agents/safety.md): what an agent may run and what never goes into a skill
- [Denials](agents/denials.md): how to read a refusal from the writer
- [The navyk skills](agents/skill.md)

## How-to guides

- [Install navyk](how-to/install.md)
- [Try the next version before it is released](how-to/try-next.md)
- [Configure navyk](how-to/configure.md)
- [Approve a proposal](how-to/approve.md)
- [Roll back a change](how-to/rollback.md)
- [Search past sessions](how-to/search-past-sessions.md): the opt-in local recall index
- [Learn a skill from a source](how-to/learn-a-skill.md): `/navyk:learn` and `navyk learn-apply`
- [Adopt a hand-written skill](how-to/adopt-a-skill.md): `navyk adopt` and `navyk unadopt`
- [Audit skills](how-to/audit-skills.md): `navyk audit`, an advisory scan of any skills folder
- [Restore an archived skill](how-to/restore-a-skill.md)
- [See your skills](how-to/see-your-skills.md)
- [Skill probation](how-to/skill-probation.md)
- [See what navyk did](how-to/see-what-navyk-did.md): `navyk log`, one timeline of every record, and what the mod shows and plays for background events
- [Explain a session](how-to/explain-a-session.md): `navyk explain`, why a session taught nothing
- [See what went wrong](how-to/see-what-went-wrong.md): the problem record, `navyk problems` and `navyk retry`
- [Update navyk](how-to/update.md)
- [Uninstall navyk](how-to/uninstall.md)
- [Support navyk](how-to/support-navyk.md)
- [How releases work and how to set them up](how-to/release.md)
- [Maintainer checklist for repository settings](how-to/repository-settings.md)

## Reference

- [Plugin layout](reference/plugin-layout.md)
- [Configuration](reference/config.md), generated
- [Error codes](reference/error-codes.md), generated
- [Hooks](reference/hooks.md), generated
- [Glossary](glossary.md)
- [llms-agents.txt](../llms-agents.txt), generated from the skills, the agent safety page and the references above

## Explanation

- [Why navyk](explanation/why-navyk.md): the problem, the design and its limits
- [How learning works](explanation/how-learning-works.md)
- [Architecture](explanation/architecture.md): layers and the writer pipeline
- [State and disk use](explanation/state-and-disk-use.md): every file navyk keeps and its bound
- [Threat model](explanation/threat-model.md)
- [What we do not stop](explanation/what-we-do-not-stop.md): the honest gaps
- [Why a deterministic writer](explanation/why-a-deterministic-writer.md)
- [How navyk compares](explanation/comparison.md)
- [Prior art](explanation/prior-art.md)
- [Supply chain](explanation/supply-chain.md) and [upgrading](explanation/upgrading.md)
- [Licensing](explanation/licensing.md)
- [About the name](explanation/about-the-name.md)

## Decisions

Each major choice has one record.

- [0001: Python with the standard library only at runtime](adr/0001-python-standard-library-runtime.md)
- [0002: TOML for configuration and messages](adr/0002-toml-instead-of-yaml.md)
- [0003: uv for the toolchain](adr/0003-uv-for-the-toolchain.md)
- [0004: ruff with all rules, and mypy in strict mode](adr/0004-ruff-and-mypy.md)
- [0005: Two long-lived branches and releases by hand](adr/0005-next-and-main-branches-and-hand-releases.md)
- [0006: A deterministic script writes skills, never the model](adr/0006-deterministic-skill-writer.md)
- [0007: MIT licence](adr/0007-mit-licence.md)
- [0008: Narrow ports for dependencies, and results for expected failures](adr/0008-dependency-injection-and-results.md)
- [0009: Scan every write for hidden characters and injection phrasing](adr/0009-scan-every-write.md)
- [0010: Track whether a session read outside content](adr/0010-taint-tracking.md)
- [0011: Staged approval](adr/0011-staged-approval.md)
- [0012: Rollback from snapshots](adr/0012-rollback.md)
- [0013: A setup command and a doctor command](adr/0013-setup-and-doctor.md)
- [0014: The reviewer writes drafts, the writer reads them](adr/0014-drafts-and-the-writer.md)
- [0015: Layers and dead code are enforced by tools](adr/0015-layers-are-enforced.md)
- [0016: Python 3.12 is the runtime floor, and old interpreters get a clear message](adr/0016-python-floor-and-guard.md)
- [0017: Restore an archived skill through the writer](adr/0017-restore.md)
- [0018: A read-only skills listing that shares the archive pass rules](adr/0018-skills-listing.md)
- [0019: The scan matches injection phrasing on folded text](adr/0019-scan-folds-before-matching.md)
- [0020: Files are written atomically and the lock is created exclusively](adr/0020-atomic-writes-and-an-exclusive-lock.md)
- [0021: A failed hook exits 0 and leaves one log line](adr/0021-a-failed-hook-leaves-a-log-line.md)
- [0022: Property tests for the pure rules, with Hypothesis in the dev group](adr/0022-property-tests-with-hypothesis.md)
- [0023: A link inside a skill cannot lead a write out of it](adr/0023-links-at-the-write-boundary.md)
- [0024: Hardening round 1, what was done and what was not](adr/0024-hardening-round-1.md)
- [0025: An optional second plugin shows and plays a skill event](adr/0025-an-optional-party-plugin.md)
- [0026: Recall is a local SQLite index with FTS5 and a plain-scan fallback](adr/0026-recall-is-a-local-sqlite-index.md)
- [0027: Recall is off by default and stores redacted text only](adr/0027-recall-is-opt-in-text-only-and-redacted.md)
- [0028: Recall results are data and pass the scan on the way out](adr/0028-recall-results-are-data.md)
- [0029: Review guards for stale reads, scan baselines and memory](adr/0029-review-guards-read-before-write-baselines-strict-memory.md)
- [0030: Learning does not depend on SessionEnd, and a limit is not a content failure](adr/0030-reliable-learning-across-sessions.md)
- [0031: Skills can be written to the user scope, only with approval](adr/0031-user-scope-for-skills.md)
- [0032: Logs are bounded behind a port, and every problem leaves a row](adr/0032-bounded-logs-and-a-problem-record.md)
- [0036: Drafts live outside the .claude folder](adr/0036-drafts-live-outside-the-claude-folder.md)
- [0037: Learning is automatic by default, and taint has two tiers](adr/0037-learning-is-automatic-by-default-and-taint-has-two-tiers.md)
- [0045: Skills are scored and new ones are on probation](adr/0045-skills-are-scored-and-new-ones-are-on-probation.md)
- [0038: Lessons are linted for shape, and skills carry usage signals](adr/0038-lessons-are-linted-for-shape-and-skills-carry-usage-signals.md)
- [0039: Adopting hand-written skills is an owner decision through the writer](adr/0039-adopting-hand-written-skills.md)
- [0040: Learning from a source on request goes through the same writer](adr/0040-learn-on-request-through-the-same-writer.md)
- [0041: A weekly train that only opens the promotion pull request](adr/0041-a-weekly-train-that-only-opens-the-promotion.md)
- [0043: The party mod ships inside the main plugin](adr/0043-the-party-mod-ships-inside-the-main-plugin.md)
- [0044: Background events reach the mod through a file, and `navyk code` gives the owner a code](adr/0044-background-events-reach-the-mod-through-a-file.md)
