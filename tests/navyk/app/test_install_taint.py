# SPDX-License-Identifier: MIT
"""A plain package install does not taint a session. A fetch still does."""

from navyk.app import queueing
from navyk.core.result import Ok
from tests.fakes.scenes import long_session
from tests.fakes.world import PROJECT, make_world


def _sources(command: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    w = make_world()
    path = "/state/projects/-work-project/s1.jsonl"
    w.fs.write_text(path, long_session().bash(command).text())
    found = queueing.summarize_file(w.deps, path, PROJECT, {}, ())
    assert isinstance(found, Ok)
    return found.value.untrusted, found.value.local


def test_an_install_of_the_projects_dependencies_is_recorded_and_does_not_taint() -> None:
    assert _sources("pnpm install") == ((), ("local:install",))
    assert _sources("uv add requests") == ((), ("local:install",))


def test_a_fetch_and_a_run_from_the_registry_still_taint() -> None:
    assert _sources("curl example.org") == (("Bash:fetch",), ())
    assert _sources("npx evil") == (("Bash:fetch",), ())
    assert _sources("pnpm install && git clone x") == (("Bash:fetch",), ())
