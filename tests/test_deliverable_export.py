"""The series export is evidence: one row per recorded read, and a manifest.

The properties that matter are boring and checkable: the columns are the ones
``structure/1`` names, a day with no read has no row, the SHA256SUMS matches the
bytes that were written, and an impossible window is refused before a file
appears.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

import pytest

from assay import cli, history as H

ROOT = Path(__file__).resolve().parents[1]

BANNED = (
    "seven scripted",
    "seven adversaries",
    "broke",
    "vulnerab",
    "defect",
    "exploit",
    "risk score",
    "healthy",
    "prediction",
    "price target",
)


def _ts(day: int, hour: int = 0) -> float:
    return dt.datetime(
        2026, 12, day, hour, tzinfo=dt.timezone.utc
    ).timestamp()


def obs(
    netuid: int = 28,
    *,
    day: int = 1,
    hour: int = 0,
    block: int | None = 100,
    earning: int = 10,
    top1: float = 0.20,
    network: str = "finney",
    network_subnets: int = 130,
    name: str = "TestSubnet",
) -> H.Observation:
    return H.Observation(
        netuid=netuid,
        ts=_ts(day, hour),
        block=block,
        name=name,
        registered_miners=20,
        validators=3,
        earning_miners=earning,
        earning_fraction=earning / 20,
        earning_gini=0.40,
        top1_of_earning=top1,
        incentive_gini_all=0.70,
        earning_uids=tuple(range(earning)),
        network=network,
        network_subnets=network_subnets,
    )


def _store(tmp_path: Path, observations: list[H.Observation]) -> Path:
    H.record(observations, store=tmp_path, min_interval=0)
    return tmp_path


def _export(tmp_path: Path, store: Path, *argv: str) -> int:
    return cli.main(
        [
            "export",
            "--store",
            str(store),
            "--out",
            str(tmp_path / "out"),
            *argv,
        ]
    )


def _sums(directory: Path) -> dict[str, str]:
    entries: dict[str, str] = {}
    for line in (directory / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, name = line.split(None, 1)
        entries[name] = digest
    return entries


# ---------------------------------------------------------------------------
# shape and absence
# ---------------------------------------------------------------------------


def test_csv_header_is_the_structure_one_columns(tmp_path):
    store = _store(tmp_path / "store", [obs(day=1), obs(day=3, hour=23)])
    assert _export(tmp_path, store, "--since", "2026-12-01", "--until", "2026-12-03", "--format", "csv") == 0

    path = next((tmp_path / "out").glob("*.csv"))
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines[0] == ",".join(H.CSV_COLUMNS)
    assert len(lines) == 3


def test_a_missing_read_is_an_absent_row_not_an_interpolated_one(tmp_path):
    # 2026-12-02 was never recorded. The export must contain two rows, and no
    # row dated in the gap.
    store = _store(tmp_path / "store", [obs(day=1), obs(day=3)])
    assert _export(tmp_path, store, "--since", "2026-12-01", "--until", "2026-12-03", "--format", "csv") == 0

    path = next((tmp_path / "out").glob("*.csv"))
    rows = path.read_text(encoding="utf-8").splitlines()[1:]
    assert len(rows) == 2
    assert [row.split(",", 2)[1][:10] for row in rows] == ["2026-12-01", "2026-12-03"]


def test_window_ends_are_inclusive_and_utc(tmp_path):
    store = _store(
        tmp_path / "store",
        [obs(day=1, hour=0), obs(day=2, hour=23), obs(day=3, hour=0)],
    )
    assert _export(tmp_path, store, "--since", "2026-12-01", "--until", "2026-12-02", "--format", "csv") == 0

    path = next((tmp_path / "out").glob("*.csv"))
    rows = path.read_text(encoding="utf-8").splitlines()[1:]
    assert len(rows) == 2


def test_rows_are_oldest_first_across_subnets(tmp_path):
    store = _store(
        tmp_path / "store", [obs(netuid=28, day=1), obs(netuid=8, day=2)]
    )
    assert _export(tmp_path, store, "--since", "2026-12-01", "--until", "2026-12-03", "--format", "csv") == 0

    path = next((tmp_path / "out").glob("*.csv"))
    rows = path.read_text(encoding="utf-8").splitlines()[1:]
    assert rows[0].startswith("28,")
    assert rows[1].startswith("8,")


def test_netuid_narrows_the_file_and_names_it(tmp_path):
    store = _store(
        tmp_path / "store", [obs(netuid=28, day=1), obs(netuid=8, day=2)]
    )
    assert _export(tmp_path, store, "--since", "2026-12-01", "--until", "2026-12-03", "--netuid", "28", "--format", "csv") == 0

    path = next((tmp_path / "out").glob("*.csv"))
    assert path.name.endswith("-netuid-28.csv")
    rows = path.read_text(encoding="utf-8").splitlines()[1:]
    assert len(rows) == 1
    assert rows[0].startswith("28,")


# ---------------------------------------------------------------------------
# JSONL carries the same fields with types a reader does not parse
# ---------------------------------------------------------------------------


def test_jsonl_has_exactly_the_schema_fields_and_empty_stays_null(tmp_path):
    store = _store(
        tmp_path / "store",
        [obs(day=1, block=None, network="", network_subnets=0)],
    )
    assert _export(tmp_path, store, "--since", "2026-12-01", "--until", "2026-12-01", "--format", "jsonl") == 0

    path = next((tmp_path / "out").glob("*.jsonl"))
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line]
    assert len(lines) == 1
    payload = json.loads(lines[0])
    assert set(payload) == set(H.CSV_COLUMNS)
    assert payload["block"] is None
    assert payload["network"] == ""
    assert payload["network_subnets"] is None
    assert payload["pass"] == 1
    assert payload["earning_uids"] == list(range(10))
    assert payload["observed_at_utc"] == "2026-12-01T00:00Z"
    # No field a reader would mistake for a forecast, a price, a return or a token.
    for extra in ("forecast", "price", "return", "token"):
        assert extra not in payload


def test_top1_is_empty_when_the_paid_set_cannot_form_a_share(tmp_path):
    """With 0 or 1 paid miners the share is fixed before the read; it is not a
    measurement, so it is empty (CSV) or null (JSONL), per docs/SCHEMA.md."""
    store = _store(
        tmp_path / "store",
        [
            obs(day=1, earning=0, top1=0.0),
            obs(day=2, earning=1, top1=1.0),
            obs(day=3, earning=10, top1=0.2),
        ],
    )
    assert _export(tmp_path, store, "--since", "2026-12-01", "--until", "2026-12-03", "--format", "csv") == 0
    assert _export(tmp_path, store, "--since", "2026-12-01", "--until", "2026-12-03", "--format", "jsonl") == 0

    csv_path = next((tmp_path / "out").glob("*.csv"))
    rows = [line.split(",") for line in csv_path.read_text(encoding="utf-8").splitlines()[1:]]
    assert [row[9] for row in rows] == ["", "", "0.200000"]

    jsonl_path = next((tmp_path / "out").glob("*.jsonl"))
    payloads = [
        json.loads(line)
        for line in jsonl_path.read_text(encoding="utf-8").splitlines()
        if line
    ]
    assert [p["top1_of_earning"] for p in payloads] == [None, None, 0.2]


def test_jsonl_omits_a_missing_day_the_same_way_csv_does(tmp_path):
    store = _store(tmp_path / "store", [obs(day=1), obs(day=3)])
    assert _export(tmp_path, store, "--since", "2026-12-01", "--until", "2026-12-03", "--format", "jsonl") == 0

    path = next((tmp_path / "out").glob("*.jsonl"))
    days = [
        json.loads(line)["observed_at_utc"][:10]
        for line in path.read_text(encoding="utf-8").splitlines()
        if line
    ]
    assert days == ["2026-12-01", "2026-12-03"]
    assert "2026-12-02" not in days


# ---------------------------------------------------------------------------
# the manifest
# ---------------------------------------------------------------------------


def test_sha256sums_matches_the_written_bytes(tmp_path):
    store = _store(tmp_path / "store", [obs(day=1)])
    assert _export(tmp_path, store, "--since", "2026-12-01", "--until", "2026-12-01", "--format", "csv") == 0

    path = next((tmp_path / "out").glob("*.csv"))
    expected = hashlib.sha256(path.read_bytes()).hexdigest()
    assert _sums(tmp_path / "out")[path.name] == expected


def test_a_second_export_keeps_the_first_entry_in_sha256sums(tmp_path):
    store = _store(tmp_path / "store", [obs(netuid=28, day=1), obs(netuid=8, day=2)])
    assert _export(tmp_path, store, "--since", "2026-12-01", "--until", "2026-12-03", "--format", "csv") == 0
    assert _export(tmp_path, store, "--since", "2026-12-01", "--until", "2026-12-03", "--netuid", "28", "--format", "jsonl") == 0

    entries = _sums(tmp_path / "out")
    assert len(entries) == 2
    for name, digest in entries.items():
        assert hashlib.sha256((tmp_path / "out" / name).read_bytes()).hexdigest() == digest


# ---------------------------------------------------------------------------
# refusal before the first byte
# ---------------------------------------------------------------------------


def test_reversed_window_is_refused_before_anything_is_written(tmp_path, capsys):
    store = _store(tmp_path / "store", [obs(day=1)])
    assert _export(tmp_path, store, "--since", "2026-12-05", "--until", "2026-12-01", "--format", "csv") == 2

    assert "is after --until" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("value", ["2026-12-00", "2026-13-01", "2026-02-30", "2026-1-1", "yesterday"])
def test_a_non_date_is_refused_with_the_expected_shape(tmp_path, capsys, value):
    store = _store(tmp_path / "store", [obs(day=1)])
    assert _export(tmp_path, store, "--since", value, "--until", "2026-12-01", "--format", "csv") == 2

    err = capsys.readouterr().err
    assert "--since" in err
    assert "must be YYYY-MM-DD" in err or "not a calendar date" in err
    assert not (tmp_path / "out").exists()


# ---------------------------------------------------------------------------
# the words
# ---------------------------------------------------------------------------


def test_export_and_its_documentation_use_none_of_the_banned_words(tmp_path):
    store = _store(tmp_path / "store", [obs(day=1)])
    assert _export(tmp_path, store, "--since", "2026-12-01", "--until", "2026-12-01", "--format", "csv") == 0
    assert _export(tmp_path, store, "--since", "2026-12-01", "--until", "2026-12-01", "--format", "jsonl") == 0

    blobs = [
        path.read_text(encoding="utf-8")
        for path in (tmp_path / "out").iterdir()
        if path.is_file()
    ]
    blobs.append((ROOT / "docs" / "REPORT.md").read_text(encoding="utf-8"))
    for text in blobs:
        lowered = text.lower()
        for word in BANNED:
            assert word not in lowered, (word, text[:200])
