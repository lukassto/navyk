# SPDX-License-Identifier: MIT
"""Settings: the defaults merged with the user's overrides, validated against the defaults."""

import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from navyk.core.codes import ErrorCode
from navyk.core.result import Ok, Result, err

# Keys whose value must come from a fixed set. The meaning of each value is in defaults.toml.
CHOICES: Mapping[str, tuple[str, ...]] = {
    "policy.web_learning": ("off", "risky-grounded", "grounded", "on"),
    "policy.approval": ("off", "tainted", "on"),
    "taint.local_scope": ("parent", "project", "none"),
    "policy.evals": ("off", "lenient", "strict"),
    "scan.on_injection": ("stage", "reject"),
    "curator.prompt_audit": ("remind", "off"),
    "recall.fts5": ("auto", "off"),
    "skills.scope": ("project", "user"),
}


@dataclass(frozen=True)
class Settings:
    values: Mapping[str, Any]

    def flag(self, key: str) -> bool:
        value = self.values[key]
        if not isinstance(value, bool):
            raise TypeError(key)
        return value

    def number(self, key: str) -> int:
        value = self.values[key]
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(key)
        return value

    def ratio(self, key: str) -> float:
        value = self.values[key]
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise TypeError(key)
        return float(value)

    def string(self, key: str) -> str:
        value = self.values[key]
        if not isinstance(value, str):
            raise TypeError(key)
        return value

    def words(self, key: str) -> tuple[str, ...]:
        value = self.values[key]
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise TypeError(key)
        return tuple(value)


def flatten(table: Mapping[str, Any], prefix: str = "") -> dict[str, Any]:
    flat: dict[str, Any] = {}
    for key, value in table.items():
        name = f"{prefix}{key}"
        if isinstance(value, dict):
            flat.update(flatten(value, f"{name}."))
        else:
            flat[name] = value
    return flat


def _same_kind(default: object, value: object) -> bool:
    if isinstance(default, bool) or isinstance(value, bool):
        return isinstance(default, bool) and isinstance(value, bool)
    if isinstance(default, int | float):
        return isinstance(value, int | float)
    return type(default) is type(value)


# Keys that list folders: each entry is absolute or starts with `~`.
_FOLDER_KEYS = ("taint.local_roots", "taint.never_local")


def _folder_problem(key: str, value: object) -> str | None:
    bad = [v for v in value if not str(v).startswith(("/", "~"))] if isinstance(value, list) else []
    return f"{key}: {bad[0]!r} must be absolute or start with ~" if bad else None


def _problem(defaults: Mapping[str, Any], key: str, value: object) -> str | None:
    if key not in defaults:
        return f"{key}: unknown key"
    if not _same_kind(defaults[key], value):
        return f"{key}: expected {type(defaults[key]).__name__}"
    if key in CHOICES and value not in CHOICES[key]:
        return f"{key}: must be one of {', '.join(CHOICES[key])}"
    return _folder_problem(key, value) if key in _FOLDER_KEYS else None


def _lock_problem(settings: Settings) -> str | None:
    """A lock that goes stale while a step still runs would let a second pass start."""
    longest = max(
        settings.number("review.timeout_seconds"), settings.number("evals.timeout_seconds")
    )
    if settings.number("review.lock_stale_seconds") > longest:
        return None
    return "review.lock_stale_seconds: must exceed review.timeout_seconds and evals.timeout_seconds"


def parse_toml(text: str, origin: str) -> Result[dict[str, Any]]:
    try:
        return Ok(flatten(tomllib.loads(text)))
    except tomllib.TOMLDecodeError as error:
        return err(ErrorCode.CONFIG_INVALID, detail=f"{origin}: {error}")


def merge_settings(defaults_text: str, user_text: str | None) -> Result[Settings]:
    """The defaults, overridden key by key. Unknown keys and wrong types are refused."""
    defaults = parse_toml(defaults_text, "defaults")
    if not isinstance(defaults, Ok):
        return defaults
    merged = dict(defaults.value)
    if user_text:
        user = parse_toml(user_text, "config.toml")
        if not isinstance(user, Ok):
            return user
        problems = [p for k, v in user.value.items() if (p := _problem(defaults.value, k, v))]
        if problems:
            return err(ErrorCode.CONFIG_INVALID, detail="; ".join(problems))
        merged.update(user.value)
    settings = Settings(merged)
    problem = _lock_problem(settings)
    return err(ErrorCode.CONFIG_INVALID, detail=problem) if problem else Ok(settings)
