# Approve a proposal

Proposals wait in the staging area in three cases: `policy.approval` is `on`, `policy.approval` is `tainted` and the session that produced them read outside content, or the text contains injection phrasing. With the default `off` nothing waits except text with injection phrasing, and `navyk log` and `navyk rollback` are how you review what was written. See [staged approval](../adr/0011-staged-approval.md) and [ADR 0037](../adr/0037-learning-is-automatic-by-default-and-taint-has-two-tiers.md).

## How do I see what waits?

The notice at session start says how many proposals wait. In Claude Code run `/navyk:approve`, which lists them, shows each diff and applies on your yes. From a shell:

```sh
python3 -I <plugin>/bin/navyk_cli.py staged
python3 -I <plugin>/bin/navyk_cli.py approve <id> --show
```

## How do I apply or drop one?

```sh
python3 -I <plugin>/bin/navyk_cli.py approve <id> --code <code>
python3 -I <plugin>/bin/navyk_cli.py reject <id> --code <code>
```

The code is the owner code from the message at the start of a session, and it is valid for `approval.code_minutes` (60 by default). Run the command in your own terminal, not through the agent and not after `!`, so the code stays out of the conversation. A new session or `/clear` shows a new code. Without it you get `E_OWNER_REQUIRED`, and the model never has it, so a tainted session cannot approve its own proposal ([ADR 0033](../adr/0033-owner-code-for-deciding-commands.md)). `staged` and `approve <id> --show` need no code.

Applying takes a snapshot, writes, and adds a ledger entry that names the staged item. Hidden characters are refused again at this point. If the skill changed since the proposal was staged, you get `E_STAGE_STALE` and nothing is written: reject the item and let a later review propose again. A proposal you rejected is not staged again: the writer refuses it with `E_STAGE_REJECTED`. To allow it, delete the folder of the item under `staged/` in the navyk home.

## What should I look for in a tainted proposal?

Read it as if a stranger wrote it. The session read a web page, an MCP result or a downloaded file, and the proposal may reflect what that text wanted. Check that every instruction is something you would have written yourself, and that it does not widen what the agent may do.

A change from a tainted session that was applied automatically shows in `navyk log` and in the session notice with the note that `navyk rollback <id>` undoes it. To undo an applied change, see [roll back a change](rollback.md).
