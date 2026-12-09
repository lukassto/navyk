# 0013: A setup command and a doctor command

Status: Accepted

## Context

The defaults are safe, but an owner should be able to see what can be changed, and to see what navyk has been doing, without reading code.

## Decision

- `navyk setup` (and `/navyk:setup`) writes `~/.claude/navyk/config.toml` with every setting of `defaults.toml` commented out, and explains the main switches. It never overwrites an existing file. `NAVYK_HOME` relocates the folder.
- A user config may only contain keys that exist in `defaults.toml`, with the type of the default and, for fixed sets, an allowed value. An unknown key or a wrong value invalidates the file with `E_CONFIG_INVALID`, so a typo cannot silently switch a guard off.
- `navyk doctor` prints plain text: version, the Python version and a warning below the floor, state folder, whether the config is valid, whether the review is on and `claude` is found, queue length, last review, staged items and ledger size. With an invalid config it prints the error and exits with a failure.

## Consequences

- The documented defaults are the only defaults. `docs/reference/config.md` is generated from the same file, with a drift check in `poe check`.
