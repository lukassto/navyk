# SPDX-License-Identifier: MIT
"""The starter config.toml: the defaults with every setting commented out."""


def commented_defaults(defaults_text: str, header: str) -> str:
    """Comments out each setting and section line, so the file changes nothing until edited."""
    lines = [
        line if not line.strip() or line.lstrip().startswith("#") else f"# {line}"
        for line in defaults_text.splitlines()
    ]
    return "\n".join([*(f"# {h}".rstrip() for h in header.splitlines()), "", *lines]) + "\n"
