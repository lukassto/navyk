# SPDX-License-Identifier: MIT
import io
import wave
from pathlib import Path

from scripts import make_chime
from scripts._walk import repo_root


def _open(data: bytes) -> wave.Wave_read:
    return wave.open(io.BytesIO(data), "rb")


def test_the_chime_is_mono_16_bit_at_44_1_khz() -> None:
    with _open(make_chime.render()) as chime:
        assert chime.getframerate() == 44_100
        assert chime.getnchannels() == 1
        assert chime.getsampwidth() == 2


def test_the_chime_is_about_seven_tenths_of_a_second() -> None:
    with _open(make_chime.render()) as chime:
        seconds = chime.getnframes() / chime.getframerate()
    assert 0.5 <= seconds <= 0.8


def test_the_chime_is_quiet_and_not_silent() -> None:
    samples = make_chime.samples()
    peak = max(abs(s) for s in samples) / make_chime.FULL_SCALE
    assert 0.1 < peak <= 0.35
    assert samples[-1] == 0


def test_the_output_is_deterministic() -> None:
    assert make_chime.render() == make_chime.render()


def test_the_committed_file_is_what_the_script_makes() -> None:
    committed = (repo_root() / make_chime.OUTPUT).read_bytes()
    assert committed == make_chime.render()


def test_main_writes_the_file_under_the_given_root(tmp_path: Path) -> None:
    assert make_chime.main(tmp_path) == 0
    assert (tmp_path / make_chime.OUTPUT).read_bytes() == make_chime.render()
