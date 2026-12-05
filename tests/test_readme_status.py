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

import pytest

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"

sys.path.insert(0, str(ROOT / "tools"))
import gen_status  # noqa: E402  — the generator is a script, not a package

#: The marker pairs a page wraps a measured value in, by name. Taken from the
#: generator so a renamed marker breaks here rather than silently checking a
#: string nobody writes (the names used to live twice, once here and once there).
TESTS, MAKE_TESTS, COMMANDS, PIN = (
    gen_status.typed_marker(name)[0] for name in ("tests", "make-tests", "commands", "pin")
)


def rendered(path: Path) -> str:
    """The page as a reader sees it, one line at a time: marker scaffolding gone
    and the line breaks a marker leaves behind collapsed, so a sentence may be
    reflowed without failing a test that is about the sentence."""
    text = re.sub(r"<!-- /?gen:[a-z-]+ -->", "", path.read_text())
    return " ".join(text.split())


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

    assert marker_value(PIN) == __version__
    assert marker_value(TESTS) == str(gen_status.test_count())
    assert marker_value(COMMANDS) == str(len(gen_status.commands()))


def test_the_two_test_counts_are_one_number():
    """`make test` prints the suite size; the evidence table quotes it."""
    tests = marker_value(TESTS)
    make_tests = marker_value(MAKE_TESTS)
    if make_tests is None:
        return
    assert tests == make_tests


def test_the_badge_matches_the_markers_when_it_is_present():
    """Two numbers about the same suite in one file have to be one number."""
    badge = re.search(r"badge/tests-(\d+)%20passing", README.read_text())
    if not badge:
        return
    assert int(badge.group(1)) == int(marker_value(TESTS))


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


def test_the_python_range_is_quoted_not_typed():
    """The range had three homes in this repo and five on the site, and the site's
    installation table had already drifted past the last job the matrix runs.

    Both pages here carry a marker now, and the badge is drawn from the same
    matrix rather than a sentence someone remembered to update: a matrix that
    gains an interpreter moves all three or none.
    """
    span = gen_status.python_span()
    open_marker, close_marker = gen_status.typed_marker("python")
    quoted = f"{open_marker}{span}{close_marker}"
    assert marker_value(open_marker) == span, "README quotes a different range"
    assert quoted in README.read_text(encoding="utf-8")
    status = ROOT / "docs" / "STATUS.md"
    assert quoted in status.read_text(encoding="utf-8"), "STATUS.md quotes a different range"

    # The badge is the first claim in the file, and it was typed: four versions
    # and an alt text beside a generated test count.
    badge = marker_value(gen_status.typed_marker("python-badge")[0]) or ""
    listed = "%20%7C%20".join(gen_status.ci_versions())
    assert f"badge/python-{listed}-e44a0a" in badge, badge
    assert f'alt="Python {span.replace("–", " to ")}"' in badge, badge


def test_a_matrix_that_cannot_be_read_fails_the_page_that_quotes_it():
    """`python_range` may return None and lose its row. The README's sentence and
    the site's tables cannot lose theirs, so the marker stops the build instead
    of printing `Python , CI on every one`."""
    original = gen_status.CI
    gen_status.CI = ROOT / ".github" / "workflows" / "no-such-file.yml"
    try:
        with pytest.raises(SystemExit, match="Python matrix"):
            gen_status.python_span()
    finally:
        gen_status.CI = original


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


# --- the numbers outside the README -------------------------------------------
#
# The README had markers; the pages a reader reads *next* did not. On 2026-12-05
# `docs/checkpoint-1.md` — the submission record, whose two evidence blocks were
# already generated — printed `129 passing` in its Engineering-standard table
# while pytest collected 731, and `docs/subnets.md` told a reader who skipped the
# chain extra that "all 174 tests still pass". Both are sentences a reader
# calibrates on, and both were stale in the same silent way. The marker is the
# fix; these tests hold the sentence rather than the markup, so the prose stays
# free to move.


def test_the_submission_record_quotes_the_suite_it_ships():
    assert f"| Tests | {gen_status.test_count()} passing |" in rendered(
        ROOT / "docs" / "checkpoint-1.md"
    )


def test_the_chain_extras_promise_quotes_the_suite_it_ships():
    assert f"all {gen_status.test_count()} tests still pass" in rendered(
        ROOT / "docs" / "subnets.md"
    )


def test_the_publishing_guide_names_the_version_this_tree_ships():
    from assay import __version__

    text = rendered(ROOT / "docs" / "PUBLISHING.md")
    assert f"assay-bittensor/ ({__version__}, trusted" in text


def test_the_sweep_still_finds_the_pages_that_quote_a_number():
    """A sweep that quietly matches nothing would report these pages clean."""
    assert {"subnets.md", "PUBLISHING.md"} <= {
        path.name for path in gen_status.marker_pages()
    }


def test_ci_runs_the_check_that_keeps_the_pages_current():
    """`make status-check` was a habit a person had to remember. The publishing
    guide says it runs in CI; this is the file that has to make that true."""
    assert "gen_status.py --check" in gen_status.CI.read_text()


def test_the_series_row_counts_both_history_and_the_usable_sample():
    """Two different questions, two different counts — computed independently.

    `130 with at least three reads` is the series' own history threshold;
    `68 with a usable payout sample` is the scan's `sample_reliable` count. The
    test reads the scan beside the series itself and sums it, so a
    `usable_payout_sample()` that counted every row — or returned 0 — would fail
    here rather than agreeing with itself.
    """
    import json

    shape = gen_status.series_shape()
    series_date = shape["csv"].stem.replace("series-", "")
    scan = gen_status.ROOT / "data" / f"scan-{series_date}.json"
    if scan.is_file():
        chosen_date = series_date
    else:
        # The generator falls back to the newest scan when the series has no
        # same-day scan; the row must then name the date it used.
        scans = sorted((gen_status.ROOT / "data").glob("scan-*.json"))
        assert scans, "data/ has no scan at all"
        scan = scans[-1]
        chosen_date = scan.stem.replace("scan-", "")
    rows = json.loads(scan.read_text(encoding="utf-8"))["subnets"]
    expected = sum(1 for row in rows if row.get("sample_reliable"))
    assert expected > 0

    row = gen_status.build_readme_series_row()
    assert "with at least three reads" in row
    assert f"{expected} with a usable payout sample on {chosen_date}" in row
    assert "not enough for a trend conclusion" in row


def test_the_usable_sample_is_the_scan_on_the_series_date():
    """A future export that updates one file and not the other must not pair
    one day's window with another day's sample count."""
    shape = gen_status.series_shape()
    series_date = shape["csv"].stem.replace("series-", "")
    usable = gen_status.usable_payout_sample()
    assert usable is not None
    _count, scan_date = usable
    scan = gen_status.ROOT / "data" / f"scan-{series_date}.json"
    if scan.is_file():
        assert scan_date == series_date
    else:
        # No same-day scan: the row still names the date it used.
        assert f"on {scan_date}" in gen_status.build_readme_series_row()
