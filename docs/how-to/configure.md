# Configure navyk

navyk works with its defaults. This page shows how to change them.

## How do I create the config file?

Run `/navyk:setup`, or `python3 -I <plugin>/bin/navyk_cli.py setup`. It writes `~/.claude/navyk/config.toml` with every setting commented out, so nothing changes until you remove a leading `#`. An existing file is never overwritten.

Set `NAVYK_HOME` to keep all navyk state, including `config.toml`, in another folder. Set `NAVYK_PROJECTS_DIR` to point at another Claude Code projects folder (transcripts and memory). With `NAVYK_HOME` set and no `NAVYK_PROJECTS_DIR`, that folder is `$NAVYK_HOME/projects`.

## Where do the drafts go, and can I move them?

The background reviewer writes its drafts to `~/.local/state/navyk/drafts`, or below `XDG_STATE_HOME` when that is set. With `NAVYK_HOME` set they stay in `$NAVYK_HOME/drafts`, unless that path has a `.claude` folder in it: then they go to the state folder default above. Set `paths.drafts_root` to an absolute path or one that starts with `~/` to choose another folder. A root below a `.claude` folder is refused with `E_CONFIG_INVALID`: Claude Code denies every write there in dontAsk mode, so no draft could be saved. `navyk setup` and `navyk doctor` print the drafts folder in use, and warn when the state folder is below `.claude` (the state files are fine there, only the drafts move). See [why](../explanation/design-choices.md#drafts-live-outside-the-claude-folder).

## How do I turn things off?

- Stop all background passes without editing anything: create the file `auto-off` in the navyk home. `navyk doctor` and `navyk setup` then say `background review: off, the auto-off file exists`.
- Switch the review off in the config: `[review]` `enabled = false`.
- No memory writes: `[memory]` `enabled = false`.
- No evals of new skills: `[policy]` `evals = "off"`.

## How do I change what counts as outside content?

`taint.fetch_commands` lists shell commands that fetch or run something from outside (`curl`, `wget`, `git clone`, `gh`, `ssh`, `npx`, `uvx`, `pnpx`) and taint the session. `taint.mild_commands` lists installs of the project's own dependencies (`npm install`, `pnpm add`, `yarn add`, `pip install`, `uv add`, `uv sync`, `cargo add`, `go get`). They are recorded as `local:install` and do not taint. An install that names a URL or a git address, a global install and a command that also matches `taint.fetch_commands` stay strict. Empty `taint.mild_commands` to make every install taint again. The trade-off is in [what we do not stop](../explanation/what-we-do-not-stop.md).

## How do I tell the retries of a failed review apart?

`review.retry_minutes` is the wait before a session whose review failed is tried again, `review.max_attempts` the number of attempts, `review.deferral_minutes` and `review.max_deferrals` the wait and the cap for limits, denials and a missing login. `review.auth_patterns` lists the output that means `claude` is not logged in.

## How do I stop the review in the middle of a session?

`[review]` `mid_session = false`. It is on by default: a long session is reviewed in parts while it runs, a Stop checkpoint queues it after `review.mid_session_every` new tool calls, and no review starts when nothing new happened. A very long session is read in passes of `review.pass_tool_calls` tool calls each. See [why](../explanation/design-choices.md#learning-does-not-depend-on-sessionend).

## How do I write skills to my user folder?

Set `[skills]` `scope = "user"` and `[policy]` `approval = "on"`. Class-level skills then land in `~/.claude/skills`, where Claude Code loads them in every project ([skills documentation](https://code.claude.com/docs/en/skills)). Every proposal waits for `/navyk:approve`, because a skill there reaches projects that were never reviewed. In any other approval mode, a skill write in the user scope is refused with `E_SCOPE_APPROVAL`. See [why](../explanation/design-choices.md#skills-can-be-written-to-the-user-scope-only-with-approval).

## How do I limit what a session start adds?

The session start names the navyk-made skills of the project. `[context]` `skills_max`, `skills_chars` and `description_chars` cap the list. Set `skills_max = 0` to leave it out.

## How do I keep the logs small?

They are bounded already: `[logs]` `max_bytes`, `keep`, `budget_bytes`, `max_age_days` and `capture_bytes` set the limits, and [state and disk use](../explanation/state-and-disk-use.md) lists every file. To see what the background passes did wrong, run `navyk problems`, see [see what went wrong](see-what-went-wrong.md).

## How do I turn recall on?

Recall is the one feature that is off by default, because it stores conversation text on disk. Set `[recall]` `enabled = true`, then read [search past sessions](search-past-sessions.md).

## How do I make it ask me first?

Learning is automatic by default: `[policy]` `approval = "off"` stages nothing, also for sessions that read outside content. Two settings put a gate in front of it, see [approve a proposal](approve.md):

- `approval = "tainted"`: proposals from a session that used outside content wait, the others apply.
- `approval = "on"`: every proposal waits until you apply it.

Injection phrasing is held in every mode. An older config with `approval = "off"` now means automatic, see [upgrading](../explanation/upgrading.md#what-changed-for-approval-and-taint).

## How do I change what counts as outside content?

Reading a local file outside the project is mild when it lies inside the local scope: it is recorded but does not taint the session. Set `[taint]` `local_scope` to `parent` (default: the project's parent folder, so sibling projects), `project` (only the project and `local_roots`) or `none` (every read outside the project taints). `local_roots` adds folders, absolute or starting with `~`. `never_local` lists folders that always taint, by default downloads, temp folders, plugin caches and other sessions' transcripts. `navyk doctor` and `navyk setup` print the effective scope folder. See [why](../explanation/design-choices.md#taint-has-two-tiers).

## Which keys did the earlier prototype have?

| Prototype key | Key now |
| --- | --- |
| `auto_review` | `review.enabled` |
| `min_tool_calls` | `review.min_tool_calls` |
| `mid_session_review`, `mid_session_every` | `review.mid_session` (now on by default), `review.mid_session_every` |
| `review_model`, `review_max_turns` | `review.model`, `review.max_turns` |
| `memory`, `memory_types_auto` | `memory.enabled`, `memory.auto_types` |
| `web_learning`, `evals` | `policy.web_learning`, `policy.evals` |
| `auto_archive`, `auto_consolidate` | `curator.auto_archive`, `curator.auto_consolidate` |
| `archive_after_sessions`, `archive_after_days`, `stale_after_days` | `curator.archive_after_sessions`, `curator.archive_after_days`, `curator.stale_after_days` |
| `prompt_audit` | `curator.prompt_audit` |
| `rule_counters`, `harmful_votes_to_flag` | `rules.counters`, `rules.harmful_votes_to_flag` |

## What happens with a wrong key?

The whole file is refused with `E_CONFIG_INVALID`, and `navyk doctor` shows which key. The defaults do not apply silently in that case, so a typo cannot switch a guard off unseen.

Every key, its default and its meaning is in the [configuration reference](../reference/config.md).
