# SPDX-License-Identifier: MIT
"""Text from drafts, skill names and transcripts never carries control sequences to a terminal."""

import io
import json

import pytest

from navyk.app.pipeline import Outcome
from navyk.core.codes import ErrorCode
from navyk.core.result import Failure
from navyk.core.terminal import clean
from navyk.entry import cli
from navyk.entry.format import outcome_line
from navyk.entry.safe_out import SafeOut
from tests.fakes.real import Install, install
from tests.fakes.world import PLUGIN, catalog

HOSTILE = "evil\n\x1b[2J\x1b]0;owned\x07\u202eleft\u200bzero\x85next\x7f"
ROOT = str(PLUGIN)


def _is_plain(text: str) -> bool:
    return all(c == "\n" or c.isprintable() for c in text)


def test_every_control_format_and_line_break_character_is_replaced() -> None:
    cleaned = clean(HOSTILE)
    assert cleaned == "evil?" + "?[2J?]0;owned?" + "?left?zero?next?"
    assert "\n" not in cleaned
    assert clean("a\nb", keep="\n") == "a\nb"
    plain = "plain text, with \u00fcmlauts and \u65e5\u672c"
    assert clean(plain) == plain


def test_message_parameters_are_cleaned_but_the_template_keeps_its_lines() -> None:
    c = catalog()
    line = c.msg("cli.rejected", label=HOSTILE, reason="x")
    assert _is_plain(line)
    assert "\n" not in line


def test_a_refusal_for_a_draft_name_cannot_forge_a_line() -> None:
    refused = outcome_line(
        catalog(),
        Outcome(
            "rejected", HOSTILE, 5, failure=Failure(ErrorCode.PROPOSAL_INVALID, {"detail": HOSTILE})
        ),
    )
    assert _is_plain(refused)
    assert "\n" not in refused
    assert "\x1b" not in refused


def test_the_command_line_stream_drops_anything_a_hand_built_line_lets_through() -> None:
    sink = io.StringIO()
    out = SafeOut(sink)
    out.write(f"one\n{HOSTILE}\n")
    out.writelines([HOSTILE, "\n"])
    out.flush()
    assert _is_plain(sink.getvalue())
    assert sink.getvalue().count("\n") == 5


@pytest.fixture
def inst(tmp_path: object, monkeypatch: pytest.MonkeyPatch) -> Install:
    return install(tmp_path, monkeypatch)  # type: ignore[arg-type]  # a Path from pytest


def test_the_queue_listing_neutralises_a_session_title(inst: Install) -> None:
    row = {
        "session_id": "s9",
        "project": str(inst.project),
        "transcript_path": "/x",
        "tool_calls": 12,
        "ended_at": "2026-12-01T10:00:00+00:00",
        "title": HOSTILE,
    }
    (inst.home / "queue.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")
    out = io.StringIO()
    assert cli.main(ROOT, ["queue"], out) == 0
    assert _is_plain(out.getvalue())
    assert len(out.getvalue().strip().splitlines()) == 1
