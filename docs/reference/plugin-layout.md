# Plugin layout

The marketplace file `.claude-plugin/marketplace.json` at the repository root defines the marketplace `navyk` with one plugin whose source is `./plugin`. The plugin also holds a mod, a hooks module `hooks/register.tsx` listed under `modules` in `hooks/hooks.json` next to the command hooks, with a generated chime in `sounds/` (see [see what navyk did](../how-to/see-what-navyk-did.md#what-do-i-see-and-hear-in-the-session)). Claude Code installs the folder of the plugin you choose and nothing else from the repository.

| Path | Holds |
| --- | --- |
| `plugin/.claude-plugin/plugin.json` | The manifest: name, description and the version, which is the single source of `navyk.__version__`. release-please updates it together with `pyproject.toml`, and the release workflow updates `uv.lock`. |
| `plugin/python-floor.txt` | The Python floor, one line. The entry guard and the package both read it. See [why](../explanation/design-choices.md#python-312-is-the-floor-and-old-interpreters-get-a-clear-message). |
| `plugin/hooks/hooks.json` | The hook definitions, see the [hooks reference](hooks.md). |
| `plugin/hooks/register.tsx`, `events.ts` | The mod: the coloured lines, and the line under the answer, status line, toast and chime for background events. Its options `party` and `events` are `userConfig` in the manifest, see [plugin options](../how-to/plugin-options.md). |
| `plugin/sounds/` | The generated chime. |
| `plugin/skills/` | `skill-review`, `skill-curate`, `setup`, `approve`, `recall` and `learn`. |
| `plugin/agents/` | `skill-reviewer` and `skill-curator`. They read and write drafts only. |
| `plugin/bin/` | Thin entry scripts for the hooks, the background pass and the `navyk` command line. Each runs the version guard `_guard.py` first and then calls into `navyk.entry`. |
| `plugin/navyk/` | The Python package, standard library only. |
| `plugin/navyk/config/defaults.toml` | Configuration, read with `tomllib`, see the [configuration reference](config.md). |
| `plugin/navyk/messages/en.toml` | The message catalog for all user-visible text, including the [error codes](error-codes.md). |

## What are the layers of the package?

| Layer | Holds | May import |
| --- | --- | --- |
| `navyk.core` | Models, rules, decisions, scan, lint, digest, taint, plans. Pure functions, no I/O. | core |
| `navyk.ports` | One `Protocol` per module: file system, clock, process runner, environment, snapshot store, ledger, queue, reviewer runner, skill evaluator, recall index, log store. | core, ports |
| `navyk.app` | Services that take a `Deps` object of ports: the pipeline, the writer, staging, rollback, review, curator, notice. | core, ports, app |
| `navyk.adapters` | The real ports. The only code that imports `os`, `pathlib`, `subprocess`, `shutil`, `tarfile`, `tempfile` and `time`. | core, ports, adapters |
| `navyk.entry` | Hook handlers, the background pass and the command line. The composition root. | everything |

`uv run poe layers` enforces this with import-linter, see [why](../explanation/design-choices.md#ports-results-and-enforced-layers). Entry scripts run with `python3 -I`, so they put `plugin/` on the import path themselves.

## Where does state live?

Under `~/.claude/navyk/`, or `$NAVYK_HOME`: `config.toml`, `queue.jsonl`, `reviewed.jsonl`, `ledger.jsonl`, `snapshots/`, `digests/`, `staged/`, `owner-codes.json`, `rule-stats.json`, `review.lock`, `logs/` (including `problems.jsonl` and `notifications.jsonl`), `seen/`, `curated/`, the `auto-off` file when you create it, and `recall.db` once recall is turned on, see [search past sessions](../how-to/search-past-sessions.md). The drafts of the reviewer are in `~/.local/state/navyk/drafts` unless `NAVYK_HOME` or `paths.drafts_root` moves them, see [configure navyk](../how-to/configure.md#where-do-the-drafts-go-and-can-i-move-them). The skills and the archive stay in the project, in `.claude/skills/` and `.claude/skills-archive/`.
