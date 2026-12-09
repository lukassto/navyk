# 0007: MIT licence

Status: Accepted

## Context

navyk is a small tool that people should be able to use without reading a licence. It is a project, not a brand, and it asks contributors for nothing beyond the code.

## Decision

- The licence is MIT. `LICENSE` holds the text and the copyright line, `LICENSE.pin.json` pins its hash, and a test fails on any change.
- The SPDX id `MIT` is in `pyproject.toml`, `plugin.json` and in the header of every Python file. `scripts/check_spdx.py` checks the headers and `REUSE.toml` covers the other files.
- There is no CLA and no sign-off line. Contributions come under the MIT licence. Conventional Commits stay.
- The plugin has no runtime dependencies, so there are no third-party notices to carry.

## Consequences

- No patent grant from contributors, which is usual for a tool of this size.
- Forks may keep the name.
