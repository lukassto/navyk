<h1 align="center">
  <img src="assets/logo/navyk-lockup.svg" alt="navyk" width="420">
</h1>

<p align="center"><b>Skills earn their place</b></p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/hero-dark.svg">
    <img src="assets/hero-light.svg" alt="An example: three Claude Code sessions each have the same sentence typed in: run the linter before you commit. Only the repeated instruction is learned: a one-off, fix a typo, is not kept. The three lines become one skill, lint before commit, which is checked before it is written. In a fourth session you type commit my changes and Claude runs the linter first. You did not have to say it again." width="880">
  </picture>
</p>

<p align="center">
  <a href="https://github.com/lukassto/navyk/actions/workflows/ci.yml"><img src="https://github.com/lukassto/navyk/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/licence-MIT-blue" alt="Licence: MIT"></a>
  <img src="https://img.shields.io/badge/python-3.12%2B-blue" alt="Python 3.12 or newer">
  <img src="https://img.shields.io/badge/typed-mypy%20strict-blue" alt="Typed with mypy strict">
  <img src="https://img.shields.io/badge/runtime%20dependencies-none-blue" alt="No runtime dependencies">
</p>


**Correct Claude once or twice and it remembers.** navyk watches for corrections and for instructions you repeat, and turns the ones that hold for a class of tasks into skills, so you stop repeating them. A plain script does the writing, never the model, and it checks every change, so a page Claude reads cannot write into your skills on its own. The checks are heuristics and can miss things, see [what we do not stop](docs/explanation/what-we-do-not-stop.md). The name is the Russian word навык (navyk), a skill acquired by practice.

## Install

You need Claude Code and Python 3.12 or newer as `python3`. Nothing else is installed.

```sh
claude plugin marketplace add lukassto/navyk
claude plugin install navyk@navyk
```

Then run `/navyk:setup` in Claude Code. More in [install navyk](docs/how-to/install.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/demo-dark.svg">
    <img src="assets/demo-light.svg" alt="Terminal transcript: install the plugin with two commands and start Claude. Asked to add zod, Claude runs npm install; you say no, use pnpm, not npm, and it uses pnpm. A few sessions later, the next start shows the notice that navyk created the skill use-pnpm. Asked to add dayjs, Claude uses pnpm right away, no reminder needed." width="880">
  </picture>
</p>

## Why does it exist?

An agent that rewrites its own skills and memory can be steered by any text it reads. A web page, an issue or a tool output can try to plant an instruction in a skill, and from there it runs in every later session. navyk keeps the model on the proposing side and puts the writing in plain code that can be read, tested and audited.

## How does it work?

The review reads a digest of the session and writes drafts only. The writer treats every draft as untrusted input: it takes a snapshot, asks for evidence from the session, lints the result and records the change in a ledger. Skills are never deleted, only archived. See [how learning works](docs/explanation/how-learning-works.md).

## What keeps it safe?

| Guard | What it stops |
| --- | --- |
| [Deterministic writer](docs/explanation/why-a-deterministic-writer.md) | A model changing skills directly, or a lesson with no evidence in the session. |
| [Scan of every write](docs/explanation/design-choices.md#the-scan-sees-folded-text) | Hidden characters, hidden comments and instructions aimed at the AI. |
| [Taint tracking](docs/explanation/design-choices.md#taint-has-two-tiers), two tiers | A lesson, URL or command planted through a page or tool result. Reading a neighbouring project does not count. |
| [Staged approval](docs/explanation/design-choices.md#staged-approval), optional and off by default (`policy.approval`) | With `tainted` or `on`, an unattended change from a tainted session or any session. Flagged text is always held. |
| [Owner code](docs/explanation/design-choices.md#deciding-commands-need-an-owner-code) | An agent approving or rolling back its own change. Commands that decide need a code that only you see. |
| [Probation](docs/how-to/skill-probation.md) | A harmful new skill staying in use: it is re-scanned and archived at once on clear harm. |
| [Rollback](docs/explanation/design-choices.md#rollback) | A bad change that got through. |
| [Recall output scan](docs/explanation/design-choices.md#recall-results-are-data) | A poisoned past session that would re-inject itself when quoted. |

The [threat model](docs/explanation/threat-model.md) explains each guard. navyk does not judge whether a skill is true or wise, and it cannot stop a person from approving a bad change: see [what we do not stop](docs/explanation/what-we-do-not-stop.md).

## Good to know

- **Platforms.** macOS and Linux. The hooks call `python3`, and Windows is not supported.
- **Cost.** The background review uses tokens: one Claude call per pass of at most 150 new tool calls (`review.pass_tool_calls`), for a session of 10 or more tool calls, repeated while a long session runs (`review.mid_session`). New skills are also test-run (`policy.evals`, capped at `evals.max_cost_usd` per skill), and a weekly curator pass reviews the library. Each review call is bounded by `review.max_turns` (40) and `review.timeout_seconds` (3600), and there is no overall dollar cap. Switch it off with `review.enabled = false` or by creating the file `auto-off` in `~/.claude/navyk`, see [configure navyk](docs/how-to/configure.md#how-do-i-turn-things-off).
- **Privacy.** Everything stays on your machine: state in `~/.claude/navyk`, drafts in `~/.local/state/navyk`, skills and memory facts in your project, and the recall index, if you opt in, in the navyk home. There is no telemetry, and the plugin makes no network calls. What leaves is what your own Claude Code sends for the review, the evals and the curator pass. See [state and disk use](docs/explanation/state-and-disk-use.md).
- **Limits.** navyk does not judge whether a skill is wise, and it cannot stop you from approving a bad one. Read [what we do not stop](docs/explanation/what-we-do-not-stop.md) before you rely on it.
- **Uninstall.** Two commands, and your skills stay. See [uninstall navyk](docs/how-to/uninstall.md).

## Day to day

Most of the time there is nothing to do. `navyk <command>` stands for `python3 -I <plugin>/bin/navyk_cli.py <command>`, and the rule that navyk adds to every session names the path. The [command reference](docs/how-to/cli-reference.md) shows the full form of every command. Commands that decide or change history (`approve`, `reject`, `rollback`, `restore`, `retry`, `requeue`, `apply`, `apply-curator`, `adopt`, `unadopt`, `learn-apply`) need an owner code: run `navyk code` in your own terminal and add `--code <code>`, see [approve a proposal](docs/how-to/approve.md). These are the commands you may reach for:

- `navyk doctor` prints the version, the Python it runs on, the config, the state folders and what waits or went wrong.
- `navyk problems` shows what went wrong in a background pass, and `navyk retry <session>` tries a stuck session again ([see what went wrong](docs/how-to/see-what-went-wrong.md)).
- `navyk explain <session>` shows, in numbers, why a session taught something or nothing ([explain a session](docs/how-to/explain-a-session.md)).
- `navyk log` shows one timeline of what navyk did and why it did nothing ([see what navyk did](docs/how-to/see-what-navyk-did.md)).
- `navyk skills` lists your skills, where they came from and what the next archive pass would do ([see your skills](docs/how-to/see-your-skills.md)).
- `navyk skills --score` rates your agent-made skills, and new ones are watched and archived when harmful ([skill probation](docs/how-to/skill-probation.md)).
- `/navyk:approve` reviews proposals that wait for you ([approve a proposal](docs/how-to/approve.md)).
- `navyk restore <skill>` brings an archived skill back ([restore a skill](docs/how-to/restore-a-skill.md)).
- `navyk rollback <id>` undoes one change from the ledger ([roll back a change](docs/how-to/rollback.md)).
- `navyk recall` searches your past sessions, once you opt in ([search past sessions](docs/how-to/search-past-sessions.md)).
- `/navyk:learn` turns a directory or notes file into a skill proposal ([learn a skill](docs/how-to/learn-a-skill.md)), `navyk adopt <skill>` lets navyk patch one of yours ([adopt a skill](docs/how-to/adopt-a-skill.md)), and `navyk audit` scans any skills folder ([audit skills](docs/how-to/audit-skills.md)).

## Optional pieces

The plugin also ships a small mod: you see one coloured line and hear a short chime when a skill is created, updated or restored, and a toast when a background pass does something ([what you see and hear](docs/how-to/see-what-navyk-did.md#what-do-i-see-and-hear-in-the-session)). Recall is a local index of your past sessions, off by default and stored as redacted text on your disk only.

## Prior art

Self-learning skills for coding agents are an established idea. navyk's contribution is the safety layer: a deterministic writer, lessons that rest on evidence only, a review that tracks taint, a scan of every write and optional staged approval. Learning is automatic by default, and every automatic change from a session that used outside content is marked and can be rolled back. See [prior art](docs/explanation/prior-art.md).

## Where to go next

- [Documentation index](docs/README.md): tutorial, how-to guides, reference, explanation and design choices.
- [Your first learned skill](docs/tutorials/first-learned-skill.md): a worked example with the pnpm correction.
- [llms.txt](llms.txt) and [llms-agents.txt](llms-agents.txt) if you are an AI agent.
- [AGENTS.md](AGENTS.md) and [CONTRIBUTING.md](CONTRIBUTING.md) if you work on the code.

## Licence

navyk is open source under the [MIT License](LICENSE).
