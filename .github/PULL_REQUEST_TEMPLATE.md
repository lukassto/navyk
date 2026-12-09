<!--
Open this pull request against `next`, not `main`. It is squash-merged, so the title becomes the commit
and must be a Conventional Commit, for example "feat(writer): refuse a URL without evidence".
Mark a breaking change with "!", for example "feat(config)!: rename a key".
-->

## What and why

<!-- What changes, and what problem does it solve? Link the issue: "Closes #123". -->

## How was it tested?

<!-- The command you ran and what you saw. Unit tests first. Never a real model call. -->

## Checklist

- [ ] The base branch is `next`
- [ ] `uv run poe check` passes
- [ ] Tests added or updated
- [ ] Comments still match the code
- [ ] Docs updated in this PR if behaviour changed
- [ ] Layer rules respected, no runtime dependency
- [ ] No secrets, and no content from third parties that cannot be published
- [ ] The code is mine or under a permissive licence that I name here
- [ ] A breaking change is marked with `!` in the title and described above
