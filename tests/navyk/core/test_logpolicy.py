# SPDX-License-Identifier: MIT
from navyk.core.logpolicy import (
    LogFile,
    LogLimits,
    base_name,
    doomed,
    is_rotated,
    needs_rotation,
    rotation_names,
    tail,
    truncate,
)

LIMITS = LogLimits(max_bytes=100, keep=3, budget_bytes=250, max_age_days=10, capture_bytes=20)
DAY = 86400.0


def test_truncate_cuts_bytes_not_characters_and_says_how_much() -> None:
    assert truncate("abc", 10, "[cut {n}]") == "abc"
    assert truncate("abcdef", 4, "[cut {n}]") == "abcd[cut 2]"
    assert truncate("äää", 3, "[{n}]") == "ä[4]"  # never half a character


def test_tail_keeps_the_end() -> None:
    assert tail("abcdef", 4, "[cut {n}]") == "[cut 2]cdef"
    assert tail("ab", 4, "[cut {n}]") == "ab"


def test_rotation_shifts_every_file_one_place() -> None:
    assert rotation_names("a.log", 3) == [
        ("a.log.2", "a.log.3"),
        ("a.log.1", "a.log.2"),
        ("a.log", "a.log.1"),
    ]
    assert rotation_names("a.log", 0) == []
    assert needs_rotation(90, 20, LIMITS)
    assert not needs_rotation(0, 500, LIMITS)
    assert is_rotated("a.log.2")
    assert not is_rotated("a.log")
    assert base_name("a.log.2") == "a.log"


def test_old_files_go_first_then_the_oldest_until_the_budget_holds() -> None:
    files = [
        LogFile("live.log", 100, 0.0),
        LogFile("new.log", 100, 1 * DAY),
        LogFile("mid.log", 100, 5 * DAY),
        LogFile("ancient.log", 10, 20 * DAY),
    ]
    assert doomed(files, ["live.log"], LIMITS) == ["ancient.log", "mid.log"]
    assert doomed(files[:1], ["live.log"], LIMITS) == []  # a live log is never chosen
