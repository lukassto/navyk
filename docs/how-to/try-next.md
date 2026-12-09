# Try the next version before it is released

`next` is where changes are collected and rehearsed. You can run it for one session without touching your installed navyk and without touching your real state.

## How do I run it?

Check out the repository, then start Claude Code in a scratch project with the plugin folder and a separate state folder:

```sh
git clone https://github.com/lukassto/navyk.git
cd navyk && git checkout next
mkdir -p ~/navyk-scratch && cd ~/navyk-scratch
NAVYK_HOME=~/navyk-staging/home XDG_STATE_HOME=~/navyk-staging/xdg \
  claude --plugin-dir <path to the navyk checkout>/plugin
```

- `--plugin-dir` loads a plugin from a folder for this session only. Nothing is installed, and the next session without the flag is back to your installed version.
- `NAVYK_HOME` and `XDG_STATE_HOME` move the queue, ledger, logs, owner codes and drafts to the staging folders, so the run cannot change what your installed navyk knows about your sessions.
- Both folders are outside `.claude` on purpose. Claude Code denies every write below a `.claude` folder in dontAsk mode, so a staging home there could not hold the reviewer's drafts and every review would be denied. navyk creates the folders itself, do not create them by hand.
- Skills and memory facts that a review writes go to the project you started in, here the scratch project. Keep it out of your real projects.

## What did we check?

One short session with `--plugin-dir` and the two variables ran the plugin from the folder only (the debug log showed a single `session_start.py`, the one in the folder, not the copy in the plugin cache) and created its state in the staging folder. A second copy of navyk did not run next to it.

## What is not checked?

- Whether the VS Code extension accepts the flag. Use a terminal.
- What happens when a project-scoped navyk is also enabled for the same project.

## How do I see which version runs?

Run `navyk doctor` with the same two variables. The first line prints the version, the state folder line must show the staging folder, and the drafts folder line must not contain `.claude`:

```sh
NAVYK_HOME=~/navyk-staging/home XDG_STATE_HOME=~/navyk-staging/xdg \
  python3 -I <path to the navyk checkout>/plugin/bin/navyk_cli.py doctor
```

## How do I clean up?

Delete the staging folders and the scratch project. Your installed navyk and its state are not affected.

```sh
rm -rf ~/navyk-staging ~/navyk-scratch
```

See [how releases work](release.md) for where this fits before a promotion.
