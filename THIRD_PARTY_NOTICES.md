# Third-party notices

navyk itself is open source under the MIT License (see [LICENSE](LICENSE)). Third-party components are not covered by that licence: each keeps its own licence, and the notices below apply to it.

The plugin has no runtime dependencies and contains no code or text adapted from other projects. The only third-party component in the repository is a typeface used for the logo, listed below. Development tools (ruff, mypy, pytest, vulture, poethepoet) are not shipped in the plugin, and `uv.lock` lists them with their versions.

Code may be adapted only from MIT, Apache-2.0 or BSD projects, and every adaptation gets a section here with the copyright line and the permission text of the source, and a line in the file:

```python
# SPDX-License-Identifier: MIT
# Portions adapted from <project> (<licence>), see THIRD_PARTY_NOTICES.md
```

`uv run poe spdx` checks that the named project has a `## <project>` section in this file. The rules are in [AGENTS.md](AGENTS.md#rules).

## Outfit

The wordmark in `assets/logo/` is set in Outfit Medium and converted to SVG paths, so the outlines in those files derive from the font software. Outfit is licensed under the SIL Open Font License 1.1. The full text is in [LICENSES/OFL-1.1.txt](LICENSES/OFL-1.1.txt).

- Copyright 2021 The Outfit Project Authors (https://github.com/Outfitio/Outfit-Fonts)
- Upstream: https://github.com/Outfitio/Outfit-Fonts
- The plugin does not ship or load the font. Only the logo files contain derived outlines.
