# SPDX-License-Identifier: MIT
"""Fabricated sessions and secrets for the recall tests.

Every secret is put together at run time from pieces, so no secret-shaped literal sits in the
repository and the repository's own scanners stay quiet.
"""

from tests.fakes.transcripts import Transcript
from tests.fakes.world import PROJECT, World, make_world

ON = "[recall]\nenabled = true\nsettle_seconds = 0\n"
FOLDER = "/state/projects/-work-project"
LEAK = "toolresultleakword"


def aws_key() -> str:
    return "AK" + "IA" + "QWERTYUIOPASDFGH"


def github_token() -> str:
    return "gh" + "p_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8"


def bearer_header() -> str:
    return "Authorization: Bea" + "rer " + "abcdefghijklmnopqrstuvwxyz012345"


def private_key() -> str:
    head, tail = (
        "-----BEGIN " + "RSA PRIV" + "ATE KEY-----",
        "-----END " + "RSA PRIV" + "ATE KEY-----",
    )
    return f"{head}\n{'QUJDREVGR0hJSktMTU5PUA' * 4}\n{tail}"


def password_line() -> str:
    return "pass" + "word = " + "0123456789abcdef" * 2


def world_on(extra: str = "") -> World:
    return make_world(ON + extra)


def talk(*turns: str, cwd: str = PROJECT, day: str = "2026-12-01") -> Transcript:
    """A session of alternating owner and assistant text. The first turn is the owner's."""
    t = Transcript()
    for index, text in enumerate(turns):
        if index % 2 == 0:
            t.user(text, f"{day}T10:00:00Z")
        else:
            t.assistant(text)
    for row in t.rows:
        row["cwd"] = cwd
    return t


def put(w: World, session: str, t: Transcript, folder: str = FOLDER) -> str:
    path = f"{folder}/{session}.jsonl"
    w.fs.write_text(path, t.text())
    return path
