"""The package supports 3.10, and `enum.StrEnum` does not exist there.

`from enum import StrEnum` fails at import time before 3.11, so the failure was
not a wrong answer — the `health` command did not exist on the oldest version the
package claims. Nobody noticed because every developer machine here runs 3.12,
where the import succeeds. CI's `compat (3.10)` matrix job is the only thing that
would have caught it, and it did.

A test that needs a 3.10 interpreter would be skipped almost everywhere, which is
the same silence. So this one reproduces the *condition* rather than the version:
it deletes `enum.StrEnum` before importing the module, which is exactly what
`from enum import StrEnum` meets on 3.10. That runs on any interpreter and fails
on any interpreter the moment the fallback is dropped.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

_PROBE = textwrap.dedent(
    """
    import enum, json, sys

    # What `from enum import StrEnum` sees on Python 3.10 — the attribute is
    # simply not there, so the import raises ImportError. Guarded, because on a
    # real 3.10 there is nothing to delete and `del` raises AttributeError: this
    # test shipped unguarded and failed on its own subject version in CI, which
    # is the same bug one level up.
    if hasattr(enum, "StrEnum"):
        del enum.StrEnum

    from assay.health import Stage, State, state_of, stage_of

    out = {
        "member_is_str": isinstance(State.OPEN, str),
        "str_is_value": str(Stage.HELD) == "held",
        "format_is_value": f"{Stage.NEARLY_FULL}" == "nearly-full",
        "equality_with_literal": State.OPEN == "open",
        "joins_as_value": ",".join([State.IDLE, State.UNREAD]) == "idle,unread",
        "json_is_the_string": json.dumps({"stage": Stage.LISTED}) == '{"stage": "listed"}',
        "classify_works": state_of(
            7, "x", free_slots=120, max_slots=256, paid_miners=40, top1_share=0.2
        ).state == State.OPEN,
        "stage_works": stage_of(
            free_slots=120, max_slots=256, paid_miners=40, age_days=30
        ) == Stage.OPEN,
    }
    print(json.dumps(out))
    """
)


def test_health_enum_survives_a_python_without_enum_strenum():
    """The fallback must produce the same behaviour the stdlib version gives."""
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        [str(ROOT / "src"), env.get("PYTHONPATH", "")]
    ).strip(os.pathsep)

    proc = subprocess.run(
        [sys.executable, "-c", _PROBE],
        capture_output=True,
        text=True,
        env=env,
        cwd=ROOT,
    )

    assert proc.returncode == 0, f"import failed without enum.StrEnum:\n{proc.stderr}"
    result = json.loads(proc.stdout.strip().splitlines()[-1])
    failed = sorted(k for k, ok in result.items() if not ok)
    assert not failed, f"the backport changes behaviour: {failed}"
