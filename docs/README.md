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
- [Command line reference](how-to/cli-reference.md): every command and flag
- [The owner code](how-to/owner-code.md)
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
- [Evals of new skills](how-to/evals.md)
- [The curator](how-to/curator.md)
- [Memory facts](how-to/memory-facts.md)
- [The notice at session start](how-to/session-start-notice.md)
- [Pin or lock a skill](how-to/pin-and-lock-a-skill.md)
- [Plugin options](how-to/plugin-options.md): `party` and `events`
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
- [Design choices](explanation/design-choices.md): the reasons behind the smaller choices, by topic
- [How navyk compares](explanation/comparison.md)
- [Prior art](explanation/prior-art.md)
- [Supply chain](explanation/supply-chain.md) and [upgrading](explanation/upgrading.md)
- [Licensing](explanation/licensing.md)
- [About the name](explanation/about-the-name.md)
