# SPDX-License-Identifier: MIT
import json
from pathlib import Path

import pytest

from scripts import gen_llms
from scripts._llms_sources import (
    drop_title,
    flatten_links,
    shift_headings,
    split_frontmatter,
    table_rows,
)
from scripts._walk import repo_root
from scripts.gen_reference import DEFAULTS, HOOKS, MESSAGES, PAGES
from scripts.gen_reference import main as gen_reference

KEYS = ("a.key", "a.list")
NAMES = ("alpha", "beta", "gamma", "delta", "epsilon")
SAFETY_TEXT = (
    "# Safety\n\nSee [the skills](skill.md) and [web](https://x.test/y).\n\n## May\n- ok\n"
)


def _skill(name: str) -> str:
    head = f"---\nname: {name}\ndescription: Does {name}.\n---\n"
    return f"{head}\n# Title of {name}\n\n## Step\nBody.\n"


def _tree(tmp_path: Path) -> Path:
    files = {
        DEFAULTS: '[a]\n# the key\nkey = 1\n# the list\nlist = ["x"]\n',
        MESSAGES: "[errors.E_ONE]\nmessage = 'one | pipe'\nhint = 'fix it'\n",
        HOOKS: json.dumps({"hooks": {"Stop": [{"hooks": [{"command": "run", "timeout": 5}]}]}}),
        gen_llms.SAFETY: SAFETY_TEXT,
        **{f"{gen_llms.SKILLS_DIR}/{name}/SKILL.md": _skill(name) for name in NAMES},
    }
    for rel, text in files.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    gen_reference(tmp_path, [])
    return tmp_path


def test_split_frontmatter_and_title() -> None:
    fields, body = split_frontmatter("---\nname: x\ndescription: y z\n---\n# T\ntext\n")
    assert fields == {"name": "x", "description": "y z"}
    assert drop_title(body) == "text"
    assert split_frontmatter("no front matter") == ({}, "no front matter")


def test_table_rows_skip_header_and_separator_and_unescape() -> None:
    text = "| A | B |\n| --- | --- |\n| `x\\|y` | two |\n\nprose\n| C |\n| - |\n| three |\n"
    assert table_rows(text) == [["`x|y`", "two"], ["three"]]


def test_links_become_paths_and_headings_move_down() -> None:
    text = "[a](../b.md#h) [c](#top) [d](https://x.test/z)\n```\n# [keep](x.md)\n```\n## Head"
    flat = flatten_links(text, "docs/agents/safety.md")
    assert flat.splitlines()[0] == "a (docs/b.md) c d (https://x.test/z)"
    assert "# [keep](x.md)" in flat
    assert shift_headings(flat, 1).splitlines()[-1] == "### Head"
    assert shift_headings(flat, 1).splitlines()[2] == "# [keep](x.md)"


def test_render_has_every_source(tmp_path: Path) -> None:
    text = gen_llms.render(_tree(tmp_path), KEYS)
    assert text.startswith("# navyk for agents")
    assert "See the skills (docs/agents/skill.md) and web (https://x.test/y)." in text
    for name in NAMES:
        assert f"### {name}\n\nDoes {name}." in text
        assert "#### Step" in text
        assert "Title of" not in text
    assert "- Stop (5 s): " in text
    assert "- E_ONE: one | pipe Fix: fix it" in text
    assert "- `a.key`, default `1`: the key" in text


def test_a_missing_key_is_a_failure(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    with pytest.raises(gen_llms.MissingKeyError, match=r"a\.nope"):
        gen_llms.config_section(root, ("a.nope",))
    assert gen_llms.main(root, []) == 1  # the real key list is not in the small defaults file


def test_write_then_check_then_drift(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = _tree(tmp_path)
    monkeypatch.setattr(gen_llms, "KEYS", KEYS)
    assert gen_llms.main(root, ["--check"]) == 1
    assert gen_llms.main(root, []) == 0
    assert gen_llms.main(root, ["--check"]) == 0
    (root / gen_llms.OUTPUT).write_text("edited", encoding="utf-8")
    assert gen_llms.main(root, ["--check"]) == 1
    (root / gen_llms.SAFETY).write_text("# Safety\n\nchanged\n", encoding="utf-8")
    gen_llms.main(root, [])
    (root / gen_llms.SAFETY).write_text("# Safety\n\nchanged again\n", encoding="utf-8")
    assert gen_llms.main(root, ["--check"]) == 1


def test_the_repository_file_is_current() -> None:
    assert gen_llms.main(repo_root(), ["--check"]) == 0
    assert PAGES  # the reference pages that the file reads exist in the repository


def test_the_skill_list_comes_from_the_skill_folders() -> None:
    root = repo_root()
    folders = sorted(p.parent.name for p in (root / gen_llms.SKILLS_DIR).glob("*/SKILL.md"))
    assert sorted(gen_llms.skill_names(root)) == folders
    assert "learn" in folders
    text = (root / gen_llms.OUTPUT).read_text(encoding="utf-8")
    for name in folders:
        assert f"### {name}\n" in text
    assert f"the {gen_llms.count_word(len(folders))} skills" in text
    assert "the five skills" not in text


def test_the_intro_counts_the_skills_it_finds(tmp_path: Path) -> None:
    text = gen_llms.render(_tree(tmp_path), KEYS)
    assert "the five skills" in text
    assert gen_llms.count_word(12) == "12"
