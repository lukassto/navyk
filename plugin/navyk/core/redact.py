# SPDX-License-Identifier: MIT
"""Takes obvious secrets out of text before it is stored. A net, not a guarantee."""

import re
from collections.abc import Sequence
from dataclasses import dataclass

from navyk.core.codes import ErrorCode
from navyk.core.result import Ok, Result, err


@dataclass(frozen=True)
class Redactor:
    patterns: tuple[re.Pattern[str], ...]
    mark: str

    def apply(self, text: str) -> str:
        for pattern in self.patterns:
            text = pattern.sub(self.mark, text)
        return text


def compile_redactor(sources: Sequence[str], mark: str) -> Result[Redactor]:
    compiled: list[re.Pattern[str]] = []
    for source in sources:
        try:
            compiled.append(re.compile(source, re.IGNORECASE | re.DOTALL))
        except re.error as error:
            return err(ErrorCode.CONFIG_INVALID, detail=f"recall pattern {source!r}: {error}")
    return Ok(Redactor(tuple(compiled), mark))
