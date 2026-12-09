# SPDX-License-Identifier: MIT
"""The short record of one curator pass: counts, names and reason codes, written to the ledger.

`navyk log` shows it. It holds names only, never skill text.
"""

import contextlib

from navyk.app.curator import REASONS, ArchiveRun, apply_curator_drafts
from navyk.app.deps import Deps
from navyk.app.inventory import list_skills
from navyk.ports.errors import PortError

MERGED_REASON = "curator.reason_merged"


def merged_since(deps: Deps, project: str, first_id: int) -> tuple[str, ...]:
    """Skills the model pass archived: curator archives of this project from `first_id` on."""
    return tuple(
        dict.fromkeys(
            str(e.get("label"))
            for e in deps.ledger.entries()
            if int(e.get("id", 0)) >= first_id
            and e.get("action") == "archive"
            and e.get("source") == "curator"
            and e.get("project") == project
        )
    )


def record(deps: Deps, project: str, run: ArchiveRun, merged_from: int) -> None:
    """Appends the report row. A ledger that cannot be written leaves the pass without a row."""
    merged = merged_since(deps, project, merged_from)
    reasons = {
        **dict.fromkeys(run.archived, REASONS["archive"]),
        **dict.fromkeys(run.stale, REASONS["stale"]),
        **dict.fromkeys(run.review, REASONS["review"]),
        **dict.fromkeys(merged, MERGED_REASON),
    }
    entry = {
        "at": deps.now_iso(),
        "action": "curate",
        "label": "",
        "project": project,
        "source": "curator",
        "seen": run.seen,
        "archived": list(run.archived),
        "stale": list(run.stale),
        "review": list(run.review),
        "merged": list(merged),
        "kept": max(run.seen - len(run.archived) - len(merged), 0),
        "reasons": reasons,
    }
    with contextlib.suppress(PortError):
        deps.ledger.append(entry)


def apply_by_hand(deps: Deps, project: str) -> int:
    """Lets the writer decide on the curator drafts and records the pass. Returns drafts judged."""
    first = deps.ledger.next_id()
    judged = apply_curator_drafts(deps, project)
    seen = sum(1 for s in list_skills(deps, project) if not s.flat)
    record(deps, project, ArchiveRun(seen, (), (), (), ()), first)
    return judged
