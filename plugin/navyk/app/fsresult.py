# SPDX-License-Identifier: MIT
"""File system calls that return results instead of raising port errors."""

from collections.abc import Callable, Iterator

from navyk.core.codes import ErrorCode
from navyk.core.result import Ok, Result, err
from navyk.ports.errors import PortError
from navyk.ports.filesystem import FileSystem


def read(fs: FileSystem, path: str) -> Result[str]:
    try:
        return Ok(fs.read_text(path))
    except PortError as error:
        return err(ErrorCode.IO_READ, path=path, detail=error)


def read_through[T](fs: FileSystem, path: str, consume: Callable[[Iterator[str]], T]) -> Result[T]:
    """Feeds the lines of a file to `consume` as they are read. A read error becomes a result."""
    try:
        return Ok(consume(fs.read_lines(path)))
    except PortError as error:
        return err(ErrorCode.IO_READ, path=path, detail=error)


def write(fs: FileSystem, path: str, text: str, mode: int) -> Result[None]:
    try:
        fs.write_text(path, text, mode)
    except PortError as error:
        return err(ErrorCode.IO_WRITE, path=path, detail=error)
    return Ok(None)


def move(fs: FileSystem, source: str, target: str, folder_mode: int) -> Result[None]:
    try:
        fs.move(source, target, folder_mode)
    except PortError as error:
        return err(ErrorCode.IO_WRITE, path=target, detail=error)
    return Ok(None)
