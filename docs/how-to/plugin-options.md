# Plugin options

The plugin has two options in its manifest (`userConfig` in `plugin/.claude-plugin/plugin.json`). They control the mod that ships inside the plugin: the coloured lines, the toasts and the chime. They are not keys of `config.toml`.

| Option | Title in Claude Code | Default | What it does |
| --- | --- | --- | --- |
| `party` | Party mod | on | Shows one coloured line and plays a short chime when a skill is created, updated, applied or restored in your session. Off switches the whole mod off. |
| `events` | Background events | on | Shows a line under the answer, a status line and a toast, and plays the chime when the background review or the probation sweep creates, updates, archives or restores a skill, stages a change or hits a problem. Needs `party` on. Off keeps only the lines for what happens in your session. |

## How do I set them?

Open `/plugin`, choose navyk and change the option there. The titles above are the ones in the manifest.

## What is verified?

The manifest declares both options as booleans with the default on. The mod reads them as `options.party === false` and `options.events !== false`, so a missing value means on. The tests of the mod run on the plugin test kit with the option set, and they check that with `party` off the mod stays silent and draws nothing. What is not verified here is the `/plugin` screen itself and a real VS Code window, because the kit stands in for the engine. If the option does not show up, tell us in an issue.

What each toast says, the quiet rules and the chime are in [see what navyk did](see-what-navyk-did.md#what-do-i-see-and-hear-when-navyk-works-in-the-background). The `[notify]` keys of `config.toml` decide separately whether navyk writes the rows that the mod reads.
