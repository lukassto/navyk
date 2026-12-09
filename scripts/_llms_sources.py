# SPDX-License-Identifier: MIT
"""Reads the pages that llms-agents.txt is built from: front matter, tables, links, headings."""

import posixpath
import re

FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
LINK = re.compile(r"(?<!!)\[([^\]]+)\]\(([^)\s]+)\)")
FENCE = re.compile(r"^\s*(```|~~~)")
PIPE = re.compile(r"(?<!\\)\|")
EXTERNAL = re.compile(r"^[a-z][a-z0-9+.-]*:", re.IGNORECASE)


def split_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """The `key: value` lines of the front matter, and the text below it."""
    match = FRONTMATTER.match(text)
    if not match:
        return {}, text
    fields: dict[str, str] = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(": ")
        fields[key.strip()] = value.strip()
    return fields, text[match.end() :]


def table_rows(text: str) -> list[list[str]]:
    """The data rows of every Markdown table in the text, without header and separator rows."""
    rows: list[list[str]] = []
    in_table = False
    for line in text.splitlines():
        if not line.startswith("|"):
            in_table = False
            continue
        cells = [c.strip().replace("\\|", "|") for c in PIPE.split(line.strip())[1:-1]]
        if not in_table:  # the first row of a table is its header
            in_table = True
            continue
        if all(set(cell) <= set("-: ") for cell in cells):
            continue
        rows.append(cells)
    return rows


def plain_cell(cell: str) -> str:
    """A table cell without its code backticks."""
    return cell.replace("`", "")


def flatten_links(text: str, source: str) -> str:
    """Turns each link into its text and the repository path it points to, for a flat file."""
    folder = posixpath.dirname(source)

    def replace(match: re.Match[str]) -> str:
        label, target = match.group(1), match.group(2)
        if EXTERNAL.match(target):
            return f"{label} ({target})"
        name = target.partition("#")[0]
        if not name:
            return label
        return f"{label} ({posixpath.normpath(posixpath.join(folder, name))})"

    lines: list[str] = []
    in_fence = False
    for line in text.splitlines():
        if FENCE.match(line):
            in_fence = not in_fence
        lines.append(line if in_fence else LINK.sub(replace, line))
    return "\n".join(lines)


def shift_headings(text: str, by: int) -> str:
    """Moves every heading outside code fences `by` levels down."""
    lines: list[str] = []
    in_fence = False
    for line in text.splitlines():
        if FENCE.match(line):
            in_fence = not in_fence
        lines.append("#" * by + line if line.startswith("#") and not in_fence else line)
    return "\n".join(lines)


def drop_title(text: str) -> str:
    """The text without its first `# ` heading line."""
    lines = text.strip().splitlines()
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    return "\n".join(lines).strip()
