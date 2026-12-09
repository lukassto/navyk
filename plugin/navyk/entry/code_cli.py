# SPDX-License-Identifier: MIT
"""`navyk code`: a fresh owner code, printed only when a person types in a terminal."""

import argparse
from typing import TextIO

from navyk.app import owner
from navyk.app.deps import Deps
from navyk.core.codes import ErrorCode
from navyk.core.result import Err, Ok, Result, err


def run(deps: Deps, _args: argparse.Namespace, out: TextIO) -> Result[None]:
    """Refuses without a terminal: the shell of the agent has none, so it cannot read the code.

    This is a check of the environment, not a proof: a program that opens a pseudo terminal
    passes it, see docs/explanation/what-we-do-not-stop.md.
    """
    if not deps.env.is_terminal():
        return err(ErrorCode.CODE_NO_TERMINAL)
    code = owner.issue(deps)
    if isinstance(code, Err):
        return code
    if code.value is None:
        out.write(deps.catalog.msg("cli.code_off") + "\n")
        return Ok(None)
    minutes = deps.settings.number("approval.code_minutes")
    out.write(deps.catalog.msg("cli.code", code=code.value, minutes=minutes) + "\n")
    return Ok(None)
