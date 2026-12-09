# SPDX-License-Identifier: MIT
import json
import re
import tomllib
from pathlib import Path

from navyk.core import notify

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugin"
MOD_FILES = (
    "hooks/register.tsx",
    "hooks/register.test.tsx",
    "hooks/events.ts",
    "hooks/events.test.tsx",
    "sounds/chime.wav",
)
MARKETPLACE = ROOT / ".claude-plugin/marketplace.json"
SKIP_SUFFIXES = {".wav"}
# Names of sounds that belong to an operating system, and anything that reaches the network.
TRADEMARKED_SOUNDS = re.compile(
    r"\b(glass|basso|blow|bottle|frog|funk|hero|morse|ping|pop|purr|sosumi|submarine|tink)\.(aiff|wav|mp3|caf)"
    r"|apple\s+sound|macos\s+sound|/system/library",
    re.IGNORECASE,
)
NETWORK = re.compile(
    r"https?://|\bfetch\s*\(|\bXMLHttpRequest\b|\bWebSocket\b|\$\.http\b|\burl\s*:"
)


def _json(path: Path) -> dict[str, object]:
    data = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def _files() -> list[Path]:
    return [PLUGIN / name for name in MOD_FILES if (PLUGIN / name).suffix not in SKIP_SUFFIXES]


def test_the_marketplace_lists_only_the_main_plugin() -> None:
    plugins = _json(MARKETPLACE)["plugins"]
    assert isinstance(plugins, list)
    assert {p["name"]: p["source"] for p in plugins} == {"navyk": "./plugin"}
    assert not (ROOT / "party").exists()


def test_release_please_only_tracks_the_main_manifest() -> None:
    config = _json(ROOT / "release-please-config.json")
    packages = config["packages"]
    assert isinstance(packages, dict)
    paths = [extra["path"] for extra in packages["."]["extra-files"]]
    assert paths == ["/plugin/.claude-plugin/plugin.json"]


def test_the_hooks_file_holds_command_hooks_and_a_module_that_exists() -> None:
    hooks = _json(PLUGIN / "hooks/hooks.json")
    assert hooks["hooks"]
    modules = hooks["modules"]
    assert isinstance(modules, list)
    assert modules == ["./register.tsx"]
    for module in modules:
        assert (PLUGIN / "hooks" / module).is_file()


def test_the_party_option_is_a_boolean_that_defaults_to_on() -> None:
    config = _json(PLUGIN / ".claude-plugin/plugin.json")["userConfig"]
    assert isinstance(config, dict)
    assert config["party"]["type"] == "boolean"
    assert config["party"]["default"] is True
    assert "options.party" in (PLUGIN / "hooks/register.tsx").read_text(encoding="utf-8")


def test_the_chime_is_a_wav_file_the_module_plays() -> None:
    chime = PLUGIN / "sounds/chime.wav"
    assert chime.read_bytes()[:4] == b"RIFF"
    assert "sounds/chime.wav" in (PLUGIN / "hooks/register.tsx").read_text(encoding="utf-8")
    assert [p.name for p in (PLUGIN / "sounds").iterdir()] == ["chime.wav"]


def test_no_mod_file_names_a_trademarked_sound() -> None:
    hits = [p.name for p in _files() if TRADEMARKED_SOUNDS.search(p.read_text(encoding="utf-8"))]
    assert hits == []


def test_no_mod_file_reaches_the_network() -> None:
    hits = [p.name for p in _files() if NETWORK.search(p.read_text(encoding="utf-8"))]
    assert hits == []


def test_every_mod_source_file_has_an_spdx_line() -> None:
    sources = [p for p in _files() if p.suffix in {".ts", ".tsx"}]
    assert sources
    for path in sources:
        assert path.read_text(encoding="utf-8").startswith("// SPDX-License-Identifier: MIT")


def test_the_module_keeps_its_colour_in_one_config_block() -> None:
    text = (PLUGIN / "hooks/register.tsx").read_text(encoding="utf-8")
    assert text.count("#FF4D5E") == 1


def _events() -> str:
    return (PLUGIN / "hooks/events.ts").read_text(encoding="utf-8")


def test_the_mod_reads_the_file_the_writer_appends_to() -> None:
    defaults = tomllib.loads((PLUGIN / "navyk/config/defaults.toml").read_text(encoding="utf-8"))
    name = f"{defaults['files']['logs']}/{defaults['files']['notifications']}"
    assert f"file: '{name}'" in _events()
    assert f"homeDefault: '{defaults['paths']['home_default']}'" in _events()
    assert f"'{defaults['env']['home']}'" in _events()


def test_the_mod_knows_every_kind_the_writer_can_name() -> None:
    labels = _events().split("const LABELS")[1].split("}")[0]
    for kind in notify.KINDS:
        assert f"{kind}:" in labels


def test_the_mod_never_writes_a_file_and_keeps_its_marker_in_its_own_store() -> None:
    for path in _files():
        if not path.name.endswith(".test.tsx"):
            text = path.read_text(encoding="utf-8")
            assert "$.fs.write" not in text
            assert "$.process" not in text
    assert "$.store.set" in _events()


def test_the_events_option_is_a_boolean_that_defaults_to_on() -> None:
    config = _json(PLUGIN / ".claude-plugin/plugin.json")["userConfig"]
    assert isinstance(config, dict)
    assert config["events"]["type"] == "boolean"
    assert config["events"]["default"] is True
    assert "options.events" in (PLUGIN / "hooks/register.tsx").read_text(encoding="utf-8")


def test_no_mark_of_the_mod_is_an_alarm() -> None:
    marks = re.findall(r"(?:loudMark|quietMark): '([^']+)'", _events())
    assert len(marks) == 2
    assert not any(m in "⚠❌🔴🚨⛔" for m in marks)
