# 0011: Staged approval

Status: Accepted, amended by [ADR 0037](0037-learning-is-automatic-by-default-and-taint-has-two-tiers.md)

## Context

Some changes should not be applied unattended: those that came from a tainted session, those with injection phrasing, and, for a careful owner, all of them. The owner needs to see exactly what would be written before it is.

## Decision

- Setting `policy.approval` is `off` (default), `tainted` or `on`. With `on`, every proposal that passes the checks waits in `<navyk home>/staged/<id>/` with its proposal and a unified diff. With `tainted`, proposals from a tainted session wait. Proposals flagged by the injection scan wait whatever the setting. Before ADR 0037 a tainted proposal always waited and `off` only applied clean ones.
- `navyk staged` lists the items, `navyk approve <id> --show` shows the diff, `navyk approve <id>` applies it and `navyk reject <id>` closes it. The `/navyk:approve` skill walks the owner through this and applies only on a clear yes.
- Staged items are never applied by a background pass. Applying runs the safety steps again: hidden characters are refused, and the plan is made again against the files as they are now, so a skill that changed since staging makes the item stale (`E_STAGE_STALE`).
- The id is a hash of the project and the proposal, so the same proposal staged twice is one item. Closed items stay on disk with their status and are never overwritten: staging a proposal the owner rejected is refused with `E_STAGE_REJECTED` and lands in the ledger as a rejection, so the owner's no is remembered. A proposal that was applied is refused with `E_STAGE_CLOSED`. To allow either again, the owner deletes the folder of the item.
- An id is eight lowercase hex digits. An item file that is not valid JSON, or lacks a field, is treated as not there: `navyk staged` and the session notice skip it and `approve` answers `E_STAGE_NOT_FOUND`, so one damaged file never stops a command or the SessionStart hook.
- `approve` claims the item first by renaming `item.json` to `item.json.claimed`. Of two simultaneous approvals only one can rename, so a proposal is applied once. A failed approval renames the file back, and an applied one writes the closed `item.json` and removes the claim.
- The session notice names how many items wait.

## Consequences

- With `approval = "off"`, a clean session changes skills without a prompt, as before, and the ledger and snapshots make every change reversible ([ADR 0012](0012-rollback.md)).
- Approval is a second gate, not a replacement: evidence, scan, risk and lint run before staging.
