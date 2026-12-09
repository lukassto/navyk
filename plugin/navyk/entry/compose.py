# SPDX-License-Identifier: MIT
"""The composition root: builds the real adapters and wires them into the dependencies."""

import navyk
from navyk.adapters.claude_evaluator import ClaudeEvaluator
from navyk.adapters.claude_reviewer import ClaudeReviewer
from navyk.adapters.clock import SystemClock
from navyk.adapters.env import ProcessEnvironment
from navyk.adapters.fs import LocalFileSystem
from navyk.adapters.ledger import JsonlLedger
from navyk.adapters.logs import BoundedLogs
from navyk.adapters.process import LocalProcessRunner
from navyk.adapters.queue import JsonlQueue
from navyk.adapters.recall_sqlite import SqliteRecall
from navyk.adapters.snapshots import TarSnapshotStore
from navyk.app.config import load_catalog, load_config, load_floor
from navyk.app.deps import Deps
from navyk.app.notify import Notifier
from navyk.app.notifying_ledger import NotifyingLedger
from navyk.app.rulesets import live_logs, log_limits
from navyk.core.messages import Catalog
from navyk.core.result import Ok, Result


def catalog_for(plugin_root: str) -> Catalog:
    """The message catalog ships with the plugin, so a failure to load it is a bug."""
    loaded = load_catalog(LocalFileSystem(), plugin_root)
    if not isinstance(loaded, Ok):
        raise TypeError(loaded.failure.code)
    return loaded.value


def build_deps(plugin_root: str) -> Result[Deps]:
    fs, env, runner = LocalFileSystem(), ProcessEnvironment(), LocalProcessRunner()
    config = load_config(fs, env, plugin_root)
    if not isinstance(config, Ok):
        return config
    floor = load_floor(fs, plugin_root)
    if not isinstance(floor, Ok):
        return floor
    settings, paths = config.value.settings, config.value.paths
    fallbacks = settings.words("review.claude_fallbacks")
    expanded = tuple(env.home() + f[1:] if f.startswith("~") else f for f in fallbacks)
    catalog = catalog_for(plugin_root)
    clock = SystemClock()
    logs = BoundedLogs(
        fs,
        paths.logs,
        log_limits(settings),
        live_logs(settings),
        catalog.msg("logs.truncated"),
        clock.now,
    )
    return Ok(
        Deps(
            fs=fs,
            clock=clock,
            runner=runner,
            env=env,
            snapshots=TarSnapshotStore(paths.snapshots),
            ledger=NotifyingLedger(JsonlLedger(fs, paths.ledger), Notifier(logs, clock, settings)),
            logs=logs,
            queue=JsonlQueue(fs, paths.queue, paths.reviewed),
            reviewer=ClaudeReviewer(runner, expanded),
            evaluator=ClaudeEvaluator(fs, runner, expanded),
            recall=SqliteRecall(
                paths.recall,
                prefer_fts=settings.string("recall.fts5") == "auto",
                busy_seconds=settings.number("recall.timeout_seconds"),
                words=settings.number("recall.snippet_words"),
            ),
            settings=settings,
            catalog=catalog,
            paths=paths,
            plugin_root=plugin_root,
            version=navyk.__version__,
            python_floor=floor.value,
        )
    )
