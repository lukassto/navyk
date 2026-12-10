# SPDX-License-Identifier: MIT
"""The session start notice names only changes that still stand."""

from navyk.app import notice
from tests.fakes.scenes import SKILLS
from tests.fakes.world import PROJECT, make_world

NO_OWNER = "[approval]\nrequire_owner = false\n"
START = {"source": "startup", "cwd": PROJECT}
BASE = {"project": PROJECT, "source": "review", "at": "2026-12-08T10:00:00+00:00"}


def test_a_skill_rolled_back_since_is_not_named() -> None:
    w = make_world(NO_OWNER)
    for name in ("kept", "undone"):
        w.fs.write_text(f"{SKILLS}/{name}/SKILL.md", "x")  # the rolled back one may still exist
    w.ledger.append({**BASE, "action": "create", "label": "kept"})
    undone = w.ledger.append({**BASE, "action": "create", "label": "undone"})
    w.ledger.append({**BASE, "action": "rollback", "rollback_of": undone, "source": "owner"})
    message = str(notice.session_start(w.deps, START)["systemMessage"])
    assert "created kept" in message
    assert "undone" not in message


def test_a_skill_that_no_longer_exists_is_not_named_as_created_or_updated() -> None:
    w = make_world(NO_OWNER)
    w.fs.write_text(f"{SKILLS}/here/SKILL.md", "x")
    w.ledger.append({**BASE, "action": "create", "label": "here"})
    w.ledger.append({**BASE, "action": "create", "label": "gone"})
    w.ledger.append({**BASE, "action": "patch", "label": "also-gone"})
    w.ledger.append({**BASE, "action": "archive", "label": "gone"})  # the archive stays announced
    message = str(notice.session_start(w.deps, START)["systemMessage"])
    assert "created here" in message
    assert "created gone" not in message
    assert "also-gone" not in message
    assert "archived (unused) gone" in message
