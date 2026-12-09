# Approve a proposal

Proposals wait in the staging area in three cases: `policy.approval` is `on`, `policy.approval` is `tainted` and the session that produced them read outside content, or the text contains injection phrasing. With the default `off` nothing waits except text with injection phrasing, and every other guard stays on. `navyk log` and `navyk rollback` are how you review what was written. See [staged approval](../explanation/design-choices.md#staged-approval) and [taint tiers](../explanation/design-choices.md#taint-has-two-tiers).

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

The code is an owner code, and it is valid for `approval.code_minutes` (60 by default). Get one by running `navyk code` in your own terminal. In VS Code that means opening a terminal (Terminal, New Terminal) and running `python3 -I <plugin>/bin/navyk_cli.py code`, because the message at the start of a session is not shown in the VS Code panel. In a terminal session that message shows a code too, and a new session or `/clear` shows a new one. Every session start issues a code, also a headless `claude -p` run, so `navyk doctor` can report valid codes that you never asked for. It words this as codes issued by session starts, and `navyk code` in a terminal gives you one of your own. `navyk code` prints a code only when both standard input and standard output are a terminal, so the Bash tool of the agent gets `E_CODE_NO_TERMINAL` instead. It is a check of the environment, not a proof, see [what we do not stop](../explanation/what-we-do-not-stop.md). Run the deciding command in your own terminal too, not through the agent and not after `!`, so the code stays out of the conversation. Without it you get `E_OWNER_REQUIRED`, and the model never has it, so a tainted session cannot approve its own proposal ([why](../explanation/design-choices.md#deciding-commands-need-an-owner-code)). Every deciding command needs the code: `approve`, `reject`, `rollback`, `restore`, `retry`, `requeue`, `apply`, `apply-curator` (without `--dry-run`), `adopt`, `unadopt` and `learn-apply`. `staged` and `approve <id> --show` need none.

Applying takes a snapshot, writes, and adds a ledger entry that names the staged item. Hidden characters are refused again at this point. If the skill changed since the proposal was staged, you get `E_STAGE_STALE` and nothing is written: reject the item and let a later review propose again. A proposal you rejected is not staged again: the writer refuses it with `E_STAGE_REJECTED`. To allow it, delete the folder of the item under `staged/` in the navyk home.

## What should I look for in a tainted proposal?

Read it as if a stranger wrote it. The session read a web page, an MCP result or a downloaded file, and the proposal may reflect what that text wanted. Check that every instruction is something you would have written yourself, and that it does not widen what the agent may do.

A change from a tainted session that was applied automatically shows in `navyk log` and in the session notice with the note that `navyk rollback <id>` undoes it. To undo an applied change, see [roll back a change](rollback.md).
