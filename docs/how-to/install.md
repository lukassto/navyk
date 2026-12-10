# Install navyk

navyk is a Claude Code plugin. The plugin comes from the public GitHub repository through the Claude Code marketplace, and nothing is published to a package index.

## What do you need?

- Claude Code with plugin support.
- Python 3.12 or newer as `python3`. The plugin has no other dependency.
- macOS or Linux. The hooks call `python3`, and Windows is not supported.
- Network access to GitHub, or a local clone of the repository.

To remove navyk again, see [uninstall navyk](uninstall.md).

## What happens on an older Python?

The hooks call `python3 -I`. macOS ships `/usr/bin/python3` as 3.9, and the plugin does not import on anything below 3.12. Every entry script starts with a small guard that checks the version first. On an older interpreter it writes one line to stderr. The hook scripts exit with status 0, so a hook never breaks a session. `navyk_cli.py` and `review.py` exit with status 1, so a script or an agent that runs them sees the failure:

```text
navyk needs Python 3.12 or newer (found 3.9). Install it and make python3 point to it, see the install guide.
```

To fix it, install Python 3.12 or newer, for example with `brew install python` on macOS, `uv python install 3.12` or the packages of your Linux distribution, and make `python3` resolve to it on the `PATH` that Claude Code sees. `navyk doctor` prints the Python version it runs on and warns when it is below the floor. The floor is the one line in `plugin/python-floor.txt`. See [why](../explanation/design-choices.md#python-312-is-the-floor-and-old-interpreters-get-a-clear-message).

## Install from the marketplace

```sh
claude plugin marketplace add lukassto/navyk
claude plugin install navyk@navyk
```

The first command adds the marketplace `navyk` defined by `.claude-plugin/marketplace.json`, and the second installs its one plugin.

## Install from a local clone

```sh
git clone git@github.com:lukassto/navyk.git
claude plugin marketplace add ./navyk
claude plugin install navyk@navyk
```

## What about the coloured line and the chime?

They come with the plugin. When you installed the separate `navyk-party` plugin before, uninstall it, because it is no longer in the marketplace: `claude plugin uninstall navyk-party@navyk`. What the line and the chime show, and how to switch them off, is in [see what navyk did](see-what-navyk-did.md#what-do-i-see-and-hear-in-the-session).

## Check the installation

Run `/navyk:setup` once. It creates a commented config file and prints the state with `navyk doctor`. See [configure navyk](configure.md).

## How do I get an owner code?

Deciding commands such as `approve` and `rollback` need one. See [the owner code](owner-code.md) for how to get it in a terminal and in VS Code.

## How do I protect the owner code?

Add a deny rule for the owner code file to your Claude Code settings, so the agent's file tools cannot read or change the hashed owner codes. `navyk setup` prints it for your folder:

```json
{"permissions": {"deny": ["Read(~/.claude/navyk/owner-codes.json)", "Edit(~/.claude/navyk/owner-codes.json)"]}}
```

Name only that file. Do not deny the whole navyk folder with a `/**` rule: the background reviewer runs as `claude -p` under your user settings and reads its digest from the `digests` folder there, so a rule on the folder makes its read fail with "blocked by your permission settings" and every review fails. In a real probe the file rule refused the codes file while a digest in a sibling folder stayed readable.

This is not full protection. A Bash command can still read the file, because Claude Code applies these rules to its file tools, not to a script or shell command that opens the file itself, so this is a barrier and not a wall. See [what we do not stop](../explanation/what-we-do-not-stop.md#a-tainted-agent-that-gets-the-owner-code).

## Work on navyk itself

```sh
uv sync
uv run poe check
```

See [CONTRIBUTING.md](../../CONTRIBUTING.md) for the branch and pull request flow.
