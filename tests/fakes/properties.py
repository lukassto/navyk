# SPDX-License-Identifier: MIT
"""One Hypothesis profile for every property test: fixed seed, modest size, no wall-clock limit."""

from hypothesis import settings

# derandomize: the same examples on every run, so a failure is never a flake and nothing is rerun.
PROPERTY = settings(max_examples=150, derandomize=True, deadline=None, database=None)
