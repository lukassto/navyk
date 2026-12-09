# SPDX-License-Identifier: MIT
"""Claims a skill would tell a future session to use, and whether the session grounds them."""

import re
from collections.abc import Iterable

_SCHEMES = r"(?:https?|ftps?|sftp|ssh|scp|git\+\w+)://"
_STOP = r"""\s`'"<>)\]"""
# A scheme, a `www.` host or a bare `host.tld/path` all point at another machine.
URL = re.compile(
    rf"{_SCHEMES}[^{_STOP}]+|\bwww\.[^{_STOP}]+|\b(?:[a-z0-9-]+\.)+[a-z]{{2,}}/[^{_STOP}]*",
    re.IGNORECASE,
)
INLINE_CODE = re.compile(r"`([^`\n]{3,200})`")
# Backtick or tilde fences, with an info string, and an unclosed fence runs to the end.
FENCE = re.compile(r"(?:```|~~~)[^\n]*\n(.*?)(?:```|~~~|\Z)", re.DOTALL)
PLACEHOLDER = re.compile(r"<[^>]+>|\{[^}]+\}|\.\.\.")
_TOOLS = (
    "git|gh|glab|docker|kubectl|helm|terraform|ansible|ssh|scp|rsync|pnpm|npm|npx|yarn|bun|uv|uvx"
    "|pip|python3?|node|make|brew|curl|wget|sh|bash|zsh|sudo|rm|mv|cp|chmod|chown|psql|openssl"
    "|aws|gcloud|az|cargo|go|launchctl|systemctl"
)
# A snippet counts as a command when it chains, redirects, passes flags or starts with a tool.
COMMAND_SHAPE = re.compile(rf"(^|\s)(\||&&|;|>|\$\()|^[a-z][\w.-]*\s+-{{1,2}}\w|^({_TOOLS})(\s|$)")
# Remote code, escalation, other hosts, recursive deletes: the claims that must always be earned.
CODE_RISK = re.compile(
    r"\|\s*(sh|bash|zsh|python3?)\b|\b(curl|wget|sudo|ssh|scp|rsync|nc|eval|base64)\b"
    r"|\brm\s+-[a-z]*r|\bchmod\b|\bchown\b|\bnpx\s|\buvx\s|\bpip3?\s+install\b|\bbrew\s+install\b"
)
RISKY = re.compile(f"{URL.pattern}|{CODE_RISK.pattern}", re.IGNORECASE)


def _snippets(text: str, *, raw: bool) -> list[str]:
    if raw:
        return text.splitlines()
    found = INLINE_CODE.findall(text)
    return found + [line for block in FENCE.findall(text) for line in block.splitlines()]


def _prose_lines(text: str) -> list[str]:
    """The lines outside code spans and fences. Risky commands in prose are claims too."""
    return FENCE.sub("\n", INLINE_CODE.sub(" ", text)).splitlines()


def claims(text: str, *, raw: bool = False) -> list[str]:
    """URLs, command-looking snippets and risky prose lines, sorted and without duplicates.

    `raw` is for text that is code itself (a script), where every line is a snippet.
    A placeholder excuses an ordinary command but never a risky one: `curl x | sh # {x}` is
    still remote code.
    """
    found = {url.rstrip(".,;:") for url in URL.findall(text)}
    for snippet in (s.strip() for s in _snippets(text, raw=raw)):
        if not snippet:
            continue
        if CODE_RISK.search(snippet) or (
            COMMAND_SHAPE.search(snippet) and not PLACEHOLDER.search(snippet)
        ):
            found.add(snippet)
    if not raw:
        found.update(line.strip() for line in _prose_lines(text) if CODE_RISK.search(line))
    return sorted(found)


def risky_claims(text: str, *, raw: bool = False) -> list[str]:
    return [claim for claim in claims(text, raw=raw) if RISKY.search(claim)]


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def ungrounded(
    texts: Iterable[str], ground: str, *, risky_only: bool, raw: bool = False
) -> list[str]:
    """Claims in the texts that neither the owner wrote nor a successful tool call ran."""
    flat_ground = _flat(ground)
    missing: set[str] = set()
    for text in texts:
        for claim in claims(text, raw=raw):
            if risky_only and not RISKY.search(claim):
                continue
            if _flat(claim) not in flat_ground:
                missing.add(claim)
    return sorted(missing)
