# SPDX-License-Identifier: MIT
"""Result values for expected failures. Exceptions stay reserved for bugs."""

from collections.abc import Mapping
from dataclasses import dataclass, field

from navyk.core.codes import ErrorCode


@dataclass(frozen=True, slots=True)
class Failure:
    code: ErrorCode
    params: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Ok[T]:
    value: T


@dataclass(frozen=True, slots=True)
class Err:
    failure: Failure


type Result[T] = Ok[T] | Err


def err(code: ErrorCode, **params: object) -> Err:
    """Builds a failure. Params are stringified so a message can fill its placeholders."""
    return Err(Failure(code, {key: str(value) for key, value in params.items()}))
