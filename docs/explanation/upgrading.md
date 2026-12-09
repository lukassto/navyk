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

## What changed for approval and taint

`policy.approval = "off"` used to apply proposals from clean sessions and stage every proposal from a tainted session. It now stages nothing: learning is automatic, also from a session that used outside content. No key was renamed, so a config with `approval = "off"` stays valid and now means automatic. To keep the old behaviour, set `approval = "tainted"`. `"on"` is unchanged. Automatic changes from tainted sessions keep every other guard, are marked `tainted` and are undone with `navyk rollback <id>`. `navyk doctor` prints the mode and counts such changes of the last seven days.

Reading a local file outside the project but inside the parent folder no longer taints a session. It is recorded as `local:<kind>`. Set `taint.local_scope = "project"` for the old rule. See [why](design-choices.md#taint-has-two-tiers).

## What changed for the party mod

The coloured line and the chime are now part of the `navyk` plugin, and the separate plugin `navyk-party` is gone from the marketplace. If you installed it, uninstall it, or you get every line and chime twice: `claude plugin uninstall navyk-party@navyk`. The mod is on by default after the update. To switch it off, set the plugin option `party` to off, see [see what navyk did](../how-to/see-what-navyk-did.md#what-do-i-see-and-hear-in-the-session). See [why](design-choices.md#the-mod-ships-inside-the-main-plugin).

## What happens to my skills and the ledger?

Nothing. Skills navyk wrote stay as they are, the ledger is only appended to, and snapshots stay until `snapshots.keep` prunes the oldest. Snapshots are plain `tar.gz` files. The drafts folder lives outside the navyk home, and the cleanup removes an old `drafts/` folder inside it.

## How do I go back?

Install the earlier version of the plugin and keep the state. If the new version added a config key that the old one does not know, remove it first, or the old version refuses the file. See [update navyk](../how-to/update.md#roll-back-the-plugin).
