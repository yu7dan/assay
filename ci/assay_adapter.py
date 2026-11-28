"""The adapter assay's own CI runs against.

A subnet repo writing its own adapter is the intended usage; this file is the
self-test that proves the action and the adapter shape work end to end.

It deliberately imports the hardened reference so the job asserts that a
mechanism which is supposed to survive the library still does. If someone
weakens the harness, or the reference, CI fails.
"""

from __future__ import annotations

import sys
from pathlib import Path

# make the reference mechanism importable regardless of the working directory
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "examples"))

from hardened import Hardened  # noqa: E402

MECHANISM = Hardened()
