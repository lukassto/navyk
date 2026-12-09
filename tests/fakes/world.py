# SPDX-License-Identifier: MIT
"""A complete set of dependencies built from fakes, with the real defaults and messages."""

import tomllib
from dataclasses import dataclass
from pathlib import Path

from navyk.adapters.logs import BoundedLogs
from navyk.app.deps import Deps
from navyk.app.rulesets import live_logs, log_limits
from navyk.core.messages import Catalog
from navyk.core.paths import state_paths
from navyk.core.result import Ok
from navyk.core.settings import Settings, merge_settings
from tests.fakes.fs import MemoryFileSystem
from tests.fakes.recall import MemoryRecall
from tests.fakes.runners import FakeEvaluator, FakeProcessRunner, FakeReviewer
from tests.fakes.small import (
    FakeClock,
    FakeEnvironment,
    MemoryLedger,
    MemoryQueue,
    MemorySnapshots,
)

PLUGIN = Path(__file__).resolve().parents[2] / "plugin"
HOME = "/state/navyk"
PROJECT = "/work/project"


@dataclass
class World:
    deps: Deps
    fs: MemoryFileSystem
    clock: FakeClock
    runner: FakeProcessRunner
    env: FakeEnvironment
    ledger: MemoryLedger
    queue: MemoryQueue
    snapshots: MemorySnapshots
    reviewer: FakeReviewer
    evaluator: FakeEvaluator
    recall: MemoryRecall


def load_settings(user_toml: str | None = None) -> Settings:
    text = (PLUGIN / "navyk/config/defaults.toml").read_text(encoding="utf-8")
    merged = merge_settings(text, user_toml)
    assert isinstance(merged, Ok)
    return merged.value


def catalog() -> Catalog:
    return Catalog(tomllib.loads((PLUGIN / "navyk/messages/en.toml").read_text(encoding="utf-8")))


def make_world(user_toml: str | None = None) -> World:
    clock = FakeClock()
    fs = MemoryFileSystem(clock.now)
    settings = load_settings(user_toml)
    runner, env, ledger, queue = (
        FakeProcessRunner(),
        FakeEnvironment(),
        MemoryLedger(),
        MemoryQueue(),
    )
    snapshots, reviewer, evaluator = MemorySnapshots(fs), FakeReviewer(), FakeEvaluator()
    recall = MemoryRecall()
    paths = state_paths(HOME, "/state/projects", settings)
    logs = BoundedLogs(
        fs,
        paths.logs,
        log_limits(settings),
        live_logs(settings),
        catalog().msg("logs.truncated"),
        clock.now,
    )
    deps = Deps(
        fs=fs,
        clock=clock,
        runner=runner,
        env=env,
        snapshots=snapshots,
        ledger=ledger,
        logs=logs,
        queue=queue,
        reviewer=reviewer,
        evaluator=evaluator,
        recall=recall,
        settings=settings,
        catalog=catalog(),
        paths=paths,
        plugin_root="/plugin",
        version="9.9.9",
        python_floor=(3, 12),
    )
    return World(
        deps, fs, clock, runner, env, ledger, queue, snapshots, reviewer, evaluator, recall
    )
