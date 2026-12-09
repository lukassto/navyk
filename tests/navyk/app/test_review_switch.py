# SPDX-License-Identifier: MIT
"""The doctor and setup show the real state of the background review, the off-switch file included."""

from navyk.app import automatic, doctor
from tests.fakes.world import make_world


def test_doctor_says_off_while_the_off_switch_file_exists() -> None:
    w = make_world()
    w.fs.write_text(w.deps.paths.off_switch, "")
    text = doctor.report(w.deps)
    assert "background review: off, the auto-off file exists, approval off" in text
    assert "background review: on" not in text


def test_doctor_says_on_without_the_file() -> None:
    assert "background review: on, approval off" in doctor.report(make_world().deps)


def test_setup_names_a_review_that_is_off() -> None:
    w = make_world()
    assert automatic.review_off_line(w.deps) is None
    w.fs.write_text(w.deps.paths.off_switch, "")
    assert automatic.review_off_line(w.deps) == "background review: off, the auto-off file exists"
    config_off = make_world("[review]\nenabled = false\n")
    assert automatic.review_off_line(config_off.deps) == "background review: off"
