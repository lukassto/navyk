# Upgrading

How navyk updates, what a new version can change and why nothing happens by itself. The steps are in [update navyk](../how-to/update.md), and [roll back a change](../how-to/rollback.md) covers undoing a skill change.

## Two separate things change

The **plugin** is the folder that Claude Code installed, with a version. The **state** is what navyk keeps: your config, the ledger, snapshots, the queue and the staged proposals under `~/.claude/navyk/` (or `$NAVYK_HOME`), and the skills and memory facts in your projects. An update replaces the plugin. It does not touch the state.

## How does an update arrive?

Through the marketplace, when you ask for it. navyk never replaces itself, has no start-up version check and sends no data about your version. The plugin code and its skills, agents and hooks come as one folder, so they always match.

## What can a new version change?

- **Config keys.** A key can be renamed, added or removed. A key that no longer exists makes the config file invalid, and navyk then refuses the whole file with `E_CONFIG_INVALID` instead of ignoring the key, so a typo cannot switch a guard off unseen. `navyk doctor` names the key. The release notes list changed keys, see [update navyk](../how-to/update.md).
- **Checks.** A new scan phrase or a stricter rule can refuse a draft that an older version applied. A refusal is recorded in the ledger like any other.
- **Messages and error codes.** Codes are stable names, and the [error codes reference](../reference/error-codes.md) is generated from the catalog of the installed version.

Before 1.0 a minor version can include a breaking change, marked with `!` in the commit and listed in the changelog.

## What happens to my skills and the ledger?

Nothing. Skills navyk wrote stay as they are, the ledger is only appended to, and snapshots stay until `snapshots.keep` prunes the oldest. Snapshots are plain `tar.gz` files.

## How do I go back?

Install the earlier version of the plugin and keep the state. If the new version added a config key that the old one does not know, remove it first, or the old version refuses the file. See [update navyk](../how-to/update.md#roll-back-the-plugin).
