"""History — record what a subnet looked like, so it can be compared to now.

A scan is a snapshot. A snapshot answers "what does this subnet look like"; it
cannot answer "is it getting better or worse", which is the question anyone
deciding whether to depend on a subnet actually has.

This module is deliberately boring: an append-only JSONL log per subnet, one
line per observation. No database, no schema migration, no service. It is
readable with ``tail``, greppable, and trivially portable — which matters more
than efficiency at the volume this will ever see.

What the trend answers, and what it does not
--------------------------------------------

Answers:

  - Is the number of **paid** miners growing or shrinking?
  - Is the top-1 share rising (capture) or falling (diversification)?
  - Are the same UIDs earning each period, or is the paid set turning over?

Does not answer — and the report must never imply otherwise:

  - Whether the subnet will be worth anything.
  - Whether a shrinking paid set means the mechanism is broken. It can equally
    mean the commodity became cheaper to produce and fewer operators are needed.
  - Anything at all from a single observation. A trend needs at least two
    points, and a *meaningful* trend needs several weeks apart.
"""

from __future__ import annotations

import json
import threading
import time
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable, Sequence

from . import __version__
from .live import MetagraphSnapshot
from .scan import SubnetProfile, profile_from_snapshot

DEFAULT_STORE = Path.home() / ".cache" / "assay" / "history"

#: A trend needs two points. A *readable* trend needs this many.
MIN_POINTS_FOR_TREND = 3

#: How many miners must be paid before a top-1 share measures anything.
#:
#: Not a tolerance, and not a chosen constant — this is where the quantity
#: stops being forced by arithmetic. ``top1_of_earning`` is the largest paid
#: miner's share of the paid set, so at the two sizes below two it is fixed
#: before the chain is read: with nobody paid the profile records 0.0, and with
#: exactly one miner paid that miner holds 1.0 because there is nobody else.
#: Both values are computed correctly and neither is an observation about
#: concentration. A share is only read off a set of two or more.
#:
#: On 2026-12-01 the report printed ``0.0%–100.0%`` as netuid 14's "lowest and
#: highest share seen" across five reads. Neither end was a share of anything:
#: the low end was a read with zero paid miners, the high end a read with one.
MIN_PAID_FOR_SHARE = 2


#: A subnet that paid miners earlier in the window and paid none at the last
#: read, while still holding registered miners. Not a threshold: the quantity is
#: zero or it is not, and the guard is that the read itself succeeded — a read
#: that came back with no neurons is not a subnet that pays nobody, which is the
#: distinction 0.9.33 exists to keep.
#:
#: The distinction it draws is the one the table could not: on 2026-12-02 netuid
#: 2 read ``3 · 3 · 2 · 2 · 10 · 0`` paid miners, so the window's Δ was ``-3``
#: and the row carried the same label as netuid 18 falling 33 → 32. The largest
#: structural event in the panel — ten paid miners to none, 249 still registered,
#: every unit of emission going to validators — printed as a rounding step.
STOPPED_PAYING = "stopped paying miners"


@dataclass(frozen=True, slots=True)
class Observation:
    """One subnet, one moment."""

    netuid: int
    ts: float
    block: int | None
    name: str

    registered_miners: int
    validators: int
    earning_miners: int
    earning_fraction: float
    earning_gini: float
    top1_of_earning: float
    incentive_gini_all: float
    #: uids that earned, sorted — lets the report compute turnover
    earning_uids: tuple[int, ...] = ()

    #: Which chain the read came from — ``finney``, ``test``, or whatever the
    #: caller passed to ``--network``.
    #:
    #: Empty means "not recorded", not "unknown, therefore mainnet". Rows
    #: written before 0.9.13 have no such key, and a block number on its own
    #: names a state on *some* chain: 9,604,793 exists on finney and on test
    #: independently. A citation that says "block 9,604,793" without the chain
    #: in front of it asks the reader to trust which one we meant. So the field
    #: is admitted as missing rather than backfilled — the store is the record,
    #: and it did not record it.
    network: str = ""

    #: How many non-root subnets the chain listed when this pass ranked its
    #: panel — the denominator a coverage claim needs, recorded with the reads
    #: because nothing else in the store can recover it. A pass that read named
    #: netuids never ranked the registry, and rows written before 0.9.47 have no
    #: such key: both are 0, which means "not recorded", never "the network was
    #: empty". Counted before any size cut-off, so 130 of 131 is visible as a
    #: shortfall instead of passing for the whole network.
    network_subnets: int = 0

    @classmethod
    def from_snapshot(
        cls, snapshot: MetagraphSnapshot, *, network_subnets: int = 0
    ) -> "Observation":
        profile: SubnetProfile = profile_from_snapshot(snapshot)
        earning = sorted(n.uid for n in snapshot.miners if n.incentive > 0)
        return cls(
            netuid=snapshot.netuid,
            ts=time.time(),
            block=snapshot.block,
            network=getattr(snapshot, "network", "") or "",
            name=snapshot.name,
            registered_miners=profile.registered_miners,
            validators=profile.validators,
            earning_miners=profile.earning_miners,
            earning_fraction=profile.earning_fraction,
            earning_gini=profile.earning_gini,
            top1_of_earning=profile.top1_of_earning,
            incentive_gini_all=profile.incentive_gini,
            earning_uids=tuple(earning),
            network_subnets=network_subnets,
        )

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Observation":
        return cls(
            netuid=int(d["netuid"]),
            ts=float(d["ts"]),
            block=d.get("block"),
            name=d.get("name", ""),
            registered_miners=int(d["registered_miners"]),
            validators=int(d["validators"]),
            earning_miners=int(d["earning_miners"]),
            earning_fraction=float(d["earning_fraction"]),
            earning_gini=float(d["earning_gini"]),
            top1_of_earning=float(d["top1_of_earning"]),
            incentive_gini_all=float(d.get("incentive_gini_all", 0.0)),
            earning_uids=tuple(int(u) for u in d.get("earning_uids", [])),
            network=str(d.get("network", "") or ""),
            network_subnets=int(d.get("network_subnets", 0) or 0),
        )


# ---------------------------------------------------------------------------
# store
# ---------------------------------------------------------------------------


def _path_for(netuid: int, store: Path) -> Path:
    return store / f"netuid-{netuid:03d}.jsonl"


def record(
    observations: Iterable[Observation],
    *,
    store: Path | None = None,
    min_interval: float = 60 * 30,
) -> int:
    """Append observations. Skips a subnet observed too recently.

    ``min_interval`` exists so that running ``history`` twice in an afternoon
    does not manufacture a flat trend out of two points twenty minutes apart.
    """
    store = store or DEFAULT_STORE
    store.mkdir(parents=True, exist_ok=True)
    written = 0

    for obs in observations:
        path = _path_for(obs.netuid, store)
        latest = latest_observation(obs.netuid, store=store)
        if latest is not None and (obs.ts - latest.ts) < min_interval:
            continue
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(asdict(obs), ensure_ascii=False) + "\n")
        written += 1
    return written


#: One stalled socket must not cost the whole pass. Measured 2026-12-03: a
#: `--record --top 130` run read 106 subnets and then stopped at netuid 123 and
#: never returned — a websocket the proxy had reset, an exception raised inside an
#: asyncio callback, and a synchronous read that waits forever. The old code
#: wrote the pass only after the loop finished, so all 106 good reads were lost
#: with the one bad one. Two consequences, both implemented here rather than in
#: the caller: every read gets a deadline, and every success is handed over at the
#: moment it lands.
FETCH_TIMEOUT_SECONDS = 75.0

#: The ladder `scan` already uses for reads it loses to rate limiting.
#: Recording shares it so "unread" means "tried three times", not "tried once".
RETRY_PAUSES = (2.0, 6.0, 15.0)


def _reason(exc: BaseException) -> str:
    """One line, so 130 failures print as 130 lines rather than a stack each."""
    first = str(exc).strip().splitlines()
    return (first[0] if first else type(exc).__name__)[:160]


def _fetch_with_deadline(fetch, netuid: int, *, network: str, timeout: float):
    """Run one fetch under a deadline; a hung socket returns instead of stalling.

    A thread rather than a signal handler: the read blocks inside a websocket
    library that owns its own event loop, and a deadline that can only fire in
    the main thread would also fire while the writer is mid-append. The thread is
    a daemon, so a read that never returns cannot keep the process alive either.
    """
    box: dict[str, Any] = {}

    def work() -> None:
        try:
            box["snap"] = fetch(netuid, network=network, use_cache=True)
        except BaseException as exc:  # noqa: BLE001 — reported, never swallowed silently
            box["error"] = exc

    thread = threading.Thread(target=work, name=f"assay-read-{netuid}", daemon=True)
    thread.start()
    thread.join(timeout)
    if thread.is_alive():
        raise TimeoutError(f"no answer after {timeout:.0f}s")
    if "error" in box:
        raise box["error"]
    if "snap" not in box:
        raise TimeoutError("the read returned nothing")
    return box["snap"]


def collect_observations(
    netuids: Sequence[int],
    *,
    network: str = "finney",
    fetch=None,
    on_observation=None,
    pauses: Sequence[float] = RETRY_PAUSES,
    timeout: float = FETCH_TIMEOUT_SECONDS,
    sleep=time.sleep,
    network_subnets: int = 0,
) -> tuple[int, dict[int, str]]:
    """Read every netuid, retry what failed, hand each success over immediately.

    Returns ``(accepted, unread)``. ``unread`` maps netuid -> one-line reason and
    is empty only when every requested subnet was read. The caller decides what a
    partial pass means; this function never claims a subnet it did not read.

    ``network_subnets`` is the registry size the caller ranked this pass from; it
    is stamped on every observation so the report can say what fraction of the
    network the pass covered.

    ``fetch`` and ``sleep`` are injectable so the retry ladder can be tested
    without a chain and without waiting fifteen seconds.
    """
    if fetch is None:
        from .live import fetch_metagraph as fetch

    pending = list(dict.fromkeys(netuids))
    unread: dict[int, str] = {}
    accepted = 0

    for round_index in range(len(pauses) + 1):
        if not pending:
            break
        if round_index:
            sleep(pauses[round_index - 1])
        still: list[int] = []
        for netuid in pending:
            try:
                snap = _fetch_with_deadline(fetch, netuid, network=network, timeout=timeout)
            except Exception as exc:  # noqa: BLE001 — collected, then summarised
                unread[netuid] = _reason(exc)
                still.append(netuid)
                continue
            unread.pop(netuid, None)
            accepted += 1
            if on_observation is not None:
                on_observation(
                    Observation.from_snapshot(snap, network_subnets=network_subnets)
                )
        pending = still

    return accepted, unread


def load(netuid: int, *, store: Path | None = None) -> list[Observation]:
    store = store or DEFAULT_STORE
    path = _path_for(netuid, store)
    if not path.is_file():
        return []
    out: list[Observation] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            out.append(Observation.from_dict(json.loads(line)))
        except Exception:
            continue  # a torn line should not poison the whole file
    out.sort(key=lambda o: o.ts)
    return out


def latest_observation(netuid: int, *, store: Path | None = None) -> Observation | None:
    series = load(netuid, store=store)
    return series[-1] if series else None


def available_netuids(*, store: Path | None = None) -> list[int]:
    store = store or DEFAULT_STORE
    if not store.is_dir():
        return []
    out: list[int] = []
    for p in sorted(store.glob("netuid-*.jsonl")):
        try:
            out.append(int(p.stem.split("-")[1]))
        except (IndexError, ValueError):
            continue
    return out


# ---------------------------------------------------------------------------
# the panel
# ---------------------------------------------------------------------------

#: Two observations belong to the same recording pass when they were taken
#: within this many seconds. One pass reads ~30 metagraphs over a few minutes;
#: consecutive passes are twelve hours apart, so the two never meet, and a pass
#: that stalled halfway is still one pass rather than two.
PASS_GAP_SECONDS = 20 * 60


@dataclass(frozen=True, slots=True)
class Pass:
    """One recording run — every observation taken inside one stretch of time."""

    first_ts: float
    last_ts: float
    netuids: tuple[int, ...]

    @property
    def size(self) -> int:
        return len(self.netuids)


@dataclass(frozen=True, slots=True)
class PanelGap:
    """A subnet the store holds that was not in every pass."""

    netuid: int
    name: str
    present: int
    total: int
    first_ts: float = 0.0


@dataclass(frozen=True, slots=True)
class PassWindow:
    """The stretch of chain the full passes cover — the panel's own window.

    The store's window and the panel's are not the same number, and the report
    printed the store's while calling it coverage. On 2026-12-01 the store began
    23 hours before the panel's first pass, because one record taken before the
    panel was set read two subnets; every full pass covers 2.0 days, the store
    2.8. A citation of "the window" needs to know which one it is citing.
    """

    first_ts: float
    last_ts: float
    reads: int
    block_lo: int | None = None
    block_hi: int | None = None

    @property
    def days(self) -> float:
        return (self.last_ts - self.first_ts) / 86400.0


@dataclass(frozen=True, slots=True)
class Panel:
    """Which subnets this store holds, and how steadily it has held them.

    The recorder is called with ``--top N``, so the set is re-ranked by
    registered size on every pass. That is a defensible way to choose a panel —
    it is a size rule, not a judgement about which subnets deserve attention —
    but it means membership is **not** fixed. A report that stays silent about
    that is claiming a stability it does not have, and the first question a
    stranger asks about a panel is exactly this one.
    """

    passes: tuple[Pass, ...]
    members: int
    steady: int
    #: subnets read on some full passes but not all of them
    gaps: tuple[PanelGap, ...]
    #: subnets in the store that no full pass ever read — a one-off record
    strays: tuple[PanelGap, ...]
    #: passes narrower than the panel: earlier records, before the panel was set
    partial: tuple[Pass, ...] = ()
    #: what the full passes alone cover, in time and in blocks
    window: PassWindow | None = None
    #: non-root subnets the chain listed when the newest full pass ranked the
    #: panel. 0 when no pass recorded it — a claim about the network's size is
    #: then absent, not assumed to equal the panel.
    registered_at_last_pass: int = 0

    @property
    def uncovered(self) -> int:
        """Listed subnets the newest pass did not read. 0 when unrecorded."""
        if self.registered_at_last_pass <= 0:
            return 0
        return max(0, self.registered_at_last_pass - self.panel_size)

    def coverage(self) -> str | None:
        """``"130 of 131"`` — or None when no pass recorded the registry size.

        The ratio is the panel against the registry it was drawn from, not the
        store against anything: a store can hold a subnet no full pass read, and
        calling that coverage would count a stray as part of the panel.
        """
        if self.registered_at_last_pass <= 0 or not self.n_passes:
            return None
        return f"{self.panel_size} of {self.registered_at_last_pass}"

    @property
    def n_passes(self) -> int:
        return len(self.passes)

    @property
    def full_passes(self) -> tuple[Pass, ...]:
        """Passes that read a whole panel: every subnet the widest pass read.

        The store can hold ad-hoc records — one netuid, once, before the panel
        was set — and counting those as panel passes would report a stable panel
        as one that loses thirty members out of thirty-one.

        Deliberately the widest pass *in the store*, which means the count
        restarts when the network grows (2026-12-04: 132 subnets where the five
        passes before it read 130). The alternative — a pass that was the widest
        of its time — reads nicely and claims more than the store knows: those
        130 reads happened when the chain already listed 131, so calling them
        whole-network passes is the SN86 shortfall again, in the flattering
        direction. A page may say "one pass of the 132 the chain lists today";
        it may not say five passes of the network.
        """
        size = self.panel_size
        full = tuple(p for p in self.passes if p.size == size)
        return full or self.passes

    @property
    def n_full_passes(self) -> int:
        return len(self.full_passes)

    @property
    def panel_size(self) -> int:
        """What one whole panel read: the largest pass in the store.

        Deliberately not the mode. A panel that grows would have its newest,
        largest pass called an outlier and its oldest members called strays;
        the widest pass is the one that read the whole set, and every narrower
        one is a record of part of it. The count of those is disclosed rather
        than hidden, so a store where every pass was partial says so.
        """
        return max((p.size for p in self.passes), default=0)

    @property
    def settled(self) -> bool:
        """True when every pass read the same number of subnets."""
        return len({p.size for p in self.passes}) <= 1

    @property
    def full_reads(self) -> int:
        """Reads that fall inside a full pass — the panel's own evidence."""
        return self.n_full_passes * self.panel_size

    @property
    def partial_reads(self) -> int:
        """Reads taken outside every full pass."""
        return sum(p.size for p in self.partial)

    @property
    def newest_members(self) -> tuple[int, ...]:
        """The subnets the newest full pass read — the panel as it stands."""
        return self.full_passes[-1].netuids

    @property
    def partial_netuids(self) -> tuple[int, ...]:
        """Every subnet an earlier, narrower record read, in netuid order."""
        seen: set[int] = set()
        for p in self.partial:
            seen.update(p.netuids)
        return tuple(sorted(seen))


def _stamped(*, store: Path | None = None) -> list[tuple[float, int]]:
    """Every read in the store as ``(ts, netuid)``, oldest first."""
    store = store or DEFAULT_STORE
    stamped: list[tuple[float, int]] = []
    for netuid in available_netuids(store=store):
        for obs in load(netuid, store=store):
            stamped.append((obs.ts, netuid))
    stamped.sort()
    return stamped


def _grouped(
    stamped: Sequence[tuple[float, int]], gap: float
) -> list[list[tuple[float, int]]]:
    """Split time-ordered reads into passes at every gap wider than ``gap``.

    One rule, in one place: the report's pass count, the panel's window and the
    CSV's ``pass`` column all come from here, so they cannot disagree about
    where a pass ends.
    """
    out: list[list[tuple[float, int]]] = []
    for ts, netuid in stamped:
        if out and ts - out[-1][-1][0] <= gap:
            out[-1].append((ts, netuid))
        else:
            out.append([(ts, netuid)])
    return out


def passes(*, store: Path | None = None, gap: float = PASS_GAP_SECONDS) -> list[Pass]:
    """Group the whole store into recording passes, oldest first.

    Reads every file once. At the volume this store will ever see that is
    cheaper than maintaining an index that could disagree with the files.
    """
    return [
        Pass(
            group[0][0],
            group[-1][0],
            tuple(sorted({netuid for _, netuid in group})),
        )
        for group in _grouped(_stamped(store=store or DEFAULT_STORE), gap)
    ]


def pass_numbers(
    *, store: Path | None = None, gap: float = PASS_GAP_SECONDS
) -> dict[tuple[int, float], int]:
    """Which pass each read belongs to, numbered from 1 in time order.

    The CSV writes this beside every row. The grouping is not recoverable from
    the file otherwise: ``observed_at_utc`` is rounded to the minute and the
    rule that separates two passes is a constant in this module, so a reader
    holding only the rows would have to invent a threshold to get the report's
    "6 full passes" back. A file that states the grouping ends that.
    """
    numbers: dict[tuple[int, float], int] = {}
    for index, group in enumerate(
        _grouped(_stamped(store=store or DEFAULT_STORE), gap), 1
    ):
        for ts, netuid in group:
            numbers[(netuid, ts)] = index
    return numbers


def panel(*, store: Path | None = None) -> Panel:
    """The panel as recorded: pass count, steady members, and who came and went."""
    store = store or DEFAULT_STORE
    runs = passes(store=store)
    if not runs:
        return Panel(passes=(), members=0, steady=0, gaps=(), strays=())

    panel_size = max(p.size for p in runs)
    full = tuple(p for p in runs if p.size == panel_size) or tuple(runs)

    seen: dict[int, int] = {}
    names: dict[int, str] = {}
    first_seen: dict[int, float] = {}
    registered = 0
    newest = full[-1]
    for netuid in available_netuids(store=store):
        series = load(netuid, store=store)
        if not series:
            continue
        seen[netuid] = sum(1 for p in full if netuid in p.netuids)
        names[netuid] = series[-1].name or series[0].name
        first_seen[netuid] = series[0].ts
        # The newest pass's own registry reading. Every read inside one pass
        # shares it (the list is taken once, before the reads), so the maximum
        # over that pass is that reading and not a composite of two.
        for obs in series:
            if newest.first_ts <= obs.ts <= newest.last_ts:
                registered = max(registered, obs.network_subnets)

    gaps: list[PanelGap] = []
    strays: list[PanelGap] = []
    for netuid, present in sorted(seen.items(), key=lambda kv: (kv[1], kv[0])):
        entry = PanelGap(
            netuid, names.get(netuid, ""), present, len(full), first_seen.get(netuid, 0.0)
        )
        if present == 0:
            strays.append(entry)
        elif present != len(full):
            gaps.append(entry)

    partial = tuple(p for p in runs if p.size != panel_size)
    return Panel(
        passes=tuple(runs),
        members=len(seen),
        steady=len(seen) - len(gaps) - len(strays),
        gaps=tuple(gaps),
        strays=tuple(strays),
        partial=partial,
        window=pass_window(full, store=store),
        registered_at_last_pass=registered,
    )


def pass_window(runs: Sequence[Pass], *, store: Path | None = None) -> PassWindow | None:
    """What a set of passes covers, in time and in blocks.

    A pass carries the stretch of time it took, not the reads themselves, so the
    reads are matched back to it by timestamp: a panel subnet read six times has
    five reads inside the passes and one outside, and averaging the ends would
    silently credit the panel with the one that is not its evidence.

    Returns None when a set of passes matched no read at all.
    """
    store = store or DEFAULT_STORE
    if not runs:
        return None
    spans = [(p.first_ts, p.last_ts) for p in runs]
    first: float | None = None
    last: float | None = None
    reads = 0
    blocks: list[int] = []
    for netuid in available_netuids(store=store):
        for obs in load(netuid, store=store):
            if not any(lo <= obs.ts <= hi for lo, hi in spans):
                continue
            reads += 1
            first = obs.ts if first is None else min(first, obs.ts)
            last = obs.ts if last is None else max(last, obs.ts)
            if obs.block is not None:
                blocks.append(obs.block)
    if first is None or last is None:
        return None
    return PassWindow(
        first_ts=first,
        last_ts=last,
        reads=reads,
        block_lo=min(blocks) if blocks else None,
        block_hi=max(blocks) if blocks else None,
    )


def coverage_line(p: Panel | None, store_subnets: int) -> str:
    """The Coverage bullet: how much of the network this store holds.

    One function for the markdown page and the HTML page, because the number a
    reader cites has to be the same one in both — and because "130 subnets
    recorded" is not a coverage claim. It is a store count, and printed alone it
    invites the reader to assume the network is 130. The denominator is the
    registry the newest pass ranked, recorded with the reads, so this line is
    either a ratio or a plain count that admits it has no denominator.
    """
    ratio = p.coverage() if p is not None else None
    if ratio is None:
        return f"- **{store_subnets}** subnets recorded"
    if p.uncovered:
        _spare = "subnet" if p.uncovered == 1 else "subnets"
        return (
            f"- **{ratio}** subnets the chain listed at the newest pass — "
            f"{p.uncovered} {_spare} not read in it"
        )
    # The ratio alone. The paragraph below says what it means; saying it here too
    # put the same sentence twice on one page.
    return f"- **{ratio}** subnets the chain listed at the newest pass"


def panel_paragraphs(p: Panel) -> list[str]:
    """Plain sentences describing the panel, for either renderer to wrap.

    Kept as text rather than markup so the markdown report and the HTML page
    cannot say different things about the same store.
    """
    if not p.n_passes:
        return []

    n_full = p.n_full_passes
    coverage = p.coverage()
    out = [
        "Which subnets these are: the registered subnets with the most neurons "
        "on the chain — netuid 0, the root, excluded — "
        f"{p.panel_size} of them at the newest pass. The ranking is size, not "
        "anything this project thinks looks interesting, and the same rule picks "
        "the panel on every pass."
    ]
    if coverage is None:
        # Not the same as "the network is the panel". Before 0.9.47 nothing
        # recorded how many subnets the chain listed, and a store that cannot
        # state its denominator must not be read as covering all of it.
        out.append(
            "No pass has yet recorded how many subnets the chain listed, so the "
            "panel is not claimed to be the whole network — only as large as the "
            "largest pass in this store."
        )
    elif p.uncovered:
        _spare = "subnet" if p.uncovered == 1 else "subnets"
        out.append(
            f"The chain listed {p.registered_at_last_pass} non-root subnets when "
            f"that pass ranked the panel, so {p.uncovered} {_spare} "
            f"{'is' if p.uncovered == 1 else 'are'} not in it — recorded as a "
            "shortfall rather than rounded up to the network."
        )
    else:
        out.append(
            f"The chain listed {p.registered_at_last_pass} non-root subnets when "
            "that pass ranked the panel, and the panel is all of them: this store "
            "covers the whole network as the chain reported it."
        )

    lines = []
    if p.gaps:
        listed = ", ".join(
            f"{g.netuid} ({g.name or '—'}, {g.present} of {g.total})" for g in p.gaps
        )
        lines.append(
            f"The ranking is re-taken each pass, so membership can shift. Of the "
            f"{p.steady + len(p.gaps)} subnets the full passes cover, {p.steady} "
            f"were read on all {n_full} of them; these were not: {listed}."
        )
    else:
        lines.append(
            f"All {p.steady} subnets were read on every one of the "
            f"{_full_passes(n_full)} — the panel has not lost or gained a member."
        )
    if p.strays:
        listed = ", ".join(
            f"{g.netuid} ({g.name or '—'}, once, {_iso_utc(g.first_ts)})"
            for g in p.strays
        )
        if len(p.strays) == 1:
            head = "One more subnet is"
            tail = "That is an ad-hoc record"
            why = "which is why Coverage lists it with a point count and no reading."
        else:
            head = f"A further {len(p.strays)} subnets are"
            tail = "Those are ad-hoc records"
            why = "which is why Coverage lists them with a point count and no reading."
        lines.append(
            f"{head} in the store without a full pass behind it: {listed}. "
            f"{tail} taken before the panel was set, not a member of it — {why}"
        )
    if p.partial:
        # The ad-hoc record is not only a stray: it read panel members too, and
        # that is the whole reason one series reaches further back than any full
        # pass. Naming the members keeps "the store's window" and "the panel's
        # window" from being read as the same number.
        members = tuple(n for n in p.partial_netuids if all(n != s.netuid for s in p.strays))
        if members:
            _one = len(members) == 1
            # A handful is worth naming; a whole panel is not. An earlier
            # version printed all 130 names inside the sentence a reader uses to
            # decide whether the page is worth reading — the same mistake the
            # Coverage section had already made and fixed for thin subnets.
            if len(members) <= 8:
                named = ", ".join(str(n) for n in members)
            else:
                # A whole panel inside a sentence is not readable, and the
                # reader's question is the opposite one: which members this
                # record missed, because that is what the newer series are.
                seen = set(members)
                missing = [n for n in p.newest_members if n not in seen]
                named = (
                    f"all but {', '.join(str(n) for n in missing)}"
                    if len(missing) <= 8
                    else f"{len(members)} of the {p.panel_size} panel members"
                )
            earlier = p.partial[0].first_ts < p.full_passes[0].first_ts
            where = (
                f"so {'that series starts' if _one else 'those series start'} "
                "before the panel's first pass"
                if earlier
                else "after the panel's last pass"
            )
            _howmany = (
                "One earlier record, narrower than the panel, also read"
                if len(p.partial) == 1
                else f"{len(p.partial)} earlier records, narrower than the panel, "
                "also read"
            )
            _which = "this record" if len(p.partial) == 1 else "these records"
            lines.append(
                f"{_howmany} "
                f"{'1 panel member' if _one else f'{len(members)} panel members'}"
                f" ({named}), {where}. The panel's "
                "own window is the full-pass one under Coverage; the store's is "
                f"the wider number, and the difference is {_which}."
            )
    lines.append(
        "A subnet that leaves the top set stops being observed until it returns. "
        "It stays in the store and is counted here rather than being dropped, "
        "because a panel that silently discards its dropouts is not a "
        "longitudinal record."
    )
    out.extend(lines)
    return out


# ---------------------------------------------------------------------------
# trend
# ---------------------------------------------------------------------------



#: The directions that count as "narrowing" and "widening" for reversal detection.
#: These are the label strings ``_reading_of`` can return; a reversal is one
#: family appearing before the other in the same series.
_NARROWING = frozenset(
    {
        "supply base narrowing on both measures",
        "supply base narrowing",
        "fewer paid miners",
        "more concentrated",
        # A paid set that empties is the extreme of the same direction. It is
        # produced by ``Trend.reading``, never by ``_reading_of`` — a prefix of a
        # series has no last read to be zero at — so listing it here changes
        # which reversals are detected, not how prefixes are labelled.
        STOPPED_PAYING,
    }
)
_WIDENING = frozenset(
    {
        "supply base widening",
        "less concentrated",
    }
)


#: How far top-1 has to move between the first and last read before the report
#: prints a direction instead of a flat share. Share units, so 0.10 is ten
#: points of the paid set.
#:
#: Two numbers, not one, and they are not the same size: a rise has to clear ten
#: points, a fall two. Neither comes from a subnet's source — no subnet defines
#: what *more concentrated* means — so these are the report's own line for when
#: the word is worth printing. That is a different thing from the thresholds
#: `check` and `scan` use, which must come from the mechanism under test.
#:
#: They were two literals inside ``_reading_of`` until 0.9.32, and no page
#: stated them: netuid 24 printed ``+2.5%`` beside "fewer paid miners" with
#: nothing to tell a reader that 2.5 points sits below the rise band, and the
#: 0.9.12 entry claims the project refuses to choose such a tolerance at all.
#: ``direction_band_sentence()`` prints them on both report pages, and a test
#: pins that prose to these values so retuning one cannot leave the other
#: behind.
TOP1_RISE_BAND = 0.10
TOP1_FALL_BAND = 0.02


def direction_band_sentence() -> str:
    """The band, in words, for a page that prints the labels it decides.

    Written once here because both renderers print it — the same reason
    ``unchanged_sentences`` lives in this module. Numbers are formatted from the
    constants, so a reader is told the rule the code actually applies.
    """
    rise = f"{TOP1_RISE_BAND * 100:.0f}"
    fall = f"{TOP1_FALL_BAND * 100:.0f}"
    return (
        "A word for the direction is only printed when top-1 moves by more than "
        f"**{rise} points** between the first and last read, or by more than "
        f"**{fall} points** the other way; a smaller movement prints as no "
        "direction, and the Δ beside it is still the measured change. The two "
        "bands are not the same size, and neither is read from a subnet's code "
        "— no subnet defines what \"more concentrated\" means, so this is the "
        "report's own line for when the word is worth printing, stated here so "
        "a label can be checked against the numbers next to it. Every read is "
        "in the CSV for a reader who would draw that line somewhere else."
    )


def _is_narrowing(reading: str) -> bool | None:
    """Which family a label belongs to, or None when it belongs to neither."""
    if reading in _NARROWING:
        return True
    if reading in _WIDENING:
        return False
    return None


def _reading_of(
    paid_then: int, paid_now: int, top1_then: float, top1_now: float
) -> str | None:
    """The label for one window, computed from four numbers.

    Extracted from ``Trend.reading`` so the reversal check can ask what an
    earlier prefix of the same series would have said, without building a Trend
    for every prefix. The classification is identical — same boundaries, same
    order of tests — because a reversal computed by a second implementation would
    be a second definition of "narrowing", and the two would eventually disagree.
    """
    more_miners = paid_now - paid_then > 0
    fewer_miners = paid_now - paid_then < 0
    delta = top1_now - top1_then

    more_concentrated = delta > TOP1_RISE_BAND
    less_concentrated = delta < -TOP1_FALL_BAND

    if more_miners and more_concentrated:
        return "mixed — more miners, but more concentrated"
    if fewer_miners and more_concentrated:
        return "supply base narrowing on both measures"
    if more_miners and less_concentrated:
        return "supply base widening"
    if fewer_miners:
        return "fewer paid miners"
    if more_concentrated:
        return "more concentrated"
    if less_concentrated:
        return "less concentrated"
    return None



@dataclass(frozen=True, slots=True)
class Trend:
    netuid: int
    name: str
    points: int
    span_days: float

    first_ts: float
    last_ts: float

    earning_now: int
    earning_then: int
    top1_now: float
    top1_then: float
    gini_now: float
    gini_then: float

    #: how many uids were earning at both ends
    retained_uids: int
    #: how many are new since the first observation
    new_uids: int

    #: The extremes of top-1 across every read in the window, not just the two
    #: ends. The report shows first → last because that is the direction, but on
    #: this window three subnets read a top-1 outside the interval their own
    #: endpoints describe — netuid 28 went 22.7% → 20.8% while passing through
    #: 10.4% and 45.4%. Two of four points cannot say whether a window was
    #: smooth, and a delta that hides a 35-point swing is not a small omission.
    #: No threshold decides anything here: the column is a measured min and max.
    top1_min: float
    top1_max: float

    #: The paid-set extremes across the window. Two uses: the report's range
    #: column, and one claim it was making without them — six subnets sat under
    #: "Unchanged" that paid no miner on any read. A subnet where nobody earns
    #: has no payout structure to hold; "stable" is true of its endpoints and
    #: says the wrong thing about the subnet.
    earning_min: int
    earning_max: int

    #: Miners registered at the last read. Carried for one purpose: to tell a
    #: subnet that stopped paying its miners from a read that came back empty.
    #: ``earning_now == 0`` is true of both, and 0.9.33 exists because a read with
    #: no neurons was served back as a subnet that pays nobody. A zero paid count
    #: beside a non-zero registered count is a fact about the payout; beside a
    #: zero it is a fact about the read.
    registered_now: int = 0

    #: The block heights at the two ends, when the node reported them. A
    #: timestamp says when this machine's clock thought the read happened; a
    #: block number says which state of the chain was read, and anyone with a
    #: node can return to it. The report states its window in both, because only
    #: one of the two is checkable by a stranger.
    block_then: int | None = None
    block_now: int | None = None

    #: The paid-set count at every read, in order. The table prints two of them
    #: (first and last) and their difference, which is the number a reader will
    #: quote — and which says nothing about how many reads that difference is
    #: made of. ``978 → 867`` can be a fall spread over four reads or the gap
    #: between two samples of a count that never repeats; the page showed the
    #: same ``-111`` either way, so the reads are printed instead of a verdict
    #: about them. Not a summary metric: no threshold decides anything here, and
    #: a reader can check every value against the CSV.
    paid_series: tuple[int, ...] = ()

    #: top-1 at every read, in the same order as ``paid_series``. Carried so the
    #: range column can drop the reads where the share was forced by the set
    #: size — a filter on the pair (paid, top-1) needs both, and the paid count
    #: alone cannot say which end of the range came from a set of one.
    top1_series: tuple[float, ...] = ()

    @property
    def enough_points(self) -> bool:
        return self.points >= MIN_POINTS_FOR_TREND

    @property
    def reversal(self) -> tuple[str, int, str] | None:
        """An earlier read whose direction is the opposite of the window's.

        The point of a series is that a single read cannot answer "which way is
        this going" — and the sharpest evidence of that is a subnet where an
        earlier read answers it *wrong*.

        netuid 2 read 3 · 3 · 2 · 2 · 10 paid miners across five passes. Read at
        the third pass it looked like a supply base narrowing: fewer miners, the
        top share up from 33.6% to 50.5%. Two passes later it is widening, the top
        share down to 12.4%. Both readings were correct about the readings they
        were computed from. Only the series says which one survived.

        Returns ``(earlier_reading, points_at_that_read, final_reading)``, or
        ``None`` when no intermediate read contradicts the window. Not a
        threshold: a narrowing and a widening are defined labels, and the check is
        whether one appears before the other.
        """
        # Both series are needed: the label is a function of the count *and* the
        # share, and a Trend built by hand in a test may carry one without the
        # other.
        if (
            not self.enough_points
            or len(self.paid_series) < 3
            or len(self.top1_series) != len(self.paid_series)
        ):
            return None

        final = self.reading
        if final == "stable over this window":
            return None
        final_narrowing = _is_narrowing(final)
        if final_narrowing is None:
            return None

        # Walk the intermediate prefixes: a prefix that ends before the last read
        # and labels the opposite direction is a reversal the window has already
        # resolved.
        for cut in range(MIN_POINTS_FOR_TREND - 1, len(self.paid_series) - 1):
            head_paid = self.paid_series[: cut + 1]
            head_top1 = self.top1_series[: cut + 1]
            earlier = _reading_of(
                head_paid[0], head_paid[-1], head_top1[0], head_top1[-1]
            )
            if earlier is None or earlier == "stable over this window":
                continue
            narrowing = _is_narrowing(earlier)
            if narrowing is not None and narrowing != final_narrowing:
                return (earlier, cut + 1, final)
        return None

    @property
    def top1_then_share(self) -> float | None:
        """The first read's top-1, or ``None`` where no share could exist.

        ``None`` is not a missing value: it is the answer, and the answer is
        that this read had no set large enough to hold a share. Printing 0.0%
        there would put a number on a subnet that paid nobody.
        """
        return self.top1_then if self.earning_then >= MIN_PAID_FOR_SHARE else None

    @property
    def top1_now_share(self) -> float | None:
        """The last read's top-1, or ``None`` where no share could exist."""
        return self.top1_now if self.earning_now >= MIN_PAID_FOR_SHARE else None

    @property
    def delta_top1_share(self) -> float | None:
        """Movement in top-1, or ``None`` when either end had no share to move.

        A delta needs two measurements. Where one end is a set of zero or one,
        the difference describes the size of the set, not the concentration in
        it — netuid 14 read 0.0% → 89.0% and the honest reading of that pair is
        "there was nobody paid, then there were two".
        """
        then, now = self.top1_then_share, self.top1_now_share
        if then is None or now is None:
            return None
        return now - then

    @property
    def shares_comparable(self) -> bool:
        """True when both ends of the window could hold a top-1 share."""
        return self.delta_top1_share is not None

    @property
    def top1_thin_reads(self) -> int:
        """How many reads in the window paid fewer than ``MIN_PAID_FOR_SHARE``.

        Counted, not judged: the range column says how many reads it was taken
        from, and a reader can find the rest in the CSV.
        """
        if self.paid_series:
            return sum(1 for n in self.paid_series if n < MIN_PAID_FOR_SHARE)
        return sum(
            1
            for n in (self.earning_then, self.earning_now)
            if n < MIN_PAID_FOR_SHARE
        )

    @property
    def top1_comparable(self) -> list[float]:
        """Every top-1 in the window that was read off a set of two or more."""
        if self.top1_series and len(self.top1_series) == len(self.paid_series):
            return [
                v
                for v, paid in zip(self.top1_series, self.paid_series)
                if paid >= MIN_PAID_FOR_SHARE
            ]
        return [
            v
            for v, paid in (
                (self.top1_then, self.earning_then),
                (self.top1_now, self.earning_now),
            )
            if paid >= MIN_PAID_FOR_SHARE
        ]

    @property
    def top1_range(self) -> str:
        """Low → high of top-1 across every read that could hold a share.

        Deliberately not a flag. A "this subnet turned mid-window" boolean needs
        a tolerance to separate a 0.2-point overshoot from a 35-point swing, and
        a tolerance is a number this project would be choosing, not measuring —
        the same mistake that nearly produced a false verdict on SN22. Two
        measured numbers side by side need no such choice: 22.7% → 20.8% beside
        10.4%–45.4% is unmistakable, and 33.6% → 50.3% beside 33.6%–50.5% is
        visibly a step, not a turn.

        Reads that paid fewer than two miners are excluded and the count is
        printed, because their 0.0 or 1.0 is arithmetic: including them turned
        netuid 14's three informative reads into a "0.0%–100.0%" that suggests a
        swing no read contains.
        """
        vals = self.top1_comparable
        if not vals:
            return "—"
        span = f"{min(vals):.1%}–{max(vals):.1%}"
        thin = self.top1_thin_reads
        if not thin:
            return span
        total = len(self.paid_series) or 2
        return f"{span} ({total - thin} of {total} reads)"

    @property
    def paid_trail(self) -> str:
        """The paid count at every read, oldest first.

        Purely measured: no rounding rule, no smoothing, no comparison. It is the
        column that lets a reader tell a step from churn on a row whose Δ is the
        same number in both cases, and it is checkable value by value against the
        CSV without reading this source.
        """
        if not self.paid_series:
            # A Trend built by hand (tests, older callers) carries no series;
            # ``—`` says so instead of inventing a straight line between ends.
            return "—"
        return " · ".join(str(v) for v in self.paid_series)

    @property
    def paid_last_is_new(self) -> bool:
        """True when the final paid count appears in no earlier read.

        Not a judgement about noise — a steady fall also makes every value new.
        It is a fact about the row: true means the Δ is anchored at a single
        observation, false means the final value had already been seen before
        the last read.
        """
        if len(self.paid_series) < 2:
            return False
        return self.paid_series[-1] not in self.paid_series[:-1]

    @property
    def block_span(self) -> str:
        """First → last block of *this* subnet's series, for the row that cites it.

        Coverage already states the window's block range across every series, and
        the page tells a reader that a citation of a number should name the block
        it was read at. Both were true while the block a given row was read at
        appeared nowhere on the page: the global range is not the row's, because
        the recorder reads the panel subnet by subnet and a single pass walks
        several thousand blocks. So the per-row pair is printed beside the pair
        of values it belongs to, and a row is citable on its own.

        A side that was not reported stays empty rather than being filled with
        the neighbouring read's height — an ``—`` says "not recorded", and a
        plausible number there would be an invention.
        """
        def _h(b: int | None) -> str:
            return f"{b:,}" if b is not None else "—"

        return f"{_h(self.block_then)} → {_h(self.block_now)}"

    @property
    def paid_nobody(self) -> bool:
        """No miner earned on any read in the window.

        ``earning_now == 0`` would answer a different question: whether the last
        read happened to land in an epoch with no payout. This is every read,
        which is the only form of the claim the window can support.
        """
        return self.earning_max == 0

    @property
    def stopped_paying(self) -> bool:
        """True when the last read paid no miner but an earlier read did.

        Three conditions, none of them a threshold. The last read paid nothing
        (zero is zero), some earlier read paid at least one miner (so there was
        a payout to lose), and miners were still registered at the last read (so
        the zero is in the payout, not in the read).

        The third condition is the one that matters. Without it this label would
        fire on the block-1 rows that 0.9.33 removed — three reads with no
        neurons at all — and call a failed fetch a subnet that stopped paying.
        """
        return (
            self.earning_now == 0
            and self.earning_max > 0
            and self.registered_now > 0
        )

    @property
    def delta_earning(self) -> int:
        return self.earning_now - self.earning_then

    @property
    def delta_top1(self) -> float:
        return self.top1_now - self.top1_then

    @property
    def delta_gini(self) -> float:
        return self.gini_now - self.gini_then

    @property
    def reading(self) -> str:
        """A plain-language label. Never a verdict, never a prediction.

        More miners and higher concentration are not opposites — they can happen
        at once, and that shape deserves its own name rather than being rounded
        to whichever signal is louder.
        """
        if not self.enough_points:
            return f"too few points ({self.points}) — keep recording"

        # Asked before the count and the share, because neither of them sees it:
        # 10 → 0 and 33 → 32 are both "fewer paid miners", and the difference
        # between them is the whole point of the label. Checked here rather than
        # in ``_reading_of`` because it needs the registered count, which that
        # function does not take and no prefix of a series can answer.
        if self.stopped_paying:
            return STOPPED_PAYING

        more_miners = self.delta_earning > 0
        fewer_miners = self.delta_earning < 0
        delta_share = self.delta_top1_share

        if delta_share is None:
            # One end paid fewer than MIN_PAID_FOR_SHARE miners, so this window
            # has a count it can compare and a share it cannot. The count claim
            # survives on its own; a concentration direction would be the
            # difference between "nobody was paid" and "one miner was paid",
            # which is a fact about the sets, not about who captured what.
            if more_miners:
                return "more paid miners, no share to compare against"
            if fewer_miners:
                return "fewer paid miners"
            return STABLE_READING

        classified = _reading_of(
            self.earning_then, self.earning_now, self.top1_then, self.top1_now
        )
        return classified or STABLE_READING


def trend(netuid: int, *, store: Path | None = None) -> Trend | None:
    series = load(netuid, store=store)
    if len(series) < 2:
        return None

    first, last = series[0], series[-1]
    first_set, last_set = set(first.earning_uids), set(last.earning_uids)
    top1s = [o.top1_of_earning for o in series]
    paids = [o.earning_miners for o in series]

    return Trend(
        netuid=netuid,
        name=last.name or first.name,
        points=len(series),
        span_days=(last.ts - first.ts) / 86400.0,
        first_ts=first.ts,
        last_ts=last.ts,
        earning_now=last.earning_miners,
        earning_then=first.earning_miners,
        top1_now=last.top1_of_earning,
        top1_then=first.top1_of_earning,
        gini_now=last.earning_gini,
        gini_then=first.earning_gini,
        retained_uids=len(first_set & last_set),
        new_uids=len(last_set - first_set),
        top1_min=min(top1s),
        top1_max=max(top1s),
        earning_min=min(paids),
        earning_max=max(paids),
        registered_now=last.registered_miners,
        block_then=first.block,
        block_now=last.block,
        paid_series=tuple(paids),
        top1_series=tuple(top1s),
    )


# ---------------------------------------------------------------------------
# what the store holds, including the subnets the report cannot rate
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Unranked:
    """A subnet with recorded observations, but not enough to draw a direction.

    This exists because the first version of the report counted only the subnets
    that made it into ``trend()`` and announced "0 subnets still below three
    observations" while the store held a subnet with one. The count was off by
    exactly the case it was meant to disclose. A coverage figure that omits its
    own omissions is worse than no coverage figure: it reads as a complete
    sample.
    """

    netuid: int
    name: str
    points: int
    first_ts: float
    last_ts: float
    #: The block this subnet was read at. An unranked subnet still occupies a
    #: block in the window the report states, so leaving it out would narrow the
    #: window to the rateable subnets and misdate the first read in the store.
    block: int | None = None


def unranked(*, store: Path | None = None) -> list[Unranked]:
    """Subnets recorded in the store that ``trend()`` refuses to rate (fewer than 2 points)."""
    store = store or DEFAULT_STORE
    out: list[Unranked] = []
    for netuid in available_netuids(store=store):
        series = load(netuid, store=store)
        if len(series) >= 2:
            continue
        if not series:
            continue
        one = series[0]
        out.append(
            Unranked(
                netuid=netuid,
                name=one.name,
                points=len(series),
                first_ts=one.ts,
                last_ts=series[-1].ts,
                block=one.block,
            )
        )
    out.sort(key=lambda u: (u.points, u.netuid))
    return out


def _iso_utc(ts: float) -> str:
    """A timestamp a stranger can check against the chain, not "1.5 days"."""
    import datetime as _dt

    return _dt.datetime.fromtimestamp(ts, _dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def window_blocks(
    trends: Sequence[Trend], thin: Sequence[Unranked] = ()
) -> tuple[int | None, int | None, int, int]:
    """The first and last block height the window covers.

    Returns ``(first, last, endpoints_with_block, endpoints_total)``. The last
    pair is reported rather than hidden: when the node did not return a block,
    the window in blocks is narrower than the window in time, and a page that
    printed only the two numbers would be claiming coverage it does not have.

    Only the ends of each series are available here (two heights per subnet),
    which is what the window needs. The CSV carries the height of every read.
    """
    blocks: list[int] = []
    total = 0
    for t in trends:
        total += 2
        blocks.extend(b for b in (t.block_then, t.block_now) if b is not None)
    for u in thin:
        total += 2
        if u.block is not None:
            blocks.extend((u.block, u.block))
    if not blocks:
        return None, None, 0, total
    return min(blocks), max(blocks), len(blocks), total


def longest_series(trends: Sequence[Trend]) -> Trend | None:
    """The series window_reach measures — named, so the row can be found.

    "The longest series is 6 reads over 2.8 days" was true and unfindable: no
    table on the page carried 6 points, because the one series that does reaches
    its extra read through an earlier record and sits in Unchanged with a name
    and no numbers. Naming the netuid turns the sentence into something a reader
    can check against the CSV.
    """
    if not trends:
        return None
    return max(trends, key=lambda t: (t.points, t.span_days))


def table_window(trends: Sequence[Trend]) -> float | None:
    """The widest span among the rows of one table, in days.

    The sentence after a table qualifies *that table*: "over 2.8 days this is
    not a finding" was printed under a Moving table in which every row spans
    2.0 days, because the 2.8 belongs to a series in the section below. The
    qualifier has to come from the rows it qualifies or it is about something
    else.
    """
    return max((t.span_days for t in trends), default=None)


def _passes(n: int) -> str:
    """``1 pass`` / ``2 passes``. The page said "1 full passes"."""
    return f"{n} {'pass' if n == 1 else 'passes'}"


def _full_passes(n: int) -> str:
    """``3 full passes`` / ``1 full pass`` — the split the reads line quotes."""
    return f"{n} full {'pass' if n == 1 else 'passes'}"


def panel_window_sentence(w: PassWindow) -> str:
    """One sentence for either renderer: what the full passes alone cover."""
    blk = (
        f", blocks {w.block_lo:,} → {w.block_hi:,}"
        if w.block_lo is not None and w.block_hi is not None
        else ""
    )
    return (
        f"panel window: {_iso_utc(w.first_ts)} → {_iso_utc(w.last_ts)} "
        f"({w.days:.1f} days{blk}) — the {w.reads} reads inside the passes that "
        "read the panel as it stands now; the store's window above is wider "
        "because it also counts reads a narrower record took"
    )


def reads_derivation(p: Panel, total_reads: int) -> str:
    """`` — 150 in the 5 full passes, 2 in the earlier record``, when it adds up.

    The page printed "5 recording passes of 30 subnets each, plus 1 smaller
    ad-hoc record" beside "152 chain reads", and 5 × 30 + 1 is 151. The record
    read two subnets, one of which is a panel member. A count a reader cannot
    reconcile with the sentence next to it is not a citation.
    """
    if p.full_reads + p.partial_reads != total_reads:
        return ""
    if not p.partial_reads:
        return f" — {p.full_reads} in the {_full_passes(p.n_full_passes)}"
    return (
        f" — {p.full_reads} in the {_full_passes(p.n_full_passes)}, "
        f"{p.partial_reads} in the earlier "
        f"record{'s' if len(p.partial) > 1 else ''}"
    )


def _series_label(trends: Sequence[Trend]) -> str:
    """``netuid 8's`` when there is a longest series, empty string otherwise."""
    t = longest_series(trends)
    return f"netuid {t.netuid}'s" if t is not None else "the"


def window_reach(trends: Sequence[Trend]) -> tuple[int, float] | None:
    """How far the evidence actually reaches: (reads in the longest series, days).

    This number used to be typed into four sentences by hand — "four reads over
    two days", "a little over a day", "over a day and a half" — and all four were
    wrong within a day of being written, because the recorder adds a pass twice a
    day and prose does not. Coverage was printing the true window a few lines
    above a sentence that contradicted it. Those sentences now read this one.

    The *longest* series, not the typical one, on purpose. A caveat drawn from
    the worst-covered subnet flatters the report; if even the best-covered series
    cannot establish a claim, that is the honest limit to state.
    """
    if not trends:
        return None
    return max(t.points for t in trends), max(t.span_days for t in trends)


#: The one reading that is not a single case: ``Trend.reading`` returns it for
#: every subnet whose endpoints did not move.
STABLE_READING = "stable over this window"

#: Reading -> how the closing summary names it, for the readings that describe a
#: movement. One entry per such reading the renderers can emit, because the
#: sentence that used these counted only *narrowed* and *widened*: on 2026-12-01
#: that produced "0 subnet(s) narrowed and 4 widened" directly above a table
#: holding six "fewer paid miners" rows. A summary that is not a partition of the
#: table under it is a contradiction a reader has to resolve on their own.
#:
#: ``STABLE_READING`` is deliberately absent: it is three cases, not one, and
#: ``STABLE_SUMMARY`` names those. Keeping it here as a single row is what let
#: the summary print "17 held their structure" over an Unchanged section whose
#: own text says six of them have no payout structure to hold.
READING_SUMMARY: tuple[tuple[str, str], ...] = (
    (STOPPED_PAYING, "stopped paying their miners entirely"),
    ("supply base narrowing on both measures", "narrowed on both measures"),
    ("supply base narrowing", "narrowed"),
    ("fewer paid miners", "paid fewer miners"),
    ("more concentrated", "became more concentrated"),
    ("mixed — more miners, but more concentrated", "paid more miners into a more concentrated set"),
    ("more paid miners, no share to compare against", "paid more miners with no earlier share to compare against"),
    ("supply base widening", "widened"),
    ("less concentrated", "became less concentrated"),
)

#: Bucket key -> how the closing summary names it, for the three cases the stable
#: reading covers. Written once, read by both the summary sentence and the
#: Unchanged section, so the two cannot describe the same set differently.
STABLE_SUMMARY: tuple[tuple[str, str], ...] = (
    ("held", "held their structure"),
    ("grew", "gained paid miners while the share held"),
    ("uncompared", "had a window end with no share to compare"),
    ("one", "paid exactly one miner on every read"),
    ("nobody", "paid no miner on any read"),
)


def stable_breakdown(trends: Sequence[Trend]) -> dict[str, list[Trend]]:
    """The three cases behind one reading, as named lists.

    ``reading`` answers "did the endpoints move", and 0 earning on every read
    gives 0 → 0: no count moved and no share moved, so a subnet that paid nobody
    is labelled the same as one that held. The label is true of the endpoints and
    wrong about the subnet — a subnet where no miner earns has no payout
    structure to hold, and the zero is the observation.

    The Unchanged section has said that in words since 0.9.16. The closing
    summary above it kept counting those rows under "held their structure", so
    the page stated both readings of the same six subnets a paragraph apart.
    Splitting here means the sentence and the section read one partition.
    """
    stable = [t for t in trends if t.reading == STABLE_READING]
    buckets: dict[str, list[Trend]] = {
        "held": [],
        "grew": [],
        "uncompared": [],
        "one": [],
        "nobody": [],
    }
    for t in stable:
        if t.paid_nobody:
            buckets["nobody"].append(t)
        elif t.earning_min == 1 and t.earning_max == 1:
            # Exactly one miner was paid on every read. Its top-1 is 1.0 by
            # arithmetic, so nothing about concentration was measured and
            # nothing about it can have "held". The observation is the set size.
            buckets["one"].append(t)
        elif not t.shares_comparable:
            # The count did not move, but one end of the window paid fewer than
            # two miners, so there is no share the reading could call a
            # direction — "held their structure" claims one it never had.
            buckets["uncompared"].append(t)
        elif t.delta_earning == 0:
            buckets["held"].append(t)
        else:
            buckets["grew"].append(t)
    return buckets


def unchanged_sentences(trends: Sequence[Trend]) -> list[str]:
    """What the subnets the reading calls stable actually did, in sentences.

    One heading used to cover three unlike cases, and the sentence under it said
    all of them moved by nothing measurable. That was false twice over on
    2026-12-01: 42 went 5 paid miners to 6 and 31 went 245 to 250, both inside
    the reading concentration thresholds, so both counted as stable — and both
    had a changed count printed in the CSV. A heading is a claim about every
    row under it, so the cases that differ get their own sentence.

    Returns plain sentences with ** for emphasis: markdown emits them as-is,
    the HTML page turns them into <b>. One wording, two pages.
    """
    buckets = stable_breakdown(trends)
    held, grew = buckets["held"], buckets["grew"]
    uncompared, one = buckets["uncompared"], buckets["one"]
    nobody = buckets["nobody"]

    def _name(t: Trend) -> str:
        return f"{t.netuid} ({t.name or '—'})"

    out: list[str] = []
    if held:
        out.append(
            f"{len(held)} subnet(s) finished the window with the same paid count "
            "they started it with, and a top-1 share the reading calls no "
            f"direction: {', '.join(_name(t) for t in held)}."
        )
    if grew:
        out.append(
            f"{len(grew)} subnet(s) gained paid miners while the share held inside "
            "that range — the count moved and the structure did not: "
            + ", ".join(
                f"{_name(t)} {t.earning_then} → {t.earning_now}" for t in grew
            )
            + ". They are listed here rather than in the table above because the "
            "reading is about structure; the count is in the CSV."
        )
    if uncompared:
        ends = "; ".join(
            f"{_name(t)} paid {t.earning_then} then {t.earning_now}" for t in uncompared
        )
        out.append(
            f"{len(uncompared)} subnet(s) moved their paid count by nothing, but at "
            "least one end of their window paid fewer than two miners — a share of "
            "a set that size is fixed before it is read, so there is no "
            f"concentration for the reading to call a direction: {ends}."
        )
    if one:
        out.append(
            f"**{len(one)} paid exactly one miner on every read** — "
            f"{', '.join(_name(t) for t in one)}. A paid set of one has no "
            "concentration to hold: that single UID took the whole miner payout "
            "each time, which is what a set of one means rather than something "
            "the window measured. The registered count is in the CSV, and that "
            "is the number to read beside this one."
        )
    if nobody:
        out.append(
            f"**{len(nobody)} more paid no miner at all** — 0 UIDs earned on every "
            f"read: {', '.join(_name(t) for t in nobody)}. They are listed "
            "separately because stability is the wrong word for them: a subnet "
            "whose miner payout is zero on every read has no payout structure to "
            "hold, and the zero is the observation."
        )
    return out


#: The reversal section, written once for both pages. The markdown report has
#: carried it since the first series long enough to contradict itself; the HTML
#: page — the one a stranger opens without cloning anything — did not, so the
#: single argument for recording instead of sampling was missing from the page
#: most readers actually see.
REVERSAL_HEADING = "What a single read would have got wrong"
REVERSAL_INTRO = (
    "Each of these subnets had a direction earlier in the window that the "
    "window has since overturned. Both readings are correct about the reads "
    "they were computed from; only the series says which one survived."
)
REVERSAL_CLOSING = (
    "This is the reason the tool records instead of sampling. A snapshot "
    "cannot be wrong — it has nothing to be wrong about yet."
)


def reversal_sentences(trends: Sequence[Trend]) -> list[str]:
    """The subnets a later read overturned, one sentence each.

    ** and * are markdown emphasis; the HTML renderer turns ** into <b> and
    leaves the italic markers to the same helper. One wording, two pages — the
    reason ``unchanged_sentences`` lives here.

    The final label is introduced as "the reading is", not "it is", because one
    of the labels is a verb phrase: netuid 2 reads ``stopped paying miners``
    and "it is stopped paying miners" is not a sentence. "The reading is X"
    takes any label the table can print.
    """
    out: list[str] = []
    for t in trends:
        rev = t.reversal
        if rev is None:
            continue
        earlier, at, final = rev
        out.append(
            f"**netuid {t.netuid}** ({t.name or '—'}): after {at} of "
            f"{t.points} reads it looked like *{earlier}*. Over the full "
            f"{t.span_days:.1f} days the reading is *{final}*."
        )
    return out


def reading_breakdown(trends: Sequence[Trend]) -> list[tuple[int, str]]:
    """(count, phrase) for each case present, in the order the page lists them.

    The counts sum to ``len(trends)``; a reading with no phrase here is appended
    under its own label rather than dropped, so the sum stays honest and a test
    can fail on the unnamed label instead of a reader noticing a missing row.

    ``STABLE_READING`` enters as its three buckets, not as one row — see
    ``stable_breakdown``. That is what keeps this sentence and the Unchanged
    section below it counting the same subnets.
    """
    seen: dict[str, int] = {}
    for t in trends:
        seen[t.reading] = seen.get(t.reading, 0) + 1
    out: list[tuple[int, str]] = []
    # One case leads the sentence, and it is the only one hoisted: a paid set
    # that emptied. Every other phrase describes how far something moved; this
    # one describes a subnet whose miners are now paid nothing at all. A reader
    # who stops after the first clause should stop on that.
    if STOPPED_PAYING in seen:
        by_key = dict(READING_SUMMARY)
        out.append((seen.pop(STOPPED_PAYING), by_key[STOPPED_PAYING]))
    if seen.pop(STABLE_READING, 0):
        buckets = stable_breakdown(trends)
        out.extend(
            (len(buckets[key]), phrase)
            for key, phrase in STABLE_SUMMARY
            if buckets[key]
        )
    out.extend((seen.pop(key), phrase) for key, phrase in READING_SUMMARY if key in seen)
    out.extend((n, key) for key, n in seen.items())
    return out


def reading_breakdown_sentence(trends: Sequence[Trend]) -> str:
    """The partition of the table, as one sentence: "9 held, 6 paid fewer, ...".
    """
    parts = reading_breakdown(trends)
    if not parts:
        return ""
    total = sum(n for n, _ in parts)
    listed = ", ".join(f"{n} {phrase}" for n, phrase in parts)
    # "with a direction" is false for the subnets whose only reading is that no
    # miner was paid: they are in this count, and a page that lists them as
    # having no direction a line earlier cannot also count them as having one.
    return f"Of the {total} subnets with enough history to read, {listed}."


def stopped_paying_sentence(trends: Sequence[Trend]) -> str:
    """The label defined, for whichever page prints it.

    Returns "" when no row carries it, so a page cannot define a label it does
    not show — and cannot keep the definition after the last such row leaves the
    window. Written once here for the same reason ``unchanged_sentences`` is:
    two renderers, one wording.
    """
    hit = [t for t in trends if t.reading == STOPPED_PAYING]
    if not hit:
        return ""
    rows = ", ".join(
        f"netuid {t.netuid} ({t.name}: {t.earning_max} paid at an earlier read, "
        f"{t.registered_now} miners still registered at the last)"
        for t in hit
    )
    noun = "subnet" if len(hit) == 1 else "subnets"
    return (
        f"**{STOPPED_PAYING}** describes the last read, not the distance between "
        "two of them: the subnet paid at least one miner earlier in the window, "
        "paid none at the last read, and still had miners registered at that "
        "read — so the zero is in the payout, not in the read. That separates it "
        "from a subnet that paid nobody on every read, which had no miner payout "
        f"to lose. {len(hit)} {noun} ended the window that way: {rows}."
    )

def moved_spread(trends: Sequence[Trend]) -> str:
    """How far the paid-set count moved, across the subnets that moved at all.

    Reads like "by a median of 12.5 UIDs, from 2 to 111". A distribution, because
    the obvious alternative — "moves are usually one operator joining or leaving"
    — is false in this report's own table: the paid set of the largest subnet in
    the store has moved by more than a hundred UIDs between two reads. An
    explanation the rows do not support is the same defect as a number the rows
    do not support.
    """
    shifts = sorted(abs(t.delta_earning) for t in trends)
    if not shifts:
        return ""
    if len(shifts) == 1:
        return f"by {shifts[0]} UID{'' if shifts[0] == 1 else 's'}"
    half = len(shifts) // 2
    mid = shifts[half] if len(shifts) % 2 else (shifts[half - 1] + shifts[half]) / 2
    return f"by a median of {mid:g} UIDs, from {shifts[0]} to {shifts[-1]}"


def unfresh_sentence(trends: Sequence[Trend]) -> str:
    """How many rows end on a paid count no earlier read held.

    The Moving table is a pair of values and their difference, and Coverage puts
    the window at two days underneath it. Both are true; together they suggest a
    change that took two days to happen. On this store most rows' final count
    appeared for the first time in the last read, so the difference is one
    observation wide there — a fact about the rows, counted rather than typed,
    and one a reader citing a Δ needs before quoting it.

    Says nothing when it would describe no row: an empty count is not a finding.
    """
    rated = [t for t in trends if t.enough_points and t.reading != STABLE_READING]
    if not rated:
        return ""
    new = sum(1 for t in rated if t.paid_last_is_new)
    if new == 0:
        return (
            f"Every one of the {len(rated)} rows ended on a paid count an earlier "
            "read had already held."
        )
    if new == len(rated):
        held = f"all {len(rated)}"
    else:
        held = f"{new} of the {len(rated)}"
    # What it does not say is what such a row means. A count that takes a new
    # value on every read can be a fall across the window (netuid 24 fell from
    # 978 to 867 with one uptick) or a count that never settles (netuid 5 read
    # 242, 239, 241, 243, 240). Both are true of rows here, so the sentence
    # points at the reads and stops; the reader separates them.
    return (
        f"For {held} rows the final paid count appears in no earlier read, so the "
        "Δ there rests on one observation rather than on the window; the column "
        "beside it prints every read, which is what separates a fall across the "
        "window from two samples of a count that moves."
    )


def chain_summary(*, store: Path | None = None) -> str:
    """Which chain the reads came from, as far as the store can prove.

    Rows written before 0.9.13 carry no network. Saying "finney" for those would
    be right about the recorder and wrong about the record: a citation should
    name what the file says, and this string says the file does not say.

    The recorder's command is quoted for the reader who wants to know what the
    unrecorded passes actually read — but it is named as the recorder's default,
    not asserted as fact about the rows.
    """
    store = store or DEFAULT_STORE
    counts: Counter[str] = Counter()
    total = 0
    for netuid in available_netuids(store=store):
        for obs in load(netuid, store=store):
            total += 1
            if obs.network:
                counts[obs.network] += 1
    if total == 0:
        return "no reads in the store"
    if not counts:
        return (
            f"not recorded for any of the {total} reads — the store kept no "
            "network until 0.9.13. The recorder runs `assay history --record "
            "--top 30` without `--network`, so those passes read the CLI default "
            "(`finney`); the file cannot prove it"
        )
    missing = total - sum(counts.values())
    if len(counts) == 1:
        (net, n), = counts.items()
        if missing == 0:
            return f"`{net}` on all {n} reads"
        return f"`{net}` on {n} of {total} reads; the other {missing} predate the field"
    listed = ", ".join(f"`{net}` on {n}" for net, n in counts.most_common())
    more = f", {missing} predate the field" if missing else ""
    return (
        f"{listed}{more} — **these rows are not one series**; a block height on "
        "one chain is a different state from the same height on another"
    )


# ---------------------------------------------------------------------------
# rendering
# ---------------------------------------------------------------------------


def share(v: float | None) -> str:
    """A top-1 share for printing, or ``—`` where no share could exist.

    Every renderer goes through this pair, so ``None`` cannot reach a format
    string as 0.0% on one page and as an em dash on another — the same split
    that let the HTML page print a row the markdown table had dropped.
    """
    return "—" if v is None else f"{v:.1%}"


def share_delta(v: float | None) -> str:
    """A signed change in top-1, or ``—`` when there was no share to change.

    The rounding rule lives here rather than in each renderer. Two call sites
    wrote it separately and drifted: the markdown table printed ``+0.0%`` for a
    delta under half a tenth of a point while the HTML page printed ``0.0%`` —
    the same store, the same row, two strings, in a release whose whole subject
    was that a value must not differ between the two pages.
    """
    if v is None:
        return "—"
    return f"{v:+.1%}" if abs(v) >= 0.0005 else "0.0%"


def render_trend(t: Trend, *, color: bool = True) -> str:
    BOLD = "\033[1m"
    DIM = "\033[2m"
    GOOD = "\033[32m"
    WARN = "\033[33m"
    RESET = "\033[0m"

    def paint(s: str, c: str) -> str:
        return f"{c}{s}{RESET}" if color else s

    def arrow(delta: float, *, good_down: bool = True) -> str:
        if abs(delta) < 1e-9:
            return paint("→", DIM)
        rising = delta > 0
        good = (not rising) if good_down else rising
        mark = "↑" if rising else "↓"
        return paint(mark, GOOD if good else WARN)

    lines = [
        "",
        f"  {paint(f'assay history · netuid {t.netuid}', BOLD)}"
        f"  {paint(t.name or '—', DIM)}",
        "  " + "─" * 76,
        f"  {t.points} observation{'s' if t.points != 1 else ''} over {t.span_days:.1f} days",
        "",
        f"  {'paid miners':<22} {t.earning_then:>5} → {t.earning_now:<5} "
        f"{arrow(t.delta_earning, good_down=False)}  {paint(f'{t.delta_earning:+d}', DIM)}",
        f"  {'top-1 share':<22} {share(t.top1_then_share):>5} → "
        f"{share(t.top1_now_share):<5} "
        f"{'' if t.delta_top1_share is None else arrow(t.delta_top1_share)}  "
        f"{paint(share_delta(t.delta_top1_share), DIM)}",
        f"  {'gini* (paid set)':<22} {t.gini_then:>5.3f} → {t.gini_now:<5.3f} "
        f"{arrow(t.delta_gini)}  {paint(f'{t.delta_gini:+.3f}', DIM)}",
        "",
        f"  {'paid set turnover':<22} {t.retained_uids} kept, {t.new_uids} new",
        "  " + "─" * 76,
        f"  {paint(t.reading, BOLD if t.enough_points else DIM)}",
    ]

    if not t.enough_points:
        lines += [
            "",
            f"  {DIM}Two points describe a line, not a trend. Keep recording — this"
            f" report becomes{'' if not color else ''}{RESET}"
            if color
            else f"  {DIM}Two points describe a line, not a trend. Keep recording — this report becomes{RESET}",
            f"  {DIM}meaningful from {MIN_POINTS_FOR_TREND} observations onward, ideally a"
            f" few days apart.{RESET}",
        ]

    lines += [
        "",
        f"  {paint('read this as', BOLD)}",
        f"  {DIM}A widening supply base is not a recommendation to hold anything.{RESET}",
        f"  {DIM}A narrowing one is not proof of a broken mechanism — the commodity may{RESET}",
        f"  {DIM}simply need fewer operators now. This is an observation about structure,{RESET}",
        f"  {DIM}not a forecast about price.{RESET}",
        "",
    ]
    return "\n".join(lines)


def render_trend_json(t: Trend) -> str:
    return json.dumps(
        {
            "netuid": t.netuid,
            "name": t.name,
            "points": t.points,
            "span_days": round(t.span_days, 2),
            "paid_miners": {"then": t.earning_then, "now": t.earning_now, "delta": t.delta_earning},
            # null, not 0.0, where the paid set was too small to hold a share.
            # A consumer that adds these up should fail loudly on a read that
            # paid nobody rather than average a zero into it.
            "top1_share": {
                "then": None if t.top1_then_share is None else round(t.top1_then_share, 4),
                "now": None if t.top1_now_share is None else round(t.top1_now_share, 4),
                "delta": None if t.delta_top1_share is None else round(t.delta_top1_share, 4),
                "comparable": t.shares_comparable,
            },
            "gini_paid": {"then": round(t.gini_then, 4), "now": round(t.gini_now, 4), "delta": round(t.delta_gini, 4)},
            "turnover": {"retained": t.retained_uids, "new": t.new_uids},
            "reading": t.reading,
            "enough_points": t.enough_points,
            "caveat": (
                "a widening supply base is not a recommendation to hold anything; "
                "a narrowing one is not proof of a broken mechanism"
            ),
        },
        indent=2,
    )


def render_table(trends: Sequence[Trend], *, color: bool = True) -> str:
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RESET = "\033[0m"

    def paint(s: str, c: str) -> str:
        return f"{c}{s}{RESET}" if color else s

    lines = [
        "",
        f"  {paint('assay history', BOLD)}  ·  {len(trends)} subnet(s) with recorded history",
        "  " + "─" * 98,
        f"  {'netuid':>6}  {'subnet':<16} {'pts':>4} {'days':>6} {'paid':>7} "
        f"{'Δpaid':>6} {'top1':>7} {'Δtop1':>7}  reading",
        "  " + "─" * 98,
    ]
    for t in trends:
        name = (t.name or "—")[:16]
        lines.append(
            f"  {t.netuid:>6}  {name:<16} {t.points:>4} {t.span_days:>6.1f} "
            f"{t.earning_now:>7} {t.delta_earning:>+6} "
            f"{share(t.top1_now_share):>6} {share_delta(t.delta_top1_share):>7}"
            f"  {DIM}{t.reading}{RESET}"
            if color
            else f"  {t.netuid:>6}  {name:<16} {t.points:>4} {t.span_days:>6.1f} "
            f"{t.earning_now:>7} {t.delta_earning:>+6} "
            f"{share(t.top1_now_share):>6} {share_delta(t.delta_top1_share):>7}"
            f"  {t.reading}"
        )
    lines.append("  " + "─" * 98)
    lines += [
        "",
        f"  {paint('one observation is a snapshot; this is the line through them.', DIM)}",
        f"  {paint('record regularly — `assay history --record` on a schedule.', DIM)}",
        "",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# the series itself
# ---------------------------------------------------------------------------


CSV_COLUMNS = (
    "netuid",
    "observed_at_utc",
    "block",
    "name",
    "registered_miners",
    "validators",
    "earning_miners",
    "earning_fraction",
    "earning_gini",
    "top1_of_earning",
    "incentive_gini_all",
    "earning_uids",
    "network",
    "pass",
    "network_subnets",
)

#: What each column means, in the order the export writes them.
#:
#: This exists because the CSV is the public evidence and the page above it is
#: an interpretation. A reader who downloads the rows and finds
#: ``incentive_gini_all`` has no way to tell it apart from ``earning_gini``
#: without reading the source — and a column whose meaning is only in the source
#: is a column only the author can check. ``test_csv_dictionary`` asserts this
#: list and ``CSV_COLUMNS`` name the same columns in the same order, so the
#: dictionary cannot describe an export that no longer exists.
CSV_COLUMN_DOCS: tuple[tuple[str, str], ...] = (
    ("netuid", "Subnet id on the network read."),
    ("observed_at_utc", "When the metagraph was read, UTC to the minute."),
    ("block", "Chain block at that read; empty when the node reported none."),
    ("name", "Subnet name as the chain reported it then — not a stable label."),
    ("registered_miners", "Miner UIDs registered in the metagraph at that read."),
    ("validators", "Validator UIDs in the metagraph at that read."),
    ("earning_miners", "Registered miners whose incentive was above zero."),
    ("earning_fraction", "earning_miners / registered_miners."),
    (
        "earning_gini",
        "Gini of incentive across the paid miners only. 0 = those paid split it "
        "evenly; 1 = one of them took all of it. This is the column the scan "
        "ranks on.",
    ),
    (
        "top1_of_earning",
        "The largest paid miner's incentive / the sum over paid miners. A share "
        "of the paid set, not of total emission. With `earning_miners` 0 or 1 "
        "the value is fixed by arithmetic — 0.0 and 1.0 respectively — so it is "
        "not a reading of concentration; the report prints those as — and the "
        "code that computes a range from this column drops them.",
    ),
    (
        "incentive_gini_all",
        "Gini across every registered miner, the idle majority included. Mostly "
        "structural — hundreds of registered UIDs earn nothing — so it is "
        "context, never a ranking signal.",
    ),
    (
        "earning_uids",
        "Space-separated UIDs of the miners that earned, ascending.",
    ),
    (
        "network",
        "Chain the read came from — `finney`, `test`, or whatever `--network` "
        "was given. Empty on rows written before 0.9.13, which did not record "
        "it; empty means not recorded, not \"mainnet\".",
    ),
    (
        "pass",
        "Which recording pass this row was taken in, numbered from 1 oldest "
        "first. A pass is one recorder invocation — every read within 20 "
        "minutes of the one before it — so the rows sharing a number were read "
        "together. A report's panel window comes from the passes that read the "
        "whole panel, which is the number of subnets in the widest pass; with "
        "this column that is a count over the rows rather than a rule the "
        "reader has to infer from minute-round timestamps.",
    ),
    (
        "network_subnets",
        "Non-root subnets the chain listed when this pass ranked its panel — the "
        "denominator of every coverage claim. The panel is a prefix of that "
        "list, so `network_subnets` equal to the widest pass means the store "
        "holds the whole network and a larger number means it does not. Empty "
        "on rows taken before 0.9.47 and on passes that read named netuids "
        "without ranking the registry: empty means not recorded, never zero.",
    ),
)


def render_csv_dictionary(as_of: str | None = None) -> str:
    """The column dictionary as markdown — the CSV's own legend.

    Emitted from the same tuple the export reads, so it cannot describe a
    column the file does not have.
    """
    lines = [
        f"# Observation series — columns{'' if as_of is None else f' ({as_of})'}",
        "",
        "One row per chain read. Everything on a report page is derived from these "
        "rows; nothing is typed in by hand.",
        "",
        "| column | meaning |",
        "| --- | --- |",
    ]
    for name, doc in CSV_COLUMN_DOCS:
        lines.append(f"| `{name}` | {doc} |")
    lines += [
        "",
        "The `pass` column is how the report's own pass split comes back out of "
        "this file: group the rows by it, count the subnets in each pass, and "
        "the widest pass is the panel. No threshold is needed to reapply it, "
        "which is why the grouping is a column and not a note.",
        "",
        "Concentration columns describe the *shape* of the payout at the moment of "
        "the read. They say nothing about price, and a concentration is not by "
        "itself a defect — the commodity may need few suppliers.",
        "",
    ]
    return "\n".join(lines)


def render_csv(
    *, store: Path | None = None, netuids: Sequence[int] | None = None
) -> str:
    """Observations as one CSV, oldest line first.

    A report is an interpretation; this is the evidence under it. Anyone who
    wants to check a number on the page should be able to do the arithmetic
    themselves from a file, without installing the tool that produced it.

    ``netuids`` narrows the export to those subnets. It defaults to the whole
    store, which is what a report cites — but when the caller's query named
    specific subnets, the export has to name them too. Until this argument
    existed, ``history --netuid 28 --csv`` wrote all 122 rows: the reader asked
    for the evidence under one claim and got a file that does not match it, which
    is worse than being refused, because the file looks like an answer.

    Timestamps are written as UTC ISO-8601, not epoch floats: a column that
    needs a converter to read is a column only this program can check.
    """
    store = store or DEFAULT_STORE
    wanted = sorted(available_netuids(store=store)) if netuids is None else sorted(
        dict.fromkeys(netuids)
    )
    # Pass numbers are absolute to the store, not to the export: a file narrowed
    # to one subnet still says "this was pass 4", which is what lets it be read
    # beside the full series and beside the page.
    numbers = pass_numbers(store=store)
    out = [",".join(CSV_COLUMNS)]
    for netuid in wanted:
        for o in load(netuid, store=store):
            row = [
                str(o.netuid),
                _iso_utc(o.ts),
                "" if o.block is None else str(o.block),
                o.name or "",
                str(o.registered_miners),
                str(o.validators),
                str(o.earning_miners),
                f"{o.earning_fraction:.6f}",
                f"{o.earning_gini:.6f}",
                f"{o.top1_of_earning:.6f}",
                f"{o.incentive_gini_all:.6f}",
                " ".join(str(u) for u in o.earning_uids),
                o.network,
                str(numbers.get((o.netuid, o.ts), "")),
                "" if not o.network_subnets else str(o.network_subnets),
            ]
            out.append(",".join(_csv_cell(c) for c in row))
    return "\n".join(out) + "\n"


def _csv_cell(value: str) -> str:
    if any(ch in value for ch in ',"\n'):
        return '"' + value.replace('"', '""') + '"'
    return value


def _export_facts(csv_text: str) -> tuple[int, int | None]:
    """How many rows an export has, and the last block among them.

    Read out of the bytes that are about to be hashed, not recomputed from the
    trends: the citation prints three identifiers for one file, and a scoped
    query (``--netuid 28 --report``) is all it takes for a count taken from the
    trends to describe something the file does not contain.

    Only the first three columns are read — netuid, timestamp, block — because
    the subnet name is the first field that can contain a comma and be quoted,
    so it is the first field a naive split can get wrong. Neither of these can.
    """
    lines = [ln for ln in csv_text.splitlines() if ln.strip()]
    rows = max(0, len(lines) - 1)
    last: int | None = None
    for line in lines[1:]:
        head = line.split(",", 3)
        if len(head) >= 3 and head[2].strip().isdigit():
            block = int(head[2])
            last = block if last is None else max(last, block)
    return rows, last


def citation(
    *,
    version: str,
    csv_name: str,
    csv_text: str,
    csv_sha256: str,
    generated_local: str,
    generated_utc: str,
) -> tuple[str, str]:
    """The paragraph and the stamp that make a report citable — one string each.

    Returned once and printed by both renderers, because the two pages said
    different things about their own lifetime. The markdown has warned for
    several releases that "the date names the day, not a frozen file"; the HTML
    page — the one the site actually serves to a stranger — never said it. That
    is the defect class of 0.9.20 and 0.9.22: one fact, two renderers, two
    chances to drift apart.

    The hash answers a question a dated URL cannot: *is the file I downloaded
    the file this page was computed from?* A reader recomputes it from the export
    sitting beside the page, with no tool of ours installed — the only kind of
    check this project accepts anywhere.

    Two identifiers, deliberately: the version names the code that produced the
    numbers (a reading label is a versioned definition), the hash names the rows.
    Neither alone identifies a document.
    """
    rows, last_block = _export_facts(csv_text)
    plural = "" if rows == 1 else "s"
    block_bit = "" if last_block is None else f", last block {last_block:,}"
    cite = (
        "A citation of this page should carry the hash of its export, not only its "
        f"date: {csv_name} — {rows} row{plural}{block_bit} — has sha256 {csv_sha256}. "
        "The file name carries a day, not a frozen document: re-running the report "
        "later the same day rewrites it with the reads that have since arrived, over "
        "a window that ends at a later block. A citation of a single number should "
        "name the block it was read at instead — every table row prints its own "
        "pair — and any copy of the export can be checked against the hash above, "
        f"without this tool, with: shasum -a 256 {csv_name}"
    )
    stamp = (
        f"Generated by assay-bittensor {version} on {generated_local} "
        f"({generated_utc}) — the version that wrote this page; the sha256 above "
        "is the rows it wrote. Observation times are the recorder's, not a "
        "market's."
    )
    return cite, stamp


# ---------------------------------------------------------------------------
# periodic report
# ---------------------------------------------------------------------------


def render_report(
    trends: Sequence[Trend],
    *,
    as_of: str,
    color: bool = True,
    thin: Sequence[Unranked] = (),
    panel_info: Panel | None = None,
    chain: str | None = None,
    cite: str | None = None,
    stamp: str | None = None,
) -> str:
    """A dated markdown report: what moved since the first observation.

    This is the artefact the project has never had — a file with a date on it
    that says something a stranger might want to read. It is deliberately plain
    markdown: it goes into a repository, gets rendered by GitHub, and can be
    published as a page without a second copy existing anywhere.

    Two rules the report keeps, because breaking either would make it a worse
    document than no document:

      - Subnets without enough history are counted, never quietly dropped. A
        report that shows only the good cases misrepresents its own coverage.
      - Nothing here is a recommendation. A widening supply base is a structural
        observation; it says nothing about whether the commodity is worth
        anything, and the report says so in its own words.
    """
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RESET = "\033[0m"

    def paint(s: str, c: str) -> str:
        return f"{c}{s}{RESET}" if color else s

    rated = [t for t in trends if t.enough_points]
    pending = [t for t in trends if not t.enough_points]
    # Computed once, here, so every sentence below that says how far the window
    # reaches reads the same two numbers as the Coverage block. Typed by hand,
    # they disagreed with it within a day.
    reach = window_reach(rated)
    moved_days = table_window([t for t in rated if t.reading != "stable over this window"])

    reading_order = {
        STOPPED_PAYING: -1,
        "supply base narrowing on both measures": 0,
        "supply base narrowing": 1,
        "fewer paid miners": 2,
        "more concentrated": 3,
        "mixed — more miners, but more concentrated": 4,
        "supply base widening": 5,
        "less concentrated": 6,
        "stable over this window": 7,
    }
    # Rows without a comparable share sort after the ones that have one, inside
    # their reading group. -1 as the magnitude keeps the "no share" rows last
    # instead of letting a None reach abs() and take the whole page down.
    rated.sort(
        key=lambda t: (
            reading_order.get(t.reading, 9),
            -abs(t.delta_top1_share) if t.delta_top1_share is not None else -1.0,
        )
    )

    lines: list[str] = []
    lines.append(f"# Subnet structure report — {as_of}")
    lines.append("")
    lines.append(
        "What changed in the paid set of every Bittensor subnet the recorder reads, "
        "since the first observation. Produced by `assay history`; every number "
        "below is a recorded measurement, not an estimate."
    )
    lines.append("")

    if not rated:
        below = len(pending) + len(thin)
        lines.append("## Coverage")
        lines.append("")
        lines.append(f"- **0** subnets with enough history to read")
        _noun = "subnet" if below == 1 else "subnets"
        lines.append(
            f"- **{below}** {_noun} still below three observations"
        )
        if thin:
            lines.append(
                "- recorded so far: "
                + ", ".join(f"{u.netuid} ({u.name or '—' or '—'}, {u.points} point)" for u in thin)
            )
        lines.append("")
        lines.append(
            "A trend needs three points spaced across days. Until any subnet has "
            "them, this report states its coverage and stops, rather than drawing "
            "a line through two points."
        )
        lines.append("")
        # The export is written beside the page whatever the page could rank, so
        # this branch names it too: the one case where a report has no table is
        # the case where its rows are all a reader can look at.
        lines.append(
            "The reads themselves are in the export written beside this file, "
            f"`series-{as_of}.csv`, with the column dictionary in "
            f"`series-{as_of}.columns.md`."
        )
        lines.append("")
        return "\n".join(lines)

    below = len(pending) + len(thin)
    total_nets = len(rated) + below
    total_reads = (
        sum(t.points for t in rated)
        + sum(t.points for t in pending)
        + sum(u.points for u in thin)
    )
    first_ts = min([t.first_ts for t in rated] + [u.first_ts for u in thin])
    last_ts = max([t.last_ts for t in rated] + [u.last_ts for u in thin])

    lines.append("## Coverage")
    lines.append("")
    # The ratio, not the store count, when a pass recorded the registry size —
    # see ``coverage_line``. A page that prints "130 subnets recorded" beside a
    # network of 131 is the defect this line exists to make impossible.
    lines.append(coverage_line(panel_info, total_nets))
    lines.append(f"- **{len(rated)}** subnets with enough history to read")
    # Where 99 names used to go. Listing every subnet that lacks three readings
    # put ~1,500 characters of names inside the sentence a reader uses to decide
    # whether the page is worth reading at all — and after a full-network pass
    # that is almost the whole network. The names are in the export, one per row;
    # what belongs here is the shape of the gap, in one line.
    depth = Counter(u.points for u in thin) + Counter({2: len(pending)}) if pending else Counter(
        u.points for u in thin
    )
    shape = ", ".join(
        f"{count} with {points} {'read' if points == 1 else 'reads'}"
        for points, count in sorted(depth.items())
    )
    _noun = "subnet" if below == 1 else "subnets"
    # A handful of subnets is worth naming — it is the reader's checklist. A
    # whole-network gap is not: after the first full pass that is ~100 names in
    # the sentence a reader uses to decide whether the page is worth reading, and
    # the names are one per row in the export beside it.
    named = [f"{u.netuid} ({u.name or '—'}, {u.points} point)" for u in thin] + [
        f"{t.netuid} (2 points)" for t in pending
    ]
    if len(named) <= 8:
        gap_text = (": " + ", ".join(named)) if named else ""
    else:
        gap_text = f" ({shape})" if shape else ""
    lines.append(f"- **{below}** {_noun} still below three observations{gap_text}")
    lines.append(
        f"- observation window: {_iso_utc(first_ts)} → {_iso_utc(last_ts)}"
        f" ({max(t.span_days for t in rated):.1f} days at the widest)"
    )
    block_lo, block_hi, with_block, ends = window_blocks(rated + list(pending), thin)
    if block_lo is not None and block_hi is not None:
        # The two numbers are the earliest first block and the latest last block,
        # which the old line never said: it printed the pair and then a phrase
        # about series ends with no subject. A citation anchor that does not say
        # which of several blocks it is is not an anchor.
        _ends = (
            "at both ends of every series"
            if with_block == ends
            else f"at {with_block} of {ends} series ends — the node returned no block for the rest"
        )
        lines.append(
            f"- block window: {block_lo:,} → {block_hi:,} — the earliest first "
            f"block and the latest last block, {_ends}"
        )
    else:
        lines.append("- block window: no read in the store reported a block height")
    if panel_info is not None and panel_info.window is not None:
        _w = panel_info.window
        # Only when it differs. A store whose every pass reads the whole panel
        # has one window and saying it twice is noise; a store with an earlier
        # record has two, and printing the wider one as "the window" is how a
        # citation of 2.8 days ends up describing 2.0 days of panel reads.
        if _w.first_ts > first_ts or _w.reads < total_reads:
            lines.append("- " + panel_window_sentence(_w))
    if chain is not None:
        lines.append(f"- chain: {chain}")
    _derivation = ""
    if panel_info is not None and panel_info.n_passes:
        # 5 × 30 + 1 = 151, and the store held 152: the record the old line
        # called "1 smaller ad-hoc record" read two subnets. The arithmetic is
        # printed rather than implied, so the reader can follow it.
        _derivation = reads_derivation(panel_info, total_reads)
    lines.append(
        f"- **{total_reads}** chain reads, one per line of the JSONL store{_derivation}"
    )
    if panel_info is not None and panel_info.n_passes:
        _each = " each" if panel_info.n_full_passes > 1 else ""
        lines.append(
            f"- **{_passes(panel_info.n_full_passes)}** of "
            f"{panel_info.panel_size} subnets{_each}"
        )
    lines.append("")
    if panel_info is not None and panel_info.n_passes:
        for para in panel_paragraphs(panel_info):
            lines.append(para)
            lines.append("")

    # One criterion, and it is the reading's own: a subnet belongs under
    # "Moving" exactly when the label printed beside it says something happened.
    # This page used to require *both* a moved reading and a moved count, so two
    # rows whose reading was "stable over this window" sat in the Moving table —
    # the label contradicting the heading it was under. The HTML renderer was
    # fixed to one predicate first; this is the same fix, in the file a reader is
    # more likely to open.
    def _moved(t: Trend) -> bool:
        return t.reading != STABLE_READING

    moved = [t for t in rated if _moved(t)]

    if moved:
        lines.append("## Moving")
        lines.append("")
        lines.append(
            "| netuid | subnet | pts | days | blocks | paid miners | Δ | top-1 | Δ | top-1 over the window | paid count, read by read | reading |"
        )
        lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
        for t in moved:
            name = (t.name or "—").replace("|", "/")
            lines.append(
                f"| {t.netuid} | {name} | {t.points} | {t.span_days:.1f} | {t.block_span} "
                f"| {t.earning_then} → "
                f"{t.earning_now} | {t.delta_earning:+d} | "
                f"{share(t.top1_then_share)} → "
                f"{share(t.top1_now_share)} | {share_delta(t.delta_top1_share)} "
                f"| {t.top1_range} "
                f"| {t.paid_trail} | {t.reading} |"
            )
        lines.append("")
    else:
        lines.append("## Moving")
        lines.append("")
        _so_far = (
            f"Over the window covered so far — {reach[1]:.1f} days — "
            if reach
            else "With no window yet, "
        )
        lines.append(
            f"Nothing moved. {_so_far}"
            "every subnet with enough history held its structure unchanged. That is "
            "an honest reading of a short window, not a finding about the network; "
            "the report becomes informative as the window lengthens."
        )
        lines.append("")

    stable = [t for t in rated if not _moved(t)]
    if stable:
        # "Unchanged" covered three unlike cases under one sentence, and the
        # sentence was false for the ones whose count moved without the share
        # moving. The wording lives in one place now; both pages read it.
        lines.append("## Unchanged")
        lines.append("")
        for sentence in unchanged_sentences(rated):
            lines.append(sentence)
            lines.append("")

    if moved:
        _unfresh = unfresh_sentence(rated)
        lines.append(
            reading_breakdown_sentence(rated) + " Among the "
            f"{len(moved)} that moved, the paid-set count moved "
            f"{moved_spread(moved)} — a zero there means the count held while the "
            "concentration shifted. How much that means depends on the size of the "
            "paid set: one miner joining a set of three is a different event from one "
            "miner joining a set of nine hundred, so the counts sit in the table "
            "beside the reading. "
            # The rows in this table, not the widest series on the page: every
            # Moving row spans the panel's window, and the longest series on the
            # page belongs to a subnet in the section above.
            # The window under this table is the table's, and the Δ in each row
            # is the endpoints' — two claims that a reader can put together into
            # a third that neither makes: that the change took the window. It
            # did not, on most rows. The count of how many is measured.
            + (_unfresh + " " if _unfresh else "")
            + (
                f"Over {moved_days:.1f} days this is not a finding about the network; "
                if moved_days
                else "This is not yet a finding about the network; "
            )
            + "it becomes one as the window lengthens."
        )
        lines.append("")

    # A reversal is the sharpest thing a series can show: an earlier read whose
    # direction the window has since overturned. It goes before "How to read
    # this" because it is the argument, not the method.
    flipped = reversal_sentences(rated)
    if flipped:
        lines.append(f"## {REVERSAL_HEADING}")
        lines.append("")
        lines.append(REVERSAL_INTRO)
        lines.append("")
        for sentence in flipped:
            lines.append(f"- {sentence}")
        lines.append("")
        lines.append(REVERSAL_CLOSING)
        lines.append("")

    lines.append("## How to read this")
    lines.append("")
    lines.append(
        "`paid miners` is the number of UIDs that earned anything in the epoch "
        "observed. `top-1` is the largest single supplier's share of that paid "
        "set. A paid set shrinking while top-1 rises is the shape a subnet would "
        "have if it came to depend on one operator. "
        + (
            f"The longest series here is {_series_label(rated)} {reach[0]} reads "
            f"over {reach[1]:.1f} days, and that cannot show that it has."
            if reach
            else "No subnet has enough history for this to say anything yet."
        )
    )
    lines.append("")
    lines.append(
        "`top-1` and `Δ` are the first and last read. `top-1 over the window` is "
        "every read: the lowest and highest share seen, which is why it can be "
        "wider than the pair beside it. Where it is, the subnet's concentration "
        "moved in both directions during the window and the delta describes two "
        "endpoints rather than a trend."
    )
    lines.append("")
    lines.append(direction_band_sentence())
    lines.append("")
    lines.append(
        "A share is only read off a paid set of **two or more miners**. With "
        "nobody paid the profile records 0.0 and with exactly one paid miner that "
        "miner holds 1.0 — both are arithmetic, not observations about "
        "concentration, so those reads print `—` and the window range says how "
        "many reads it was taken from. That is why a row can show a paid count "
        "that moved and no `Δ` for top-1: the count was measured at both ends and "
        "the share was not."
    )
    lines.append("")
    _stopped = stopped_paying_sentence(rated)
    if _stopped:
        lines.append(_stopped)
        lines.append("")
    lines.append(
        "`blocks` is the chain height at those two reads, for that subnet. It is "
        "the pair to quote when citing a row: the values beside it were read from "
        "the state of the chain at that height, and Coverage's range is the whole "
        "panel's, not this subnet's. A side with no recorded block reads `—` "
        "rather than borrowing its neighbour's."
    )
    lines.append("")
    lines.append(
        "`paid count, read by read` is the paid-set count at every read, oldest "
        "first — the same values the pair and its `Δ` are two of. It is there "
        "because a Δ is one number and does not say how many reads it is made of: "
        "`978 → 867` can be a fall that happened over four reads or the gap "
        "between two samples of a count that never repeats, and the row showed "
        "`-111` either way. Nothing is computed from it here — a reader compares "
        "it with the Δ beside it, and with the CSV below."
    )
    lines.append("")
    lines.append(
        "**This is not investment advice and says nothing about price.** A "
        "narrowing supply base is not proof of a defect — the commodity may simply "
        "need fewer operators now. A widening one is not a reason to hold anything. "
        "Both are observations about structure."
    )
    lines.append("")
    lines.append("## The data under this page")
    lines.append("")
    lines.append(
        "Every observation this report is computed from is written beside this "
        f"file, by the same command that wrote it: `series-{as_of}.csv`, one row "
        "per chain read, timestamps in UTC, with its column dictionary in "
        f"`series-{as_of}.columns.md`."
    )
    lines.append("")
    lines.append(
        "A copy of this page that did not travel with those two files can "
        "recreate both:"
    )
    lines.append("")
    lines.append("```")
    lines.append(f"assay history --all --csv --out series-{as_of}.csv")
    lines.append(f"assay history --csv-docs --out series-{as_of}.columns.md")
    lines.append("```")
    lines.append("")
    lines.append(
        "The columns are the measurements themselves, not the readings above. The "
        "readings are derived; the CSV is what a reader can check them against."
    )
    lines.append("")
    lines.append(
        "When Coverage prints two windows, quote the panel window: that is the one "
        "the table is computed from, and the store's is only longer because of a "
        "narrower earlier record."
    )
    if cite:
        lines.append("")
        lines.append(cite)
    lines.append("")
    lines.append("### What each column is")
    lines.append("")
    lines.append("| column | meaning |")
    lines.append("| --- | --- |")
    for _name, _doc in CSV_COLUMN_DOCS:
        lines.append(f"| `{_name}` | {_doc} |")
    lines.append("")
    lines.append(
        "The same table prints on its own with `assay history --csv-docs`, so a "
        "copy of the CSV does not have to travel with the page that cites it."
    )
    lines.append("")
    stamp_line = stamp or f"generated by assay-bittensor {__version__}"
    lines.append(f"_{paint(stamp_line, DIM)}_")
    lines.append("")
    return "\n".join(lines)
