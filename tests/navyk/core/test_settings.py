# SPDX-License-Identifier: MIT
import pytest

from navyk.core.codes import ErrorCode
from navyk.core.result import Err, Ok
from navyk.core.settings import flatten, merge_settings
from tests.fakes.world import PLUGIN, load_settings

DEFAULTS = (PLUGIN / "navyk/config/defaults.toml").read_text(encoding="utf-8")


def test_defaults_load_and_typed_getters_work() -> None:
    s = load_settings()
    assert s.flag("review.enabled") is True
    assert s.number("review.min_tool_calls") == 10
    assert s.ratio("memory.similarity") == 0.6
    assert s.ratio("review.min_tool_calls") == 10.0
    assert s.string("policy.approval") == "off"
    assert "WebFetch" in s.words("taint.tools")


def test_user_values_override_single_keys() -> None:
    s = load_settings("[review]\nmin_tool_calls = 3\n")
    assert s.number("review.min_tool_calls") == 3
    assert s.number("review.max_turns") == 40


@pytest.mark.parametrize(
    "user",
    [
        "[review]\nnope = 1\n",
        "[review]\nmin_tool_calls = 'many'\n",
        "[review]\nenabled = 1\n",
        "[policy]\napproval = 'sometimes'\n",
        "[review\n",
    ],
)
def test_bad_user_config_is_refused(user: str) -> None:
    result = merge_settings(DEFAULTS, user)
    assert isinstance(result, Err)
    assert result.failure.code is ErrorCode.CONFIG_INVALID


def test_bad_defaults_are_refused() -> None:
    assert isinstance(merge_settings("[x", None), Err)


def test_flatten_dots_nested_tables() -> None:
    assert flatten({"a": {"b": 1, "c": {"d": 2}}, "e": 3}) == {"a.b": 1, "a.c.d": 2, "e": 3}


def test_getters_reject_the_wrong_type() -> None:
    s = load_settings()
    for getter, key in (
        (s.flag, "review.model"),
        (s.number, "review.enabled"),
        (s.ratio, "review.enabled"),
        (s.string, "review.enabled"),
        (s.words, "review.model"),
    ):
        with pytest.raises(TypeError):
            getter(key)


def test_an_integer_may_replace_a_float() -> None:
    result = merge_settings(DEFAULTS, "[memory]\nsimilarity = 1\n")
    assert isinstance(result, Ok)
