# 0042: Installs of the project's own dependencies are a mild source

Status: Accepted

## Context

`taint.fetch_commands` counted every `npm install`, `pnpm add`, `pip install` or `uv add` as outside content. An ordinary session that added a dependency was therefore tainted. A tainted session needs a tool call as evidence, may carry no URL or command, and marks the skill as tainted. A test of 0.3.1 showed this on the flagship case: the owner says "use pnpm, not npm" after Claude ran `npm install`, and the lesson came out of a tainted session.

## Decision

A new list `taint.mild_commands` holds installs of the project's own dependencies: `pip install`, `uv add` and `uv sync`, `npm`, `pnpm`, `yarn` and `bun` with `install`, `add`, `ci` and `update`, `cargo add`, `go get`. A call that matches one is a mild source, recorded as `local:install` ([ADR 0037](0037-learning-is-automatic-by-default-and-taint-has-two-tiers.md)). It does not taint the session.

Strict stays strict:

- `curl`, `wget`, `git clone` and the other commands in `taint.fetch_commands`, `gh`, `glab`, `ssh` and the rest.
- Runs from a registry: `npx`, `uvx`, `pnpx`, `bunx`, `dlx`, `exec`, `create`, `pipx run`, `uv tool run`.
- Global installs, `pipx install`, `uv tool install`, `cargo install`, `go install`, and system packages (`brew`, `apt`, `gem`).
- An install whose command names a URL or a git address (`://`, `git+`, `git@`, `github:`), because it fetches from wherever the command says. This check is code, not configuration.
- A command that matches a strict pattern as well, or reads a file outside the project and the local scope. The strict source wins.

The pattern for Python HTTP calls now matches `import requests`, `requests.get` and the like, and no longer the bare word, so `pip install requests` is a plain install.

## Consequences

- The trade-off is stated in [what we do not stop](../explanation/what-we-do-not-stop.md): install output can carry text an attacker wrote, such as a package's post-install message, but the model rarely reads it as instructions, and package scripts are run by the package manager, never by navyk. A planted instruction in install output is caught only by the owner-quote rule and the scan.
- An owner who wants the old behaviour sets `taint.mild_commands = []`. A config that overrides `taint.fetch_commands` as a whole keeps its own list and gets the mild tier from the new default list.
- `navyk explain` and `navyk log` show `local:install` in the count of local sources.
