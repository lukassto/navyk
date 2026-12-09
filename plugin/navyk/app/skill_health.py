# SPDX-License-Identifier: MIT
"""Skills that are damaged or stuck, for the listing: what an owner has to look at."""

from datetime import datetime, timedelta

from navyk.app import fsresult, staging
from navyk.app.deps import Deps
from navyk.app.rulesets import lint_limits
from navyk.core.frontmatter import parse
from navyk.core.lint import lint_skill
from navyk.core.paths import join, project_paths
from navyk.core.result import Ok


def damaged(deps: Deps, project: str) -> tuple[tuple[str, str], ...]:
    """(skill, reason): the SKILL.md cannot be read, has no frontmatter, or fails the lint rules."""
    root = project_paths(project, deps.settings, deps.env.home()).skills
    found: list[tuple[str, str]] = []
    for name in deps.fs.list_dir(root):
        path = join(root, name, "SKILL.md")
        if name.startswith(".") or not deps.fs.is_file(path):
            continue
        text = fsresult.read(deps.fs, path)
        if not isinstance(text, Ok):
            found.append((name, "unreadable"))
        elif not parse(text.value)[0]:
            found.append((name, "no frontmatter"))
        else:
            files = deps.fs.walk_files(join(root, name))
            errors = [
                str(f)
                for f in lint_skill(
                    name, text.value, files, lint_limits(deps.settings, deps.catalog)
                )
                if f.level == "error"
            ]
            if errors:
                found.append((name, "lint: " + "; ".join(errors)))
    return tuple(found)


def stuck(deps: Deps, project: str) -> tuple[str, ...]:
    """Skills with a staged proposal that waits longer than `problems.stuck_staged_days`."""
    limit = timedelta(days=deps.settings.number("problems.stuck_staged_days"))
    names: list[str] = []
    for item in staging.pending(deps):
        try:
            waiting = deps.clock.now() - datetime.fromisoformat(str(item["staged_at"]))
        except (KeyError, ValueError):
            continue
        if item.get("project") == project and waiting > limit:
            names.append(str(item["label"]))
    return tuple(dict.fromkeys(names))
