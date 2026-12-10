# SPDX-License-Identifier: MIT
from navyk.app import fsresult
from navyk.core.codes import ErrorCode
from navyk.core.result import Err, Ok
from tests.fakes.fs import MemoryFileSystem


def test_results_instead_of_port_errors() -> None:
    fs = MemoryFileSystem()
    assert fsresult.write(fs, "/a/b", "x", 0o644) == Ok(None)
    assert fsresult.read(fs, "/a/b") == Ok("x")
    assert fsresult.move(fs, "/a/b", "/a/c", 0o755) == Ok(None)
    fs.broken.add("/bad")
    for failed in (
        fsresult.read(fs, "/nope"),
        fsresult.write(fs, "/bad/x", "y", 0o644),
        fsresult.move(fs, "/missing", "/z", 0o755),
    ):
        assert isinstance(failed, Err)
    read = fsresult.read(fs, "/nope")
    assert isinstance(read, Err)
    assert read.failure.code is ErrorCode.IO_READ


def test_read_through_streams_lines_and_reports_a_read_error() -> None:
    fs = MemoryFileSystem()
    fs.write_text("/a", "x\ny\n")
    assert fsresult.read_through(fs, "/a", list) == Ok(["x", "y"])
    failed = fsresult.read_through(fs, "/nope", list)
    assert isinstance(failed, Err)
    assert failed.failure.code is ErrorCode.IO_READ
