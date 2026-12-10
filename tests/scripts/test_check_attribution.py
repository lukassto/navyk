# SPDX-License-Identifier: MIT
from pathlib import Path

import pytest

from scripts import check_attribution

ROBOT = "\U0001f916"
FOOTER = f"{ROBOT} Generated with [Claude Code](https://claude.com/claude-code)"
RELEASE_BODY = f"{ROBOT} I have created a release *beep* *boop*\n\n---\nCreated releases"


def run(
    tmp_path: Path,
    body: str = "",
    commits: str = "",
    author: str = "lukassto",
    head_ref: str = "feat/x",
) -> int:
    path = tmp_path / "commits.txt"
    path.write_text(commits, encoding="utf-8")
    env = {"PR_BODY": body, "PR_AUTHOR": author, "PR_HEAD_REF": head_ref}
    return check_attribution.main([str(path)], env)


def test_footer_in_body_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(tmp_path, body=f"Summary\n\n{FOOTER}") == 1
    assert "pull request body:3" in capsys.readouterr().err


def test_robot_emoji_alone_fails(tmp_path: Path) -> None:
    assert run(tmp_path, body=f"done {ROBOT}") == 1


@pytest.mark.parametrize("line", ["Co-Authored-By: A <a@b.c>", "signed-off-by: A <a@b.c>"])
def test_trailer_in_commit_message_fails(tmp_path: Path, line: str) -> None:
    assert run(tmp_path, commits=f"feat: x\n\n{line}\n") == 1


def test_plain_mention_of_claude_code_passes(tmp_path: Path) -> None:
    body = "This changes how Claude Code loads the hook and who signed the release."
    assert run(tmp_path, body=body, commits="fix: load the hook\n") == 0


def test_release_please_is_exempt_by_author_or_branch(tmp_path: Path) -> None:
    assert run(tmp_path, body=RELEASE_BODY, author="github-actions[bot]") == 0
    assert run(tmp_path, body=RELEASE_BODY, head_ref="release-please--branches--main") == 0


def test_release_body_from_a_human_is_not_exempt(tmp_path: Path) -> None:
    assert run(tmp_path, body=RELEASE_BODY) == 1


def test_missing_commits_file_argument_checks_body_only() -> None:
    assert check_attribution.main([], {"PR_BODY": "fine"}) == 0
