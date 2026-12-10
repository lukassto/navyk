# SPDX-License-Identifier: MIT
"""The commands that need the owner code: the one list that the gate and the texts both read."""

# `approve --show`, `apply-curator --dry-run` and `staged` only read, so they stay open.
OWNER_ONLY = frozenset(
    {
        "approve",
        "reject",
        "rollback",
        "restore",
        "retry",
        "requeue",
        "apply",
        "apply-curator",
        "adopt",
        "unadopt",
        "learn-apply",
    }
)


def command_list() -> str:
    """The names for a text, sorted, as `a, b and c`, read at call time."""
    names = sorted(OWNER_ONLY)
    return f"{', '.join(names[:-1])} and {names[-1]}" if len(names) > 1 else "".join(names)
