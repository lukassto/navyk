# SPDX-License-Identifier: MIT
"""The message catalog: every user-visible string, keyed, with `{placeholders}`."""

from collections.abc import Mapping
from dataclasses import dataclass

from navyk.core.owner_commands import command_list
from navyk.core.result import Failure


class _Lenient(dict[str, object]):
    """Parameters for a message: a missing one shows as `?` instead of failing an error report."""

    def __missing__(self, key: str) -> str:
        return "?"


def _filled(text: str, params: Mapping[str, object]) -> dict[str, object]:
    """The parameters plus `commands` (the owner-only list) for a text that has the placeholder."""
    return {"commands": command_list(), **params} if "{commands}" in text else dict(params)


@dataclass(frozen=True)
class Catalog:
    data: Mapping[str, object]

    def msg(self, key: str, **params: object) -> str:
        node: object = self.data
        for part in key.split("."):
            if not isinstance(node, Mapping) or part not in node:
                raise KeyError(key)
            node = node[part]
        if not isinstance(node, str):
            raise TypeError(key)
        if params or "{commands}" in node:
            return node.format(**_filled(node, params))
        return node

    def message(self, code: str, params: Mapping[str, object]) -> str:
        """The message of an error code alone, without the hint."""
        text = self.msg(f"errors.{code}.message")
        return text.format_map(_Lenient(_filled(text, params)))

    def hint(self, code: str, params: Mapping[str, object] | None = None) -> str:
        text = self.msg(f"errors.{code}.hint")
        return text.format_map(_Lenient(_filled(text, params or {})))

    def describe(self, failure: Failure) -> str:
        """One line with the code, the message and the fix hint."""
        message = self.message(failure.code, failure.params)
        hint = self.hint(failure.code, failure.params)
        return f"{failure.code}: {message} {hint}"
