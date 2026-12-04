"""Batch scan — profile many subnets at once and rank by supply structure.

Scope, stated up front because it is easy to misread:

  This measures the *observed shape of an on-chain reward distribution*. It does
  not audit a subnet's code and cannot attribute intent to anyone.

A first version of this module ranked subnets by concentration across *all*
registered miners. That was a mistake, and the data said so: all four subnets
sampled scored between 0.87 and 0.98, so the metric produced a wall of
"highly concentrated" and discriminated nothing. The reason is structural —
subnets have hundreds of UID slots, registration is cheap, and most registered
UIDs simply do not run a miner. "Most registered UIDs earn nothing" is normal
on this network, not a defect.

What is not normal, and what this module now measures, is the shape *among the
miners that actually get paid*:

  - ``earning_gini`` — how unevenly the paid set splits the reward.
  - ``earning_count`` — how many independent suppliers the commodity comes from.
  - ``top1_of_earning`` — the single largest supplier's slice.

``earning_count`` is the number worth staring at. A subnet whose entire commodity
is produced by two hotkeys has a supply problem no incentive mechanism can fix;
one where eighteen miners split the reward evenly does not.

Ranking is by ``earning_gini``, with thin supply flagged, because those are two
different failure modes and collapsing them into one number would hide both.
"""

from __future__ import annotations

import concurrent.futures
import time
import statistics
from dataclasses import dataclass
from typing import Sequence

from .live import MetagraphSnapshot, _gini, fetch_metagraph

#: Below this many paid miners, a subnet's output depends on very few operators.
THIN_SUPPLY = 5
#: A paid set smaller than this makes any concentration statistic unreliable.
UNRELIABLE_SAMPLE = 3


@dataclass(frozen=True, slots=True)
class SubnetProfile:
    netuid: int
    name: str
    symbol: str
    block: int | None

    registered_miners: int
    validators: int
    earning_miners: int

    #: share of registered miners that earned anything this epoch (structural)
    earning_fraction: float
    #: concentration among all registered miners — mostly structural, kept for
    #: context but NOT used for ranking
    incentive_gini: float
    #: concentration among miners that actually earned — this is the signal
    earning_gini: float
    #: largest paid miner's slice of the paid set
    top1_of_earning: float

    #: this epoch's total emission (in the subnet's own alpha)
    emission_total: float
    #: fraction of that emission landing on validator permits
    validator_emission_share: float

    @property
    def thin_supply(self) -> bool:
        return 0 < self.earning_miners < THIN_SUPPLY

    @property
    def sample_reliable(self) -> bool:
        return self.earning_miners >= UNRELIABLE_SAMPLE

    @property
    def validator_only(self) -> bool:
        """No miner earned, but the subnet is still emitting to validators.

        This is a different condition from an inactive subnet and deserves its
        own name: emission flows entirely to permits, so the subnet is paying
        for validation of a commodity no miner is delivering this epoch.
        """
        return self.earning_miners == 0 and self.emission_total > 0

    @property
    def reading(self) -> str:
        """Plain-language label for the shape observed."""
        if self.registered_miners == 0:
            return "no registered miners"
        if self.validator_only:
            return "validators only — no miner paid"
        if self.earning_miners == 0:
            return "no emission this epoch"
        if self.earning_miners <= 1:
            return "single supplier"
        if self.thin_supply:
            return f"thin supply ({self.earning_miners})"
        if self.earning_gini >= 0.70:
            return "paid set highly uneven"
        if self.earning_gini >= 0.45:
            return "paid set uneven"
        return "paid set spread"

    @property
    def sort_key(self) -> tuple[int, float]:
        """Thin supply first, then concentration among the paid set."""
        return (0 if self.thin_supply else 1, -self.earning_gini)


def _gini_of_paid(snapshot: MetagraphSnapshot) -> tuple[float, float, int]:
    """(gini among paid miners, top-1 share of paid set, count paid)."""
    paid = [n.incentive for n in snapshot.miners if n.incentive > 0]
    if not paid:
        return 0.0, 0.0, 0
    total = sum(paid)
    top1 = max(paid) / total if total > 0 else 0.0
    return _gini(paid), top1, len(paid)


def profile_from_snapshot(snapshot: MetagraphSnapshot) -> SubnetProfile:
    inc = snapshot.incentive_distribution()
    earning_gini, top1_of_earning, paid_count = _gini_of_paid(snapshot)
    return SubnetProfile(
        netuid=snapshot.netuid,
        name=snapshot.name,
        symbol=snapshot.symbol,
        block=snapshot.block,
        registered_miners=int(inc.get("count", 0)),
        validators=len(snapshot.validators),
        earning_miners=paid_count,
        earning_fraction=inc.get("earning_fraction", 0.0),
        incentive_gini=inc.get("gini", 0.0),
        earning_gini=earning_gini,
        top1_of_earning=top1_of_earning,
        emission_total=snapshot.emission_total,
        validator_emission_share=snapshot.validator_emission_share,
    )


# ---------------------------------------------------------------------------
# scanning
# ---------------------------------------------------------------------------


#: Why the last `scan()` produced fewer profiles than netuids. Read by the CLI
#: so a partial read is reported as partial. Module-level because the alternative
#: is a return-type change that reaches every caller for one number.
LAST_FAILURES: dict[str, int] = {}


def failure_summary() -> str:
    """A sentence naming what the last scan could not read, or '' if nothing."""
    if not LAST_FAILURES:
        return ""
    total = sum(LAST_FAILURES.values())
    parts = ", ".join(f"{n} {kind}" for kind, n in sorted(LAST_FAILURES.items()))
    return f"{total} subnet(s) could not be read: {parts}"


@dataclass(frozen=True, slots=True)
class SubnetList:
    """The registry a pass chooses a panel from, and how large it was.

    ``registered`` is counted *before* ``limit`` cuts the list and before the
    neuron floor filters it, which makes it the denominator of every coverage
    claim this project makes. A report that says "130 subnets recorded" and stops
    invites the reader to assume the network is 130; on 2026-12-03 it was 131, and
    the store was one subnet short of it with nothing in the store able to say so.
    A floor is a second, quieter cut: "the whole network" with ``--min-neurons 8``
    is still a panel, so the count kept here is the unfiltered one.

    Root (netuid 0) is excluded throughout: it is the validator set's own
    subnet, it has no incentive mechanism to audit, and every panel rule in
    this project has always left it out.
    """

    netuids: tuple[int, ...]
    registered: int

    @property
    def short(self) -> int:
        """How many listed subnets the limit cut away."""
        return self.registered - len(self.netuids)


#: Kept for the callers that only want the ids. The registry size travels in
#: :class:`SubnetList` because a count is only meaningful beside the list it
#: counted — passed separately, the two can disagree and the coverage claim with
#: them.
def list_active_netuids(
    *, network: str = "finney", min_neurons: int = 0, limit: int | None = None
) -> list[int]:
    """Registered subnet ids, largest by neuron count first.

    Uses ``subnets.all()`` — one batched read — so this is cheap compared with
    fetching a metagraph per subnet.
    """
    return list(list_subnets(network=network, min_neurons=min_neurons, limit=limit).netuids)


def list_subnets(
    *, network: str = "finney", min_neurons: int = 0, limit: int | None = None
) -> SubnetList:
    """The registry: ids ordered by size, and the count before ``limit``.

    One ``subnets.all()`` read serves both, so the denominator is the registry
    the panel was actually chosen from rather than a second read that could
    describe a different block.
    """
    import bittensor as bt

    sub = bt.Subtensor(network=network)
    infos = sub.subnets.all()
    rows = [
        (int(getattr(i, "netuid", 0)), int(getattr(i, "neuron_count", 0) or 0))
        for i in infos
    ]
    rows = [r for r in rows if r[0] != 0]
    registered = len(rows)
    rows = [r for r in rows if r[1] >= min_neurons]
    rows.sort(key=lambda r: r[1], reverse=True)
    netuids = tuple(r[0] for r in rows)
    return SubnetList(netuids=netuids[:limit] if limit else netuids, registered=registered)


def scan(
    netuids: Sequence[int],
    *,
    network: str = "finney",
    workers: int = 4,
    use_cache: bool = True,
    on_progress: "callable | None" = None,
) -> list[SubnetProfile]:
    """Fetch and profile each netuid, in parallel.

    Each worker keeps its own connection: the SDK client is not documented as
    thread-safe, and a shared connection producing wrong numbers would be worse
    than a slow scan.
    """
    profiles: list[SubnetProfile] = []
    total = len(netuids)
    done = 0
    failures: dict[str, int] = {}

    def work(netuid: int) -> SubnetProfile | None:
        try:
            snap = fetch_metagraph(netuid, network=network, use_cache=use_cache)
            return profile_from_snapshot(snap)
        except Exception as exc:
            # Counted, never swallowed. A scan that reads 38 of 131 subnets and
            # prints "38 subnets" is reporting its own failures as the shape of
            # the network — and the first full-network run did exactly that,
            # because the public RPC rate-limits per source and six workers each
            # open their own socket.
            kind = type(exc).__name__
            reason = str(exc).lower()
            if "rate limit" in reason or "429" in reason:
                kind = "rate-limited"
            elif "timeout" in reason or "timed out" in reason:
                kind = "timeout"
            elif "connection" in reason:
                kind = "connection"
            failures[kind] = failures.get(kind, 0) + 1
            return None

    abandoned: list[int] = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        futures = {pool.submit(work, n): n for n in netuids}
        for future in concurrent.futures.as_completed(futures):
            netuid = futures[future]
            done += 1
            profile = future.result()
            if on_progress is not None:
                on_progress(done, total, netuid, profile)
            if profile is not None:
                profiles.append(profile)
            else:
                abandoned.append(netuid)

    # The public endpoint rate-limits per source, and a pool of workers trips it
    # quickly. One serial pass with a pause between reads recovers most of them,
    # and it costs less than leaving 70% of the network out of a report that calls
    # itself complete.
    #
    # Every failure is retried here, not only the ones labelled `rate-limited`.
    # Measured: fetching eight subnets serially succeeded 8 of 8 while the pooled
    # pass had been losing a quarter of them to `ChainUnavailable` — which is the
    # same rate limiting arriving as a timeout rather than as a 429, and which the
    # first version skipped because it only retried one label.
    #
    # One serial pass still leaves the last few behind: the limit is counted over
    # a window, so a subnet that failed late in the pooled run may still be inside
    # that window when the serial pass reaches it. Each retry round waits longer
    # than the last — 2s, then 6s, then 15s — which is what brings the count to
    # zero rather than to "eleven unread" on a report that says it read the
    # network.
    RETRY_PAUSES = (2.0, 6.0, 15.0)
    if abandoned:
        for kind in list(failures):
            failures.pop(kind, None)

        remaining = sorted(abandoned)
        for round_index, pause in enumerate(RETRY_PAUSES):
            if not remaining:
                break
            if round_index:
                # let the rate-limit window drain before trying again
                time.sleep(pause * 2)
            still: list[int] = []
            for netuid in remaining:
                time.sleep(pause)
                profile = work(netuid)
                if profile is not None:
                    profiles.append(profile)
                else:
                    still.append(netuid)
            remaining = still

        # `work()` counts every failure, so three rounds would report a single
        # unreachable subnet as three. What the report says must be how many
        # subnets were lost, not how many attempts were made, so the counter is
        # rebuilt from the set that is still missing after the last round.
        abandoned = remaining
        if abandoned:
            for kind in list(failures):
                failures.pop(kind, None)
            for _ in abandoned:
                failures["unread"] = failures.get("unread", 0) + 1

    profiles.sort(key=lambda p: p.sort_key)
    LAST_FAILURES.clear()
    LAST_FAILURES.update(failures)
    return profiles


# ---------------------------------------------------------------------------
# rendering
# ---------------------------------------------------------------------------


def _paint(text: str, code: str, color: bool) -> str:
    return f"{code}{text}\033[0m" if color else text


def coverage_phrase(n_read: int, registered: int) -> str:
    """``"132 of 132 subnets the chain listed"``, or the count when unrecorded.

    A scan's own count is a numerator, and printed alone it reads as the network.
    On 2026-12-04 a fleet scan printed "131 of 131" over a chain that listed 132,
    because its neuron floor cut one subnet away before the count began. The
    denominator is counted before any cut-off, in the same registry read that
    chose the subnets, so the two numbers cannot describe different blocks; a scan
    handed its own netuids never ranked the registry and has none, so it prints
    its count and no ratio rather than borrowing one.
    """
    if registered <= 0:
        return f"{n_read} subnet{'' if n_read == 1 else 's'}"
    return f"{n_read} of {registered} subnets the chain listed"


def render_scan(
    profiles: Sequence[SubnetProfile],
    *,
    color: bool = True,
    top: int | None = None,
    registered: int = 0,
) -> str:
    BOLD = "\033[1m"
    DIM = "\033[2m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    RED = "\033[31m"

    rows = list(profiles)[: top] if top else list(profiles)

    read = coverage_phrase(len(profiles), registered)
    lines = [
        "",
        f"  {_paint('assay scan', BOLD, color)}  ·  {read}, "
        f"ranked by reward shape among miners that actually get paid",
        "  " + "─" * 100,
        f"  {'netuid':>6}  {'subnet':<16} {'paid':>4} {'paid%':>6} "
        f"{'top1':>6} {'gini*':>6} {'gini_all':>8}  reading",
        "  " + "─" * 100,
    ]

    for p in rows:
        if p.thin_supply:
            gini_text = _paint(f"{p.earning_gini:.3f}", RED, color)
        elif p.earning_gini >= 0.45:
            gini_text = _paint(f"{p.earning_gini:.3f}", YELLOW, color)
        else:
            gini_text = _paint(f"{p.earning_gini:.3f}", GREEN, color)

        name = (p.name or "—")[:16]
        unreliability = "" if p.sample_reliable or p.earning_miners == 0 else " ~"
        lines.append(
            f"  {p.netuid:>6}  {name:<16} {p.earning_miners:>4} "
            f"{p.earning_fraction * 100:>5.1f}% {p.top1_of_earning * 100:>5.1f}% "
            f"{gini_text} {p.incentive_gini:>8.3f}  {DIM}{p.reading}{unreliability}\033[0m"
            if color
            else
            f"  {p.netuid:>6}  {name:<16} {p.earning_miners:>4} "
            f"{p.earning_fraction * 100:>5.1f}% {p.top1_of_earning * 100:>5.1f}% "
            f"{gini_text} {p.incentive_gini:>8.3f}  {p.reading}{unreliability}"
        )

    lines.append("  " + "─" * 100)

    if profiles:
        n = len(profiles)
        paid_counts = [p.earning_miners for p in profiles]
        thin = sum(1 for p in profiles if p.thin_supply)
        val_only = sum(1 for p in profiles if p.validator_only)
        ginis = [p.earning_gini for p in profiles if p.sample_reliable]
        summary = (
            f"thin supply (<{THIN_SUPPLY} paid miners): {thin}/{n}   "
            f"validators only (no miner paid): {val_only}/{n}   "
            f"median paid count {statistics.median(paid_counts):.0f}"
        )
        if ginis:
            summary += f"   median gini* {statistics.median(ginis):.3f}"
        lines.append(f"  {_paint(summary, DIM, color)}")

    note = [
        "gini*   concentration among miners that earned, i.e. how evenly the paid",
        "        set splits reward. This is the signal.",
        "gini_all concentration across every registered UID. Mostly structural:",
        "        subnets have hundreds of slots and most holders never run a miner.",
        "~       fewer than 3 paid miners, so gini* is not statistically meaningful.",
        "",
        "A subnet whose commodity comes from 2 hotkeys has a supply problem no",
        "incentive design fixes. That is what 'thin supply' flags.",
        "",
        "'incentive' is per-epoch. A zero means no reward that epoch — not proof of",
        "idleness, capture, or fault. This ranks where to look closer, not who is",
        "to blame. Confirm with the adversary library:",
    ]
    lines += ["", f"  {_paint('how to read this', BOLD, color)}"]
    lines += [f"  {_paint(line, DIM, color)}" for line in note]
    lines += [
        f"  {_paint('assay run <mechanism.py> --netuid N', BOLD, color)}",
        "",
    ]
    return "\n".join(lines)


def render_scan_markdown(
    profiles: Sequence[SubnetProfile], top: int | None = None, *, registered: int = 0
) -> str:
    rows = list(profiles)[: top] if top else list(profiles)
    read = coverage_phrase(len(profiles), registered)
    lines = [
        "# assay scan",
        "",
        f"{read}, profiled and ranked by reward shape among the miners "
        "that actually get paid.",
        "",
        "| netuid | subnet | paid miners | paid % | top-1 share | gini* | gini (all) | reading |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for p in rows:
        flag = " ~" if (not p.sample_reliable and p.earning_miners > 0) else ""
        lines.append(
            f"| {p.netuid} | {p.name or '—'} | {p.earning_miners}{flag} "
            f"| {p.earning_fraction * 100:.1f}% | {p.top1_of_earning * 100:.1f}% "
            f"| {p.earning_gini:.3f} | {p.incentive_gini:.3f} | {p.reading} |"
        )
    lines += [
        "",
        "**gini\\*** is concentration among miners that earned — the signal.",
        "**gini (all)** is across every registered UID, and is mostly structural:",
        "subnets have hundreds of slots and most holders never run a miner.",
        "",
        "> `incentive` is a per-epoch quantity. A miner showing zero earned nothing",
        "> *in that epoch*; it is not proof of idleness, capture, or fault. This table",
        "> ranks where to investigate, not who is at fault.",
        "",
    ]
    return "\n".join(lines)


def render_scan_json(
    profiles: Sequence[SubnetProfile], *, registered: int = 0
) -> str:
    """The scan as a payload, with the two numbers a coverage claim needs.

    ``count`` is what was read and ``unread`` is what failed, and their sum is
    what the scan *attempted* — which is the whole network only when the attempt
    was. A page that prints "131 of 131" from those two numbers on a day the
    chain listed 132 is the defect this field exists to prevent: ``registered``
    is the registry size read in the same call that chose the subnets, and it is
    absent when the caller named netuids itself or when the scan predates it.
    """
    import json

    return json.dumps(
        {
            "count": len(profiles),
            # Present only when the read was incomplete. A report generated from
            # this file must be able to say how much of the network it covers.
            "unread": dict(LAST_FAILURES) or None,
            # The denominator, from the registry the subnets were chosen from.
            "registered": registered or None,
            "ranked_by": "thin_supply first, then earning_gini",
            "caveat": (
                "incentive is per-epoch; a zero means no reward that epoch, not "
                "proof of idleness or capture. This ranks where to investigate."
            ),
            "subnets": [
                {
                    "netuid": p.netuid,
                    "name": p.name,
                    "registered_miners": p.registered_miners,
                    "validators": p.validators,
                    "earning_miners": p.earning_miners,
                    "earning_fraction": round(p.earning_fraction, 4),
                    "earning_gini": round(p.earning_gini, 4),
                    "top1_of_earning": round(p.top1_of_earning, 4),
                    "incentive_gini_all": round(p.incentive_gini, 4),
                    "emission_total": round(p.emission_total, 4),
                    "validator_emission_share": round(p.validator_emission_share, 4),
                    "validator_only": p.validator_only,
                    "thin_supply": p.thin_supply,
                    "sample_reliable": p.sample_reliable,
                    "reading": p.reading,
                }
                for p in profiles
            ],
        },
        indent=2,
    )
