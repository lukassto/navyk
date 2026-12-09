# SPDX-License-Identifier: MIT
"""The explicit dependencies of every service: narrow ports plus the loaded configuration."""

from dataclasses import dataclass

from navyk.core.messages import Catalog
from navyk.core.paths import StatePaths
from navyk.core.settings import Settings
from navyk.ports.clock import Clock
from navyk.ports.env import Environment
from navyk.ports.evaluator import SkillEvaluator
from navyk.ports.filesystem import FileSystem
from navyk.ports.ledger import Ledger
from navyk.ports.logs import LogStore
from navyk.ports.process import ProcessRunner
from navyk.ports.queue import QueueStore
from navyk.ports.recall import RecallIndex
from navyk.ports.reviewer import ReviewerRunner
from navyk.ports.snapshots import SnapshotStore


@dataclass(frozen=True)
class Deps:
    fs: FileSystem
    clock: Clock
    runner: ProcessRunner
    env: Environment
    snapshots: SnapshotStore
    ledger: Ledger
    logs: LogStore
    queue: QueueStore
    reviewer: ReviewerRunner
    evaluator: SkillEvaluator
    recall: RecallIndex
    settings: Settings
    catalog: Catalog
    paths: StatePaths
    plugin_root: str
    version: str
    python_floor: tuple[int, int]

    def now_iso(self) -> str:
        return self.clock.now().replace(microsecond=0).isoformat()

    def today(self) -> str:
        return self.clock.now().date().isoformat()
