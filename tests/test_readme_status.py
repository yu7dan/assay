"""The numbers in the README are the package's own, not typed by hand.

This file has drifted three times: the status table was typed at `v0.7.8 / 267
tests` and was still saying so at 0.9.22, two screens under a badge that had the
right count, above a Develop block that carried a third one. `tools/gen_status.py`
splices every measurable value now and `make status-check` compares the whole
file; these tests hold the other end — that the markers are still there, that the
values inside them are what the code says, and that no two of them disagree.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"

sys.path.insert(0, str(ROOT / "tools"))
import gen_status  # noqa: E402  — the generator is a script, not a package


def marker_value(open_marker: str) -> str | None:
    """What sits between a marker and its closing twin, or None if it is gone."""
    text = README.read_text()
    close = open_marker.replace("<!-- gen:", "<!-- /gen:")
    found = re.search(
        re.escape(open_marker) + r"(.*?)" + re.escape(close), text, re.DOTALL
    )
    return found.group(1).strip() if found else None


def test_the_generator_still_finds_its_markers():
    assert gen_status.render_readme()


def test_every_marker_it_ships_carries_the_measured_value():
    """Each inline scalar is checked against the tree, not against itself."""
    from assay import __version__

    assert marker_value(gen_status.README_PIN_OPEN) == __version__
    assert marker_value(gen_status.README_TESTS_OPEN) == str(gen_status.test_count())
    assert marker_value(gen_status.README_COMMANDS_OPEN) == str(len(gen_status.commands()))


def test_the_two_test_counts_are_one_number():
    """`make test` prints the suite size; the evidence table quotes it."""
    tests = marker_value(gen_status.README_TESTS_OPEN)
    make_tests = marker_value(gen_status.README_MAKE_TESTS_OPEN)
    if make_tests is None:
        return
    assert tests == make_tests


def test_the_badge_matches_the_markers_when_it_is_present():
    """Two numbers about the same suite in one file have to be one number."""
    badge = re.search(r"badge/tests-(\d+)%20passing", README.read_text())
    if not badge:
        return
    assert int(badge.group(1)) == int(marker_value(gen_status.README_TESTS_OPEN))


def test_the_status_table_matches_when_it_is_present():
    block = marker_value(gen_status.README_STATUS_OPEN)
    if block is None:
        return
    from assay import __version__

    assert f"**v{__version__}**" in block
    assert f'pip install "assay-bittensor=={__version__}"' in block


def test_the_install_line_pins_the_version_the_package_reports():
    """The one string a reader copy-pastes, checked against __init__.py."""
    from assay import __version__

    # strip the markers first: the pin value sits between them
    text = re.sub(r"<!-- /?gen:[a-z-]+ -->", "", README.read_text())
    pins = set(re.findall(r"assay-bittensor==(\d+\.\d+\.\d+)", text))
    assert pins, "the README no longer pins a version for `pip install`"
    assert pins == {__version__}, f"README pins {pins}, package is {__version__}"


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


def test_every_readme_image_has_a_webp_and_a_poster():
    """The animated previews only work if both halves are committed."""
    text = README.read_text()
    for srcset in re.findall(r'srcset="([^"]+\.webp)"', text):
        webp = ROOT / srcset
        poster = webp.with_suffix("").with_suffix(".poster.jpg")
        assert webp.is_file(), f"missing {srcset}"
        assert poster.is_file(), f"missing {poster.relative_to(ROOT)}"
        animated = webp.read_bytes()
        assert b"ANIM" in animated[:4096], f"{srcset} is a still, not an animation"


def test_the_readme_does_not_point_at_a_screenshot():
    """Screenshots go stale and blur; every preview is regenerated from the tool.

    The logo is the exception — a raster mark is an asset, not a capture of a
    program's output, and nothing about it goes stale when the tool changes.
    """
    text = README.read_text()
    for img in re.findall(r'<img src="([^"]+)"', text):
        if "/assets/logo/" in img:
            continue
        assert not img.endswith((".png", ".gif")), (
            f"{img} is a raster capture — regenerate it through `make assets`"
        )
