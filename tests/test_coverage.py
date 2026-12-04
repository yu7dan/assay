"""Coverage has a denominator, or it says it does not have one.

Measured 2026-12-04: every surface in this project said "130 subnets". The chain
listed 131 on 2026-12-03 — the newest committed scan in `site/lib/data/` counts
131 — so the store was one subnet short of the network (SN86, never read) and
nothing in the store could say so. "130 subnets recorded" is not a coverage
claim: printed alone it invites the reader to assume the network is 130, which
is exactly what the project's own status page then repeated.

The denominator is the registry the pass ranked, taken in the same `subnets.all()`
read that produced the panel, and recorded with every observation of that pass.
These tests hold the chain of custody: the count travels from the registry, to
the JSONL line, to the CSV column, to the coverage sentence on both renderers —
and where it is absent, the page says "not recorded" instead of borrowing the
panel's size for the network's.
"""

from __future__ import annotations

import csv
import sys
import types
from pathlib import Path

from assay import history as H
from assay import scan

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gen_status  # noqa: E402  — the generator is a script, not a package


def obs(netuid: int = 1, *, ts: float = 0.0, network_subnets: int = 0) -> H.Observation:
    return H.Observation(
        netuid=netuid,
        ts=ts,
        block=100,
        name="TestSubnet",
        registered_miners=200,
        validators=10,
        earning_miners=10,
        earning_fraction=0.05,
        earning_gini=0.3,
        top1_of_earning=0.2,
        incentive_gini_all=0.95,
        earning_uids=tuple(range(10)),
        network_subnets=network_subnets,
    )


def _fake_registry(monkeypatch, sizes: dict[int, int]) -> None:
    """A chain that lists these netuids, with root (0) among them."""

    class FakeSub:
        def __init__(self, network=None, **kwargs):
            pass

        @property
        def subnets(self):
            class S:
                def all(self):
                    # Root is always registered; every panel rule excludes it.
                    return [
                        types.SimpleNamespace(netuid=0, neuron_count=10_000),
                        *(
                            types.SimpleNamespace(netuid=n, neuron_count=c)
                            for n, c in sizes.items()
                        ),
                    ]

            return S()

        def close(self):
            pass

    monkeypatch.setitem(sys.modules, "bittensor", types.SimpleNamespace(Subtensor=FakeSub))


# ---------------------------------------------------------------------------
# the registry the panel is drawn from
# ---------------------------------------------------------------------------


def test_the_registry_count_is_taken_before_the_limit(monkeypatch):
    """The denominator is what the chain listed, not what `--top` asked for."""
    _fake_registry(monkeypatch, {1: 300, 2: 200, 3: 100})
    listed = scan.list_subnets(limit=2)
    assert listed.netuids == (1, 2)
    assert listed.registered == 3
    assert listed.short == 1


def test_root_is_not_in_the_registry_count(monkeypatch):
    """netuid 0 is the validator set's own subnet, not a subnet to audit."""
    _fake_registry(monkeypatch, {1: 300})
    listed = scan.list_subnets()
    assert 0 not in listed.netuids
    assert listed.registered == 1


def test_the_neuron_floor_is_not_the_registry(monkeypatch):
    """`--min-neurons 8` filters the reads; it does not shrink the network.

    The daily scan ran with that default and printed "131 of 131 read" on a chain
    that listed 132 — the same defect one filter further in.
    """
    _fake_registry(monkeypatch, {1: 300, 2: 3})
    listed = scan.list_subnets(min_neurons=8)
    assert listed.netuids == (1,)
    assert listed.registered == 2
    assert listed.short == 1


def test_no_limit_lists_the_whole_registry(monkeypatch):
    _fake_registry(monkeypatch, {1: 300, 2: 200, 3: 100})
    listed = scan.list_subnets(limit=None)
    assert listed.netuids == (1, 2, 3)
    assert listed.short == 0


def test_the_old_entry_point_still_returns_ids(monkeypatch):
    """`scan` and `live` call this with `--top`; the panel is not their concern."""
    _fake_registry(monkeypatch, {1: 300, 2: 200})
    assert scan.list_active_netuids(limit=1) == [1]


# ---------------------------------------------------------------------------
# the count survives the store and the export
# ---------------------------------------------------------------------------


def test_the_registry_size_is_written_with_the_read(tmp_path):
    H.record([obs(ts=0.0, network_subnets=131)], store=tmp_path, min_interval=0)
    assert H.load(1, store=tmp_path)[0].network_subnets == 131


def test_a_row_without_the_field_is_not_a_row_of_zero_subnets(tmp_path):
    """Rows written before 0.9.47 have no denominator; 0 means "not recorded"."""
    H.record([obs(ts=0.0)], store=tmp_path, min_interval=0)
    line = (tmp_path / "netuid-001.jsonl").read_text()
    assert "network_subnets" not in line or '"network_subnets": 0' in line
    assert H.load(1, store=tmp_path)[0].network_subnets == 0


def test_the_export_carries_the_column_and_leaves_it_empty_when_unrecorded(tmp_path):
    H.record([obs(1, ts=0.0, network_subnets=131), obs(2, ts=0.0)], store=tmp_path, min_interval=0)
    rows = list(csv.DictReader(H.render_csv(store=tmp_path).splitlines()))
    assert "network_subnets" in rows[0]
    assert rows[0]["network_subnets"] == "131"
    assert rows[1]["network_subnets"] == ""


def test_the_column_dictionary_documents_the_column():
    """A column whose meaning is only in the source is one only the author checks."""
    names = [name for name, _ in H.CSV_COLUMN_DOCS]
    assert names == list(H.CSV_COLUMNS)
    doc = dict(H.CSV_COLUMN_DOCS)["network_subnets"]
    assert "not recorded" in doc
    assert "coverage" in doc


# ---------------------------------------------------------------------------
# the panel's own arithmetic
# ---------------------------------------------------------------------------


def test_coverage_is_the_panel_against_the_registry(tmp_path):
    H.record([obs(1, ts=0.0, network_subnets=131), obs(2, ts=0.0, network_subnets=131)],
             store=tmp_path, min_interval=0)
    p = H.panel(store=tmp_path)
    assert p.panel_size == 2
    assert p.registered_at_last_pass == 131
    assert p.coverage() == "2 of 131"
    assert p.uncovered == 129


def test_a_full_network_pass_has_no_shortfall(tmp_path):
    H.record([obs(1, ts=0.0, network_subnets=2), obs(2, ts=0.0, network_subnets=2)],
             store=tmp_path, min_interval=0)
    p = H.panel(store=tmp_path)
    assert p.coverage() == "2 of 2"
    assert p.uncovered == 0


def test_no_recorded_registry_means_no_ratio(tmp_path):
    H.record([obs(1, ts=0.0), obs(2, ts=0.0)], store=tmp_path, min_interval=0)
    p = H.panel(store=tmp_path)
    assert p.registered_at_last_pass == 0
    assert p.coverage() is None
    assert p.uncovered == 0


def test_the_denominator_is_the_newest_pass_s_reading(tmp_path):
    """Two passes, the network grew: the newer registry is the one reported."""
    H.record([obs(1, ts=0.0, network_subnets=2), obs(2, ts=0.0, network_subnets=2)],
             store=tmp_path, min_interval=0)
    H.record([obs(1, ts=12 * 3600, network_subnets=3), obs(2, ts=12 * 3600, network_subnets=3)],
             store=tmp_path, min_interval=0)
    p = H.panel(store=tmp_path)
    assert p.registered_at_last_pass == 3
    assert p.coverage() == "2 of 3"


# ---------------------------------------------------------------------------
# the pages that print it
# ---------------------------------------------------------------------------


def test_the_coverage_bullet_states_the_shortfall(tmp_path):
    H.record([obs(1, ts=0.0, network_subnets=131), obs(2, ts=0.0, network_subnets=131)],
             store=tmp_path, min_interval=0)
    p = H.panel(store=tmp_path)
    line = H.coverage_line(p, store_subnets=2)
    assert "**2 of 131**" in line
    assert "129 subnets not read in it" in line


def test_the_coverage_bullet_is_a_ratio_and_the_paragraph_says_what_it_means(tmp_path):
    """One fact, one home: the bullet counts, the paragraph concludes."""
    H.record([obs(1, ts=0.0, network_subnets=2), obs(2, ts=0.0, network_subnets=2)],
             store=tmp_path, min_interval=0)
    p = H.panel(store=tmp_path)
    line = H.coverage_line(p, store_subnets=2)
    assert line == "- **2 of 2** subnets the chain listed at the newest pass"
    # The conclusion used to be in both places, which printed the same sentence
    # twice on the 2026-12-04 report.
    assert "whole network" in "\n".join(H.panel_paragraphs(p))


def test_an_unrecorded_coverage_is_a_count_that_admits_it(tmp_path):
    """"2 subnets recorded" is honest; "2 of 2" would be an invented denominator."""
    H.record([obs(1, ts=0.0), obs(2, ts=0.0)], store=tmp_path, min_interval=0)
    p = H.panel(store=tmp_path)
    assert H.coverage_line(p, store_subnets=2) == "- **2** subnets recorded"
    text = "\n".join(H.panel_paragraphs(p))
    assert "not claimed to be the whole network" in text


def test_both_renderers_print_the_same_ratio(tmp_path):
    """The markdown page and the HTML page are two views of one number."""
    from assay import render_report

    H.record([obs(1, ts=0.0, network_subnets=131), obs(2, ts=0.0, network_subnets=131)],
             store=tmp_path, min_interval=0)
    H.record([obs(1, ts=24 * 3600, network_subnets=131), obs(2, ts=24 * 3600, network_subnets=131)],
             store=tmp_path, min_interval=0)
    H.record([obs(1, ts=48 * 3600, network_subnets=131), obs(2, ts=48 * 3600, network_subnets=131)],
             store=tmp_path, min_interval=0)
    p = H.panel(store=tmp_path)
    trends = [t for t in (H.trend(n, store=tmp_path) for n in (1, 2)) if t is not None]
    md = H.render_report(trends, as_of="2026-12-04", panel_info=p)
    html = render_report.render(trends, as_of="2026-12-04", panel_info=p)
    assert "**2 of 131**" in md
    assert "129 subnets are not in it" in html
    assert "2 of 131" in html
    assert "the panel is the whole network" not in html


# ---------------------------------------------------------------------------
# the status page reads the column, never the store
# ---------------------------------------------------------------------------


def _shape(**overrides):
    shape = {
        "subnets": 130,
        "readable": 32,
        "thin": 98,
        "full_size": 130,
        "registered": None,
    }
    shape.update(overrides)
    return shape


def test_the_status_panel_row_uses_the_ratio_when_the_csv_has_it():
    with_ratio = gen_status.panel_cell(_shape(registered=131))
    assert "**130 of 131**" in with_ratio

    without = gen_status.panel_cell(_shape())
    assert "**130** subnets recorded" in without


def test_the_status_note_names_the_shortfall_without_inventing_a_command(monkeypatch):
    monkeypatch.setattr(gen_status, "series_shape", lambda: _shape(registered=131))
    note = gen_status.build_panel_note()
    assert "1 subnet is not in it" in note
    assert "--top" not in note

    monkeypatch.setattr(gen_status, "series_shape", lambda: _shape(registered=130))
    whole = gen_status.build_panel_note()
    assert "every registered subnet" in whole
    assert "whole network" in whole

    monkeypatch.setattr(gen_status, "series_shape", lambda: _shape())
    unknown = gen_status.build_panel_note()
    assert "not claimed to be the whole network" in unknown
    assert "--top" not in unknown


# ---------------------------------------------------------------------------
# the recorder
# ---------------------------------------------------------------------------


def test_the_pass_stamps_its_registry_size_on_every_read():
    """`collect_observations` is the only place that builds the line."""
    from assay.live import MetagraphSnapshot, Neuron

    neuron = Neuron(
        uid=0,
        hotkey="h",
        coldkey="c",
        incentive=1.0,
        emission=100.0,
        rank=0.0,
        trust=0.0,
        consensus=0.0,
        stake=1.0,
        validator_permit=False,
        active=True,
    )
    snap = MetagraphSnapshot(
        netuid=7,
        network="finney",
        block=1,
        fetched_at=0.0,
        neurons=(neuron,),
        name="Test",
    )
    seen: list[H.Observation] = []
    H.collect_observations(
        [7],
        fetch=lambda netuid, **kw: snap,
        on_observation=seen.append,
        pauses=(),
    )
    assert seen[0].network_subnets == 0, "a read with no registry carries no denominator"

    seen.clear()
    H.collect_observations(
        [7],
        fetch=lambda netuid, **kw: snap,
        on_observation=seen.append,
        pauses=(),
        network_subnets=131,
    )
    assert seen[0].network_subnets == 131


def test_full_network_asks_for_every_listed_subnet_and_records_the_denominator(
    tmp_path, monkeypatch
):
    """The flag means "every registered subnet", not "a large top N".

    `--top 130` was the whole network on the day it was written and one short of
    it two days later. A panel that grows with the network cannot fall behind it.
    """
    from assay import cli

    seen: dict = {}
    monkeypatch.setattr(
        scan, "list_subnets", lambda **kw: scan.SubnetList(netuids=(3, 1, 2), registered=3)
    )

    def fake_collect(netuids, *, network="", on_observation=None, network_subnets=0, **kw):
        seen["netuids"] = list(netuids)
        seen["network_subnets"] = network_subnets
        for netuid in netuids:
            on_observation(obs(netuid, ts=1000.0 + netuid, network_subnets=network_subnets))
        return len(netuids), {}

    monkeypatch.setattr(H, "collect_observations", fake_collect)
    rc = cli.main(["history", "--record", "--full-network", "--store", str(tmp_path)])

    assert rc == 0
    assert seen == {"netuids": [3, 1, 2], "network_subnets": 3}
    assert H.load(3, store=tmp_path)[0].network_subnets == 3
    assert H.panel(store=tmp_path).coverage() == "3 of 3"


def test_the_two_panel_flags_together_are_refused(tmp_path, capsys):
    from assay import cli

    rc = cli.main(
        ["history", "--record", "--top", "5", "--full-network", "--store", str(tmp_path)]
    )
    err = capsys.readouterr().err
    assert rc == 2
    assert "pick one" in err
    assert H.available_netuids(store=tmp_path) == []


# ---------------------------------------------------------------------------
# the scan's payload carries the same denominator
# ---------------------------------------------------------------------------


def _profile(netuid: int = 1) -> scan.SubnetProfile:
    return scan.SubnetProfile(
        netuid=netuid,
        name="Test",
        symbol="T",
        block=1,
        registered_miners=100,
        validators=5,
        earning_miners=10,
        earning_fraction=0.1,
        incentive_gini=0.9,
        earning_gini=0.3,
        top1_of_earning=0.2,
        emission_total=100.0,
        validator_emission_share=0.5,
    )


def test_the_scan_payload_records_the_registry_it_read_from():
    payload = __import__("json").loads(scan.render_scan_json([_profile()], registered=132))
    assert payload["registered"] == 132
    assert payload["count"] == 1
    # 1 read out of 132 is a shortfall the page can state; without the field a
    # page would print "1 of 1" and call it the network.
    assert payload["registered"] > payload["count"]


def test_a_scan_that_named_its_subnets_claims_no_denominator():
    payload = __import__("json").loads(scan.render_scan_json([_profile()]))
    assert payload["registered"] is None


def test_both_scan_renderers_state_the_registry_they_read_from():
    profiles = [_profile(1), _profile(2)]
    # 2 reads of a 132-subnet registry is a shortfall the sentence says; before
    # this the table said "2 subnets" and a reader had no way to see the other
    # 130, which is the defect the JSON payload had already stopped making.
    assert "2 of 132 subnets the chain listed" in scan.render_scan(
        profiles, color=False, registered=132
    )
    assert "2 of 132 subnets the chain listed" in scan.render_scan_markdown(
        profiles, registered=132
    )


def test_both_scan_renderers_refuse_a_ratio_they_did_not_measure():
    profiles = [_profile(1)]
    for text in (
        scan.render_scan(profiles, color=False),
        scan.render_scan_markdown(profiles),
    ):
        assert "1 subnet," in text
        assert "of 1 subnets" not in text
        # 0 means "not recorded", and "1 of 0" is a number nobody measured.
        assert "of 0" not in text


def test_scan_full_network_lists_everything_and_passes_the_registry(
    tmp_path, monkeypatch, capsys
):
    from assay import cli

    seen: dict = {}
    monkeypatch.setattr(
        scan, "list_subnets", lambda **kw: scan.SubnetList(netuids=(1, 2), registered=2)
    )

    def fake_scan(netuids, **kw):
        seen["netuids"] = list(netuids)
        return [_profile(n) for n in netuids]

    monkeypatch.setattr(scan, "scan", fake_scan)
    out = tmp_path / "scan.json"
    rc = cli.main(["scan", "--full-network", "-f", "json", "-o", str(out)])

    assert rc == 0
    assert seen["netuids"] == [1, 2]
    payload = __import__("json").loads(out.read_text())
    assert payload["registered"] == 2


def test_scan_refuses_two_ways_to_choose_the_set(capsys):
    from assay import cli

    rc = cli.main(["scan", "--full-network", "--top", "8"])
    assert rc == 2
    assert "two ways" in capsys.readouterr().err


def test_the_scan_export_the_cli_writes_carries_the_denominator(
    tmp_path, monkeypatch
):
    """The registry reaches the page through the CLI, not only the renderer."""
    from assay import cli

    monkeypatch.setattr(
        scan, "list_subnets", lambda **kw: scan.SubnetList(netuids=(1, 2), registered=132)
    )
    monkeypatch.setattr(
        scan, "scan", lambda netuids, **kw: [_profile(n) for n in netuids]
    )
    out = tmp_path / "scan.md"
    assert cli.main(["scan", "--full-network", "-f", "markdown", "-o", str(out)]) == 0

    assert "2 of 132 subnets the chain listed" in out.read_text()
