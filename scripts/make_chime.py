# SPDX-License-Identifier: MIT
"""Synthesises the chime of the optional navyk-party plugin: two soft sine tones, decaying.

The sound is generated, not recorded or copied, so it is covered by the project licence and no
third-party sound is redistributed. The output is deterministic: the same code gives the same
bytes. `python -m scripts.make_chime` rewrites `party/sounds/chime.wav`.
"""

import io
import math
import struct
import sys
import wave
from pathlib import Path

from scripts._walk import repo_root

OUTPUT = "party/sounds/chime.wav"
SAMPLE_RATE = 44_100
DURATION_S = 0.7
PEAK = 0.3  # of full scale, so the chime stays quiet
ATTACK_S = 0.005  # a short fade-in avoids a click
DECAY_S = 0.18  # time constant of each tone's exponential decay
# (frequency in Hz, start in seconds): a major third, the second tone slightly later.
TONES = ((880.0, 0.0), (1108.73, 0.12))
SAMPLE_WIDTH = 2  # bytes, 16-bit PCM
FULL_SCALE = 2**15 - 1


def _tone(freq: float, start: float, t: float) -> float:
    age = t - start
    if age < 0:
        return 0.0
    attack = min(1.0, age / ATTACK_S)
    return attack * math.exp(-age / DECAY_S) * math.sin(2 * math.pi * freq * age)


def samples() -> list[int]:
    """The chime as 16-bit samples: the tones summed and scaled so the peak stays at PEAK."""
    count = round(SAMPLE_RATE * DURATION_S)
    raw = [sum(_tone(f, s, i / SAMPLE_RATE) for f, s in TONES) for i in range(count)]
    top = max(abs(v) for v in raw)
    # Fade the last 20 ms to zero so the file never ends on a step.
    fade = round(SAMPLE_RATE * 0.02)
    out = []
    for i, v in enumerate(raw):
        gain = min(1.0, (count - i) / fade)
        out.append(round(v / top * PEAK * gain * FULL_SCALE))
    return out


def render() -> bytes:
    """The chime as the bytes of a mono 16-bit WAV file."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(SAMPLE_WIDTH)
        out.setframerate(SAMPLE_RATE)
        data = samples()
        out.writeframes(struct.pack(f"<{len(data)}h", *data))
    return buffer.getvalue()


def main(root: Path | None = None) -> int:
    path = (root or repo_root()) / OUTPUT
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(render())
    print(f"wrote {OUTPUT}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
