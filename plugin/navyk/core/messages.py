# SPDX-License-Identifier: MIT
"""The message catalog: every user-visible string, keyed, with `{placeholders}`."""

from collections.abc import Mapping
from dataclasses import dataclass

from navyk.core.result import Failure


class _Lenient(dict[str, object]):
    """Parameters for a message: a missing one shows as `?` instead of failing an error report."""

    def __missing__(self, key: str) -> str:
        return "?"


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
        return node.format(**params) if params else node

    def message(self, code: str, params: Mapping[str, object]) -> str:
        """The message of an error code alone, without the hint."""
        return self.msg(f"errors.{code}.message").format_map(_Lenient(params))

    def hint(self, code: str, params: Mapping[str, object] | None = None) -> str:
        return self.msg(f"errors.{code}.hint").format_map(_Lenient(params or {}))

    def describe(self, failure: Failure) -> str:
        """One line with the code, the message and the fix hint."""
        base = f"errors.{failure.code}"
        params = _Lenient(failure.params)
        message = self.msg(f"{base}.message").format_map(params)
        hint = self.msg(f"{base}.hint").format_map(params)
        return f"{failure.code}: {message} {hint}"
