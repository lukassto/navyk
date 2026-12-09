# SPDX-License-Identifier: MIT
"""Where the drafts are, for `navyk setup` and `navyk doctor`."""

from navyk.app.deps import Deps
from navyk.core.codes import ErrorCode
from navyk.core.paths import has_component
from navyk.core.result import err


def lines(deps: Deps) -> list[str]:
    """The drafts folder in use, as a failure when below `.claude`, plus a state folder warning.

    The state files work below `.claude`, so that warning never fails anything.
    """
    folder = deps.settings.string("paths.claude_folder")
    msg = deps.catalog.msg
    drafts = deps.paths.drafts
    if has_component(drafts, folder):
        return [
            deps.catalog.describe(
                err(ErrorCode.DRAFTS_IN_CLAUDE, path=drafts, folder=folder).failure
            )
        ]
    found = [msg("doctor.drafts", path=drafts)]
    if has_component(deps.paths.home, folder):
        found.append(
            msg("doctor.home_in_claude", path=deps.paths.home, folder=folder, drafts=drafts)
        )
    return found
