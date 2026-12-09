# SPDX-License-Identifier: MIT
"""The prompts and tool limits of background passes. The wording lives in the message catalog."""

import json

from navyk.app.deps import Deps
from navyk.core.models import QueueRow
from navyk.core.paths import join

_SETTING_KEYS = (
    "policy.web_learning",
    "policy.approval",
    "policy.evals",
    "memory.enabled",
    "memory.auto_types",
    "rules.counters",
)


def settings_line(deps: Deps) -> str:
    return json.dumps({key: deps.settings.values[key] for key in _SETTING_KEYS}, sort_keys=True)


def allowed_tools(deps: Deps, drafts: str) -> list[str]:
    """Read tools, and file writes limited to the drafts folder. Only the writer changes skills."""
    return [tool.format(drafts=drafts) for tool in deps.settings.words("review.allowed_tools")]


def _common(deps: Deps, drafts: str) -> dict[str, str]:
    return {
        "marker": deps.settings.words("review.session_markers")[0],
        "plugin_root": deps.plugin_root,
        "drafts": drafts,
        "settings": settings_line(deps),
    }


def _rules(deps: Deps, key: str) -> str:
    return deps.catalog.msg(key)


def review_prompt(deps: Deps, row: QueueRow, digest_path: str, drafts: str) -> str:
    return deps.catalog.msg(
        "prompt.review",
        **_common(deps, drafts),
        rules=_rules(deps, "prompt.review_rules"),
        session=row.session_id,
        project=row.project,
        digest=digest_path,
        skill_file=join(deps.plugin_root, "skills", "skill-review", "SKILL.md"),
        agent_file=join(deps.plugin_root, "agents", "skill-reviewer.md"),
    )


def curate_prompt(deps: Deps, project: str, inventory_path: str, drafts: str) -> str:
    return deps.catalog.msg(
        "prompt.curate",
        **_common(deps, drafts),
        rules=_rules(deps, "prompt.curate_rules"),
        project=project,
        inventory=inventory_path,
        skill_file=join(deps.plugin_root, "skills", "skill-curate", "SKILL.md"),
        agent_file=join(deps.plugin_root, "agents", "skill-curator.md"),
    )
