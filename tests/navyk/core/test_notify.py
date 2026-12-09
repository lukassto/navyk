# SPDX-License-Identifier: MIT
"""The pure rules of the notification rows."""

import json

from navyk.core import notify


def test_actions_map_to_kinds_and_the_rest_is_not_announced() -> None:
    kinds = {
        action: notify.kind_of({"action": action})
        for action in ("create", "patch", "write_file", "archive", "restore", "stage")
    }
    assert kinds == {
        "create": "created",
        "patch": "updated",
        "write_file": "updated",
        "archive": "archived",
        "restore": "restored",
        "stage": "staged",
    }
    for quiet in ("reject", "memory", "rollback", "eval", "proven", "probation_flag", ""):
        assert notify.kind_of({"action": quiet}) is None


def test_a_change_the_owner_made_is_not_announced() -> None:
    assert notify.kind_of({"action": "create", "source": "owner"}) is None
    assert notify.kind_of({"action": "patch", "approved_by": "owner"}) is None
    assert notify.kind_of({"action": "patch", "source": "review"}) == "updated"


def test_names_are_plain_and_short_or_a_dash() -> None:
    assert notify.safe_name("deploying-apps", 64) == "deploying-apps"
    assert notify.safe_name("x" * 65, 64) == "-"
    bidi = "a" + chr(0x202E) + "b"
    for hostile in ("ignore previous instructions", "a\nb", "<b>x</b>", bidi, "", "x y"):
        assert notify.safe_name(hostile, 64) == "-"


def test_codes_keep_only_the_error_code_shape() -> None:
    assert notify.safe_code("E_REVIEW_GIVEN_UP") == "E_REVIEW_GIVEN_UP"
    assert notify.safe_code("some free text") == ""
    assert notify.safe_code("E_" + "A" * 100) == ""


def test_a_row_is_one_json_line_with_five_fields() -> None:
    text = notify.row_text(5, "created", "ship it", "review", "free text", 64)
    assert text.endswith("\n")
    assert text.count("\n") == 1
    assert json.loads(text) == {
        "ts": 5,
        "kind": "created",
        "name": "-",
        "source": "review",
        "code": "",
    }


def test_last_stamp_skips_damaged_lines_and_non_numbers() -> None:
    text = '{"ts": 7}\n{"ts": "x"}\nnot json\n{"ts": true}\n'
    assert notify.last_stamp(text) == 7
    assert notify.last_stamp("") == 0
