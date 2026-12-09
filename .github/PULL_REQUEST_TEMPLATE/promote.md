<!--
For the one pull request that moves `next` into `main`. Open it with ?template=promote.md.
Merge it with "Rebase and merge", never squash: main keeps one commit per feature and release-please
builds the changelog from them.
-->

## Release candidate

<!-- What this batch contains, in a few lines. The commits on `next` are the detail. -->

## Release criteria

- [ ] `uv run poe check` and the `gate` check are green on `next`
- [ ] The plugin was installed from source and run once by hand in a scratch project
- [ ] The ledger and snapshot behaviour was checked on a real skill folder
- [ ] `navyk explain` was run on at least one real long session and its verdict read
- [ ] Docs and the changelog entries read correctly

## Merge

- [ ] I use "Rebase and merge"
