# 0043: The party mod ships inside the main plugin

Status: Accepted. Amends [ADR 0025](0025-an-optional-party-plugin.md): the mod is no longer a second plugin.

## Context

[ADR 0025](0025-an-optional-party-plugin.md) shipped the coloured line and the chime as a second plugin, `navyk-party`, so that sound stayed optional. In practice a person who installs navyk wants the whole product from one command, and a second install that most people never find means the visible side of learning is missing for them.

## Decision

- The mod lives in `plugin/`: `plugin/hooks/register.tsx`, its test `plugin/hooks/register.test.tsx` and `plugin/sounds/chime.wav`. `plugin/hooks/hooks.json` holds the command hooks under `hooks` and the module under `modules`, so `claude plugin install navyk@navyk` installs everything. `claude plugin validate plugin` accepts the combined file and `claude plugin test plugin` runs the mod's test.
- The plugin `navyk-party` and the folder `party/` are removed, together with the marketplace entry and the release-please extra file. There is one manifest and one version again.
- The mod stays optional at run time through the plugin option `party` (`userConfig` in `plugin/.claude-plugin/plugin.json`, a boolean that defaults to on). The module reads it from the `options` argument of `register` and registers nothing when it is `false`. The command hooks and every navyk feature are unaffected.
- Nothing else of [ADR 0025](0025-an-optional-party-plugin.md) changes: the same triggers, no network, no file written, a generated chime from `scripts/make_chime.py`, and no Node tooling.

## Consequences

- Breaking change. A person who installed `navyk-party@navyk` must uninstall it with `claude plugin uninstall navyk-party@navyk`, because the entry leaves the marketplace. [Upgrading](../explanation/upgrading.md) says so.
- The sound and the line are on by default for everyone. A person who does not want them sets the option `party` to off.
- The option could not be changed in a real Claude Code window while this was written. The test runs the module with the option off and sees no chime and no line.
