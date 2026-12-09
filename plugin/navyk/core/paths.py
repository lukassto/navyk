# SPDX-License-Identifier: MIT
"""Path arithmetic on strings. Touching the disk is the file system port's job."""

import posixpath
import re
from dataclasses import dataclass

from navyk.core.settings import Settings


def join(*parts: str) -> str:
    return posixpath.join(*parts)


def parent(path: str) -> str:
    return posixpath.dirname(posixpath.normpath(path))


def within(root: str, path: str) -> bool:
    """True when `path` is `root` or below it, after normalising both."""
    root_n, path_n = posixpath.normpath(root), posixpath.normpath(path)
    return path_n == root_n or path_n.startswith(root_n.rstrip("/") + "/")


def has_component(path: str, name: str) -> bool:
    """True when one folder of `path` is called `name`, like `.claude` in `/h/.claude/x`."""
    return name in posixpath.normpath(path).split("/")


def slug(path: str) -> str:
    """The directory name Claude Code gives a project under its projects folder."""
    return re.sub(r"[^A-Za-z0-9]", "-", path)


def safe_relative(rel: str) -> bool:
    """A relative path that stays below its base: no absolute path, no `..`."""
    norm = posixpath.normpath(rel)
    return bool(rel) and not norm.startswith(("/", "..")) and norm != "."


def is_normalised(rel: str) -> bool:
    """A path that is already in its simplest form: no `.`, `..` or doubled slash segments."""
    return posixpath.normpath(rel) == rel


@dataclass(frozen=True)
class StatePaths:
    """Every file and folder navyk keeps, all below one home."""

    home: str
    config: str
    queue: str
    reviewed: str
    ledger: str
    snapshots: str
    drafts: str
    digests: str
    staged: str
    rule_stats: str
    owner_codes: str
    logs: str
    lock: str
    off_switch: str
    seen: str
    curated: str
    recall: str
    projects: str


def state_paths(
    home: str, projects: str, settings: Settings, drafts: str | None = None
) -> StatePaths:
    """`drafts` is the resolved drafts folder. Without it, the drafts live below the home."""

    def at(key: str) -> str:
        return join(home, settings.string(key))

    return StatePaths(
        home=home,
        config=at("files.config"),
        queue=at("files.queue"),
        reviewed=at("files.reviewed"),
        ledger=at("files.ledger"),
        snapshots=at("files.snapshots"),
        drafts=drafts if drafts is not None else at("files.drafts"),
        digests=at("files.digests"),
        staged=at("files.staged"),
        rule_stats=at("files.rule_stats"),
        owner_codes=at("files.owner_codes"),
        logs=at("files.logs"),
        lock=at("files.lock"),
        off_switch=at("files.off_switch"),
        seen=at("files.seen"),
        curated=at("files.curated"),
        recall=at("files.recall"),
        projects=projects,
    )


@dataclass(frozen=True)
class ProjectPaths:
    """Where a project keeps its skills and where navyk archives them."""

    root: str
    skills: str
    archive: str

    def skill(self, name: str) -> str:
        return join(self.skills, name)


def project_paths(project: str, settings: Settings, user_home: str = "") -> ProjectPaths:
    """The skills and archive folders. With skills.scope = user they are below the user's home."""
    root = user_home if settings.string("skills.scope") == "user" and user_home else project
    return ProjectPaths(
        root,
        join(root, settings.string("paths.skills_dir")),
        join(root, settings.string("paths.archive_dir")),
    )
