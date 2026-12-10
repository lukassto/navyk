# SPDX-License-Identifier: MIT
"""The navyk-made skills of a project as one short line for the session start.

Skill text is data. Hidden characters and line breaks are folded away, a description with
injection phrasing is dropped to its name, and the whole line is capped by count and characters.
"""

from navyk.app.deps import Deps
from navyk.app.inventory import list_skills
from navyk.app.rulesets import judge_rules
from navyk.core.curate import ORIGIN
from navyk.core.result import Ok
from navyk.core.scan import fold, scan_text

_ELLIPSIS = "..."


def _one_line(text: str, limit: int) -> str:
    """Folds invisible characters to spaces, joins lines, and cuts to the limit."""
    plain = " ".join(fold(text, " ").split())
    if len(plain) <= limit:
        return plain
    room = plain[: max(0, limit - len(_ELLIPSIS))]
    if plain[len(room) : len(room) + 1].strip() and " " in room:
        room = room.rsplit(" ", 1)[0]  # the cut fell inside a word: end at the word before
    return room.rstrip(" .,;:") + _ELLIPSIS


def skills_line(deps: Deps, project: str) -> str:
    """Empty when the project has no navyk-made skill."""
    s = deps.settings
    rules = judge_rules(s)
    patterns = rules.value.patterns if isinstance(rules, Ok) else ()
    made = sorted(
        (k for k in list_skills(deps, project) if k.origin == ORIGIN and not k.flat),
        key=lambda k: k.name,
    )
    items: list[str] = []
    for skill in made[: s.number("context.skills_max")]:
        description = _one_line(skill.description, s.number("context.description_chars"))
        if description and not scan_text([skill.description], patterns).clean:
            description = ""
        items.append(f"{skill.name}: {description}" if description else skill.name)
    if not items:
        return ""
    joined = _one_line("; ".join(items), s.number("context.skills_chars"))
    return deps.catalog.msg("rule.skills", skills=joined)
