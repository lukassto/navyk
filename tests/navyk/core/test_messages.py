# SPDX-License-Identifier: MIT
import tomllib

import pytest

from navyk.core.codes import ErrorCode
from navyk.core.messages import Catalog
from navyk.core.result import Failure, err
from tests.fakes.world import PLUGIN, catalog


def test_message_fills_placeholders() -> None:
    assert catalog().msg("cli.queue_row", id="s1", calls=12, title="t") == "s1  12 tool calls  t"


def test_a_message_without_parameters_is_returned_as_it_is() -> None:
    assert catalog().msg("doctor.on") == "on"


def test_unknown_keys_are_bugs() -> None:
    with pytest.raises(KeyError):
        catalog().msg("nope.missing")
    with pytest.raises(TypeError):
        catalog().msg("errors")


def test_every_error_code_has_a_message_and_a_hint() -> None:
    c = catalog()
    for code in ErrorCode:
        assert c.msg(f"errors.{code}.message")
        assert c.msg(f"errors.{code}.hint")


def test_the_catalog_has_no_errors_without_a_code() -> None:
    table = tomllib.loads((PLUGIN / "navyk/messages/en.toml").read_text(encoding="utf-8"))["errors"]
    assert set(table) == {str(code) for code in ErrorCode}


def test_describe_is_lenient_about_missing_parameters() -> None:
    line = catalog().describe(Failure(ErrorCode.SKILL_NAME))
    assert line.startswith("E_SKILL_NAME: The skill name ? is not valid.")


def test_describe_uses_parameters() -> None:
    failure = err(ErrorCode.PATCH_AMBIGUOUS, count=3).failure
    assert "3 times" in catalog().describe(failure)


def test_a_catalog_can_be_built_from_a_dict() -> None:
    assert Catalog({"a": {"b": "x {n}"}}).msg("a.b", n=1) == "x 1"
