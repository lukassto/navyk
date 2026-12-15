# What the owner code is

The owner code is a one-time code that proves a person, not the agent, is deciding. Commands that approve, reject or undo something need it as `--code <code>`. The list is in the [command line reference](cli-reference.md#which-commands-need-the-owner-code).

## How do I get one?

- In a terminal session, the message at the start of a session shows a code. A new session or `/clear` shows a new one.
- In VS Code the message at the start is not shown in the panel. Open a terminal (Terminal, New Terminal) and run `navyk code`.
- In any terminal, `navyk code` prints a fresh code. It prints one only when standard input and standard output are a terminal, so the Bash tool of the agent gets `E_CODE_NO_TERMINAL` instead.

Then run the deciding command in your own terminal, not through the agent and not after `!`, so the code stays out of the conversation:

```sh
navyk approve 151d50e8 --code <code>
```

## How long does it last?

A code is valid for `approval.code_minutes` (60 by default). Up to `approval.codes_max` (10) codes are valid at once, one per recent session, and the oldest are dropped. Only a hash is stored, in `owner-codes.json` in the navyk home. Every session start issues a code, also a headless `claude -p` run, so `navyk doctor` can report valid codes that you never asked for. `navyk code` gives you one of your own.

## Why does the agent never see it?

The code is shown through a channel that reaches you and not the model, and `navyk code` refuses a shell without a terminal. So a session that read a web page cannot approve its own proposal. This is a check of the environment, not a proof: a program that opens a pseudo terminal passes it. [What we do not stop](../explanation/what-we-do-not-stop.md) says so, and the deny rule on the codes file in [install navyk](install.md#how-do-i-protect-the-owner-code) keeps the agent's file tools away from the stored hashes. The reasons are in [design choices](../explanation/design-choices.md#deciding-commands-need-an-owner-code).

## What if I get `E_OWNER_REQUIRED`?

The code is missing, wrong or expired. Run `navyk code` again and repeat the command with the new code.

## Can I switch it off?

Set `approval.require_owner = false`. Then no command needs a code, and an agent session that can run navyk can approve its own proposals. The default stays on.
