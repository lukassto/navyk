# 0023: A link inside a skill cannot lead a write out of it

Status: Accepted

## Context

The skill folder itself was already resolved and checked against the skills folder. A support folder or a file inside it was only checked as text (`safe_relative`, `within`). A link such as `references` pointing to a folder outside the project passed that check, and the write followed the link.

## Decision

- `_target_file` in `app/skill_plan.py` resolves the target through the file system port and requires it to lie below the resolved skill folder. A patch or a support file write whose target leaves the folder fails with `E_SKILL_PATH`. No new code is needed.
- A link that stays inside the skill folder is allowed.
- The adapter does not know the skills folder, so it cannot enforce this. It only makes sure that a write replaces a link and never writes through it ([ADR 0020](0020-atomic-writes-and-an-exclusive-lock.md)).

## Consequences

- Tests: `tests/navyk/app/test_symlink_boundary.py` on a real folder, and a fake-based case in `test_skill_plan.py`. Property tests cover the text rules.
- Restore and rollback write files that come from navyk's own snapshots below a skill folder that was checked. They do not resolve each file again. This is a small residual, listed in [ADR 0024](0024-hardening-round-1.md).
- A person who swaps a folder for a link between the check and the write can still win a race. That needs local access to the project, which is outside the threat model.
