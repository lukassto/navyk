# 0003: uv for the toolchain

Status: Accepted

## Context

Contributors and CI need the same Python and the same tool versions. Several installers, lockfiles and virtual environment habits make that fragile.

## Decision

uv is the only tool for Python versions, environments and dependencies. `.python-version` pins 3.13 for development (the plugin runs on 3.12 or newer, see [ADR 0016](0016-python-floor-and-guard.md)), `pyproject.toml` declares the `dev` dependency group, and the committed `uv.lock` pins every version. CI runs `uv sync --locked` and `uv lock --check`. There is no `requirements.txt`, no pip install step and no poetry. One command, `uv run poe check`, runs every check ([poethepoet](https://poethepoet.natn.io/) is a development dependency).

## Consequences

- The same versions run in hooks, CI and local checks.
- Renovate updates `uv.lock` and the pre-commit hooks in grouped pull requests.
- The project is a virtual project (`package = false`): the plugin ships as files, not as a wheel.
