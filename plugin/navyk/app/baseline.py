# SPDX-License-Identifier: MIT
"""The text a patch or a file write starts from, so the scan counts only what the write adds."""

from navyk.app import fsresult
from navyk.app.deps import Deps
from navyk.core.models import Proposal
from navyk.core.paths import join, project_paths, safe_relative, within
from navyk.core.result import Ok

_SKILL_DIR_ROOTS = ("references", "templates", "scripts", "evals", "assets")


def before_text(deps: Deps, project: str, p: Proposal) -> str | None:
    """The current text of the file the proposal changes, or None for any other case.

    A path the writer would refuse gives None too, so the scan stays strict and the planner
    refuses it with its own code.
    """
    if p.kind not in ("patch", "write_file"):
        return None
    skill_dir = project_paths(project, deps.settings).skill(p.skill)
    allowed = p.file == "SKILL.md" or (
        safe_relative(p.file) and p.file.split("/", maxsplit=1)[0] in _SKILL_DIR_ROOTS
    )
    target = join(skill_dir, p.file)
    if not allowed or not deps.fs.is_file(target):
        return None
    if not within(deps.fs.resolve(skill_dir), deps.fs.resolve(target)):
        return None
    text = fsresult.read(deps.fs, target)
    return text.value if isinstance(text, Ok) else None
