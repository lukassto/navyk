# Update navyk

navyk never updates itself. You update the plugin through the marketplace, read what changed and check the result. Why: [upgrading](../explanation/upgrading.md).

## Update the plugin

```sh
claude plugin marketplace update navyk
claude plugin update navyk@navyk
```

The first command refreshes the marketplace `navyk` from its source, and the second updates the plugin. Claude Code asks for a restart to apply the update. If you installed from a local clone, pull the clone first.

## Read what changed

The release notes are the changelog that release-please writes in `CHANGELOG.md` and on the GitHub release. They list features, fixes and breaking changes, and a breaking change is marked. Look for config keys that were renamed or removed: a config file with an unknown key is refused as a whole. A key can also keep its name and change its meaning, as `policy.approval = "off"` did, see [upgrading](../explanation/upgrading.md#what-changed-for-approval-and-taint).

## Check afterwards

In a new session run `/navyk:setup`, which prints `navyk doctor`, or run `doctor` from a shell:

```sh
navyk doctor
```

`navyk` stands for `python3 -I <plugin>/bin/navyk_cli.py`, see the [command line reference](cli-reference.md#what-does-navyk-command-mean).

The first line is the version. The line `config:` says `valid` or `not valid`. If the config is not valid, `doctor` names the key, see [configure navyk](configure.md#what-happens-with-a-wrong-key). The skills navyk wrote, the ledger and the snapshots are not touched by an update.

## Roll back the plugin

Your state lives in `~/.claude/navyk/`, outside the plugin folder, so you can swap the plugin and keep it.

1. Clone the repository and check out the tag of the version you want, for example `git checkout v0.3.1`.
2. Remove the marketplace and the plugin: `claude plugin marketplace remove navyk`.
3. Add the clone and install it as in [install navyk](install.md#install-from-a-local-clone).
4. If the newer version added a config key that the older one does not know, remove it from `config.toml`.

To undo a change that navyk made to a skill, which is a different thing, see [roll back a change](rollback.md).

## Notes

- An agent may run `navyk doctor`. It does not update the plugin, and it does not change the plugin files, see [agent safety](../agents/safety.md).
- A pull request that changes the version is made by release-please. Do not edit versions by hand, see [how releases work](release.md).
