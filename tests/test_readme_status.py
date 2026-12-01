"""The README's status table is the block a reader calibrates everything by.

It is also the block that drifted furthest: typed by hand in the 0.7.8 commit and
still reading `v0.7.8 / 267 tests` at 0.9.22, in the same file whose badge — two
screens above — carried the right count, and whose Develop block carried a third
one. The numbers are spliced by `tools/gen_status.py` now, and `make status-check`
compares the whole file. These tests hold the halves: the markers the generator
looks for still exist, the values inside are the package's own, and none of the
hand-typed strings have come back.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"

sys.path.insert(0, str(ROOT / "tools"))
import gen_status  # noqa: E402  — the generator is a script, not a package


def status_block() -> str:
    text = README.read_text()
    assert gen_status.README_STATUS_OPEN in text
    assert gen_status.README_STATUS_CLOSE in text
    return re.search(
        re.escape(gen_status.README_STATUS_OPEN)
        + r"(.*?)"
        + re.escape(gen_status.README_STATUS_CLOSE),
        text,
        re.DOTALL,
    ).group(1)


def test_the_generator_still_finds_its_markers():
    assert gen_status.render_readme()


def test_the_table_names_the_package_version_twice():
    from assay import __version__

    block = status_block()
    assert f"| version | **v{__version__}**" in block
    # the install line is what a reader copy-pastes, so it must be the same number
    assert f'pip install "assay-bittensor=={__version__}"' in block


def test_the_test_count_is_the_badge_count():
    """Two numbers about the same suite in one file have to be one number."""
    badge = int(re.search(r"badge/tests-(\d+)%20passing", README.read_text()).group(1))
    in_table = int(re.search(r"\| tests \| (\d+) passing \|", status_block()).group(1))
    assert badge == in_table


def test_the_python_range_is_read_off_the_ci_matrix():
    span = gen_status.python_range()
    # Every version listed in .github/workflows/assay.yml has to be inside the
    # span the README prints, or the page advertises less than CI proves.
    listed = re.findall(r'"(\d+\.\d+)"', gen_status.CI.read_text())
    assert span and listed
    lo, hi = span.split("–")
    for version in listed:
        assert lo <= version <= hi, f"{version} is tested but outside {span}"


def test_the_hand_typed_numbers_have_not_come_back():
    text = README.read_text()
    for stale in ("v0.7.8, published", "267 passing", "==0.7.8", "# 174 tests"):
        assert stale not in text, f"hand-typed number came back: {stale}"
