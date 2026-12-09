# SPDX-License-Identifier: MIT
"""Snapshots as tar.gz files. Extraction refuses paths that would leave the target folder."""

import tarfile
from collections.abc import Sequence
from pathlib import Path

from navyk.ports.errors import PortError

_SUFFIX = ".tar.gz"


def _without_links(info: tarfile.TarInfo) -> tarfile.TarInfo | None:
    """A link inside a skill is left out: the `data` filter would refuse to restore it."""
    return None if info.issym() or info.islnk() else info


class TarSnapshotStore:
    def __init__(self, folder: str) -> None:
        self._folder = Path(folder)

    def _free_name(self, label: str) -> Path:
        """The first name for this label that no snapshot uses, so none is ever replaced."""
        target, count = self._folder / f"{label}{_SUFFIX}", 1
        while target.exists():
            count += 1
            target = self._folder / f"{label}-{count}{_SUFFIX}"
        return target

    def create(self, label: str, root: str, rels: Sequence[str]) -> str:
        """Writes a new archive. A name that is taken gets a suffix, so no snapshot is replaced."""
        try:
            self._folder.mkdir(parents=True, exist_ok=True)
            target = self._free_name(label)
            with tarfile.open(target, "x:gz") as archive:
                for rel in rels:
                    if (Path(root) / rel).exists():
                        archive.add(Path(root) / rel, arcname=rel, filter=_without_links)
        except (OSError, tarfile.TarError) as error:
            raise PortError(str(error)) from error
        return str(target)

    def restore(self, snapshot: str, root: str) -> None:
        try:
            with tarfile.open(snapshot, "r:gz") as archive:
                archive.extractall(root, filter="data")  # the data filter rejects escapes and links
        except (OSError, tarfile.TarError) as error:
            raise PortError(str(error)) from error

    def exists(self, snapshot: str) -> bool:
        return Path(snapshot).is_file()

    def prune(self, keep: int) -> None:
        snapshots = sorted(self._folder.glob(f"*{_SUFFIX}"))
        for old in snapshots[: max(len(snapshots) - keep, 0)]:
            old.unlink(missing_ok=True)
