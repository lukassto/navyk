# SPDX-License-Identifier: MIT
from navyk.core.lint import NAME, LintLimits, flat_file, lint_skill

LIMITS = LintLimits(64, 1024, 300, 24000, 500, 60)
GOOD = (
    "---\nname: deploy\ndescription: Deploys the app. Use when releasing.\n---\n"
    "# Deploy\n1. Run it.\n"
)


def _rules(name: str, text: str, files: tuple[str, ...] = ("SKILL.md",)) -> dict[str, str]:
    return {f.rule: f.level for f in lint_skill(name, text, files, LIMITS)}


def test_a_clean_skill_has_no_findings() -> None:
    assert lint_skill("deploy", GOOD, ("SKILL.md",), LIMITS) == []


def test_name_errors() -> None:
    assert _rules("Bad_Name", GOOD.replace("deploy", "Bad_Name"))["name-format"] == "error"
    assert _rules("other", GOOD)["name-dir-mismatch"] == "error"
    assert _rules("x" * 70, GOOD.replace("name: deploy\n", ""))["name-format"] == "error"


def test_missing_frontmatter_and_description() -> None:
    assert _rules("a", "# nothing")["missing-frontmatter"] == "error"
    assert _rules("a", "---\nname: a\n---\nbody")["missing-description"] == "error"


def test_description_length_and_marketing() -> None:
    long = f"---\nname: a\ndescription: Use when {'x' * 400}\n---\nb"
    assert _rules("a", long)["description-length"] == "warn"
    huge = f"---\nname: a\ndescription: Use when {'x' * 1100}\n---\nb"
    assert _rules("a", huge)["description-length"] == "error"
    assert "description-marketing" in _rules(
        "a", "---\nname: a\ndescription: A powerful tool, use when x\n---\nb"
    )


def test_missing_trigger_unless_a_section_names_it() -> None:
    assert "missing-trigger" in _rules("a", "---\nname: a\ndescription: Deploys.\n---\nb")
    assert "missing-trigger" not in _rules(
        "a", "---\nname: a\ndescription: Deploys.\n---\n## When to use\nx"
    )


def test_dated_incident_and_oversized_content() -> None:
    dates = GOOD + "2026-01-01 2026-02-02 2026-03-03\n"
    assert _rules("deploy", dates)["dated-content"] == "warn"
    incidents = GOOD + "PR #101 PR #102 PR #103 PR #104\n"
    assert _rules("deploy", incidents)["incident-log-shape"] == "warn"
    assert _rules("deploy", GOOD + "x\n" * 600)["oversized-body"] == "warn"


def test_code_blocks_are_not_prose() -> None:
    dates = GOOD + "```\n2026-01-01 2026-02-02 2026-03-03\n```\n"
    assert "dated-content" not in _rules("deploy", dates)


def test_layout_findings() -> None:
    body = GOOD + "See references/a.md and references/gone.md.\n"
    files = ("SKILL.md", "references/a.md", "README.md")
    found = _rules("deploy", body, files)
    assert found["dangling-reference"] == "warn"
    assert found["forbidden-file"] == "warn"
    many = tuple(f"references/{n}.md" for n in range(61))
    assert _rules("deploy", GOOD, many)["references-sprawl"] == "warn"


def test_flat_files_are_flagged() -> None:
    assert flat_file("old").rule == "flat-file"
    assert "not discovered" in str(flat_file("old"))


def test_a_name_may_not_end_in_a_newline_or_run_long() -> None:
    assert not NAME.match("deploy\n")
    assert not NAME.match("x" * 65)
    assert NAME.match("x" * 64)


def test_frontmatter_keys_outside_the_allow_list_are_errors() -> None:
    for key in ("allowed-tools: Bash", "hooks:\n  x: y", "model: opus", "context: fork"):
        text = GOOD.replace("---\n#", f"{key}\n---\n#")
        assert _rules("deploy", text)["frontmatter-key"] == "error", key
    assert _rules("deploy", GOOD.replace("---\n#", '"hooks": x\n---\n#'))["frontmatter-line"] == (
        "error"
    )
    assert "frontmatter-key" not in _rules(
        "deploy", GOOD.replace("---\n#", "origin: navyk\n---\n#")
    )
