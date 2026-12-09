# SPDX-License-Identifier: MIT
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PARTY = ROOT / "party"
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
    return [p for p in sorted(PARTY.rglob("*")) if p.is_file() and p.suffix not in SKIP_SUFFIXES]


def test_the_manifest_names_the_party_plugin() -> None:
    manifest = _json(PARTY / ".claude-plugin/plugin.json")
    assert manifest["name"] == "navyk-party"
    assert manifest["license"] == "MIT"
    assert isinstance(manifest["version"], str)


def test_the_party_version_follows_the_main_plugin() -> None:
    party = _json(PARTY / ".claude-plugin/plugin.json")
    main = _json(ROOT / "plugin/.claude-plugin/plugin.json")
    assert party["version"] == main["version"]


def test_release_please_keeps_the_party_manifest_in_step() -> None:
    config = _json(ROOT / "release-please-config.json")
    packages = config["packages"]
    assert isinstance(packages, dict)
    paths = [extra["path"] for extra in packages["."]["extra-files"]]
    assert "/party/.claude-plugin/plugin.json" in paths


def test_the_marketplace_lists_both_plugins() -> None:
    plugins = _json(MARKETPLACE)["plugins"]
    assert isinstance(plugins, list)
    sources = {p["name"]: p["source"] for p in plugins}
    assert sources == {"navyk": "./plugin", "navyk-party": "./party"}


def test_the_hooks_file_lists_a_module_that_exists() -> None:
    modules = _json(PARTY / "hooks/hooks.json")["modules"]
    assert isinstance(modules, list)
    assert modules
    for module in modules:
        assert (PARTY / "hooks" / module).is_file()


def test_the_chime_is_a_wav_file_the_module_plays() -> None:
    chime = PARTY / "sounds/chime.wav"
    assert chime.read_bytes()[:4] == b"RIFF"
    assert "sounds/chime.wav" in (PARTY / "hooks/register.tsx").read_text(encoding="utf-8")
    assert [p.name for p in (PARTY / "sounds").iterdir()] == ["chime.wav"]


def test_no_party_file_names_a_trademarked_sound() -> None:
    hits = [p.name for p in _files() if TRADEMARKED_SOUNDS.search(p.read_text(encoding="utf-8"))]
    assert hits == []


def test_no_party_file_reaches_the_network() -> None:
    hits = [p.name for p in _files() if NETWORK.search(p.read_text(encoding="utf-8"))]
    assert hits == []


def test_every_party_source_file_has_an_spdx_line() -> None:
    sources = [p for p in _files() if p.suffix == ".tsx"]
    assert sources
    for path in sources:
        assert path.read_text(encoding="utf-8").startswith("// SPDX-License-Identifier: MIT")


def test_the_module_keeps_its_colour_in_one_config_block() -> None:
    text = (PARTY / "hooks/register.tsx").read_text(encoding="utf-8")
    assert text.count("#FF4D5E") == 1
