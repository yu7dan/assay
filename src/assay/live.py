"""Live-chain mode — replay a real subnet's miner distribution through the library.

The synthetic populations in `population.py` are shapes I chose. This module
replaces them with shapes the chain actually produced: pull a subnet's
metagraph, take each real neuron's on-chain ``incentive`` as its empirical
quality, and rebuild a population with that distribution. Then inject
adversaries and see whether the subtree's *observed* reward shape survives them.

Two things this buys you that a synthetic run cannot:

1. **Credibility.** "256 real miners from netuid 64" lands differently than
   "8 synthetic miners".
2. **A baseline.** If the real subnet's incentive distribution is already
   concentrated (a few UIDs taking most of the emission), that is a finding on
   its own, before any adversary shows up.

The network layer is isolated behind `fetch_metagraph` so every other part of
the package stays offline-testable.
"""

from __future__ import annotations

import json
import statistics
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from . import population as pop
from .types import Miner

DEFAULT_CACHE = Path.home() / ".cache" / "assay" / "metagraphs"
CACHE_TTL_SECONDS = 60 * 60 * 6  # a metagraph snapshot is useful for a day's work


# ---------------------------------------------------------------------------
# snapshot
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Neuron:
    uid: int
    hotkey: str
    coldkey: str
    incentive: float
    emission: float
    rank: float
    trust: float
    consensus: float
    stake: float
    validator_permit: bool
    active: bool

    @property
    def is_validator(self) -> bool:
        return self.validator_permit


@dataclass(frozen=True, slots=True)
class MetagraphSnapshot:
    netuid: int
    network: str
    block: int | None
    fetched_at: float
    neurons: tuple[Neuron, ...]
    name: str = ""
    symbol: str = ""
    price: float = 0.0

    # --- derived views -----------------------------------------------------

    @property
    def miners(self) -> tuple[Neuron, ...]:
        """Every registered neuron without a validator permit.

        Deliberately *not* filtered by the ``active`` flag. `active` tracks
        recent weight-setting, not "this UID is a real miner", and on mainnet it
        is true for only a handful of UIDs per subnet. Filtering on it hides the
        most interesting fact about the subnet — that most registered UIDs earn
        nothing at all.
        """
        return tuple(n for n in self.neurons if not n.validator_permit)

    @property
    def validators(self) -> tuple[Neuron, ...]:
        return tuple(n for n in self.neurons if n.validator_permit)

    @property
    def earning_miners(self) -> tuple[Neuron, ...]:
        """Miners with a non-zero on-chain incentive this epoch."""
        return tuple(n for n in self.miners if n.incentive > 0)

    @property
    def emission_total(self) -> float:
        return sum(n.emission for n in self.neurons)

    @property
    def validator_emission_share(self) -> float:
        """Fraction of this epoch's emission that lands on validator permits.

        Distinguishes a subnet with no *miner supply* from a subnet that simply
        produced nothing: emission can be flowing entirely to validators while
        every miner UID sits at zero incentive.
        """
        total = self.emission_total
        if total <= 0:
            return 0.0
        return sum(n.emission for n in self.validators) / total

    @property
    def has_miner_supply(self) -> bool:
        """True when at least one non-validator UID earned an incentive."""
        return any(n.incentive > 0 for n in self.miners)

    def incentive_distribution(self) -> dict[str, float]:
        """Concentration statistics of on-chain incentive across registered miners.

        Computed over *all* registered miners, including the ones earning zero —
        that is what makes ``earning_fraction`` meaningful.

        Reading it:
          - ``earning_fraction`` near 1 means the subnet pays most of its
            registered miners something. Near 0.1 means 90% of UIDs are
            registered and idle, which is the norm on mainnet.
          - ``gini`` near 0 means emission is spread evenly; near 1 means a
            handful of UIDs take everything.
          - ``top1_share`` above ~0.25 is a concentration worth explaining.
        """
        vals = [n.incentive for n in self.miners]
        if not vals:
            return {"count": 0.0}
        total = sum(vals)
        ordered = sorted(vals, reverse=True)
        return {
            "count": float(len(vals)),
            "mean": statistics.fmean(vals),
            "median": statistics.median(vals),
            "max": max(vals),
            "earning_fraction": sum(1 for v in vals if v > 0) / len(vals),
            "earning_count": float(sum(1 for v in vals if v > 0)),
            "top1_share": (ordered[0] / total) if total > 0 else 0.0,
            "top5_share": (sum(ordered[:5]) / total) if total > 0 else 0.0,
            "gini": _gini(vals),
        }

    def emission_distribution(self) -> dict[str, float]:
        """Emission concentration over registered miners (alpha units)."""
        vals = [n.emission for n in self.miners]
        if not vals:
            return {"count": 0.0}
        total = sum(vals)
        ordered = sorted(vals, reverse=True)
        return {
            "count": float(len(vals)),
            "total": total,
            "earning_fraction": (sum(1 for v in vals if v > 0) / len(vals)) if vals else 0.0,
            "top1_share": (ordered[0] / total) if total > 0 else 0.0,
            "top5_share": (sum(ordered[:5]) / total) if total > 0 else 0.0,
            "gini": _gini(vals),
        }

    # --- serialisation -----------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        return {
            "netuid": self.netuid,
            "network": self.network,
            "block": self.block,
            "fetched_at": self.fetched_at,
            "name": self.name,
            "symbol": self.symbol,
            "price": self.price,
            "neurons": [
                {
                    "uid": n.uid,
                    "hotkey": n.hotkey,
                    "coldkey": n.coldkey,
                    "incentive": n.incentive,
                    "emission": n.emission,
                    "rank": n.rank,
                    "trust": n.trust,
                    "consensus": n.consensus,
                    "stake": n.stake,
                    "validator_permit": n.validator_permit,
                    "active": n.active,
                }
                for n in self.neurons
            ],
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "MetagraphSnapshot":
        return cls(
            netuid=int(d["netuid"]),
            network=d.get("network", "?"),
            block=d.get("block"),
            fetched_at=float(d.get("fetched_at", 0.0)),
            name=d.get("name", ""),
            symbol=d.get("symbol", ""),
            price=float(d.get("price", 0.0)),
            neurons=tuple(
                Neuron(
                    uid=int(n["uid"]),
                    hotkey=n.get("hotkey", ""),
                    coldkey=n.get("coldkey", ""),
                    incentive=float(n.get("incentive", 0.0)),
                    emission=float(n.get("emission", 0.0)),
                    rank=float(n.get("rank", 0.0)),
                    trust=float(n.get("trust", 0.0)),
                    consensus=float(n.get("consensus", 0.0)),
                    stake=float(n.get("stake", 0.0)),
                    validator_permit=bool(n.get("validator_permit", False)),
                    active=bool(n.get("active", True)),
                )
                for n in d.get("neurons", [])
            ),
        )


def _to_float(value: Any, default: float = 0.0) -> float:
    """Coerce a chain value to float.

    The SDK returns `Balance` for anything denominated (emission, stake) and
    plain floats for ratios (incentive, rank, trust, consensus). `Balance` is
    not a numbers.Number, so `float()` on it raises.

    It is worse than that: a `Balance` remembers its unit, and reading `.tao`
    on subnet-alpha raises `UnitMismatchError` telling you to use `.alpha`
    instead. So each attribute is probed defensively — we want the *number* the
    subnet denominated in, and the unit bookkeeping is not our business here.
    """
    if value is None:
        return default
    if isinstance(value, (int, float)):
        return float(value)

    # `.amount` is the value in the balance's own unit (e.g. 41.52 subnet-alpha),
    # which is what we want. `.rao` is the raw integer and only a fallback.
    for attr in ("amount", "alpha", "tao", "rao"):
        try:
            inner = getattr(value, attr)
        except Exception:
            continue
        if isinstance(inner, (int, float)):
            return float(inner)

    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _gini(values: Iterable[float]) -> float:
    """Gini coefficient. 0 = perfectly even, 1 = one holder takes everything."""
    xs = sorted(v for v in values if v >= 0)
    n = len(xs)
    if n == 0:
        return 0.0
    total = sum(xs)
    if total <= 0:
        return 0.0
    cumulative = 0.0
    for i, x in enumerate(xs, start=1):
        cumulative += i * x
    return (2 * cumulative) / (n * total) - (n + 1) / n


# ---------------------------------------------------------------------------
# network
# ---------------------------------------------------------------------------


class ChainUnavailable(RuntimeError):
    """Raised when the chain cannot be reached — surfaced with guidance."""

    def __init__(self, detail: str) -> None:
        super().__init__(
            f"cannot reach the Bittensor chain: {detail}\n"
            "  - if you are behind a proxy, install the optional deps: "
            "`uv pip install 'assay-bittensor[chain]'`\n"
            "  - or work from a cached snapshot: `assay live --netuid N --cached`"
        )


def fetch_metagraph(
    netuid: int,
    *,
    network: str = "finney",
    cache_dir: Path | None = None,
    use_cache: bool = True,
    max_age: float = CACHE_TTL_SECONDS,
) -> MetagraphSnapshot:
    """Fetch (or load from cache) a metagraph snapshot."""
    cache_dir = cache_dir or DEFAULT_CACHE
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / f"{network}-{netuid}.json"

    if use_cache and path.is_file():
        age = time.time() - path.stat().st_mtime
        if age < max_age:
            try:
                cached = MetagraphSnapshot.from_dict(json.loads(path.read_text(encoding="utf-8")))
            except Exception:
                cached = None  # corrupt cache — refetch
            if cached is not None and cached.neurons:
                return cached
            # An empty snapshot on disk is a *failed read that got cached* — the
            # metagraph call came back with zero neurons and the empty result was
            # written as though it were an observation. Serving it again turns one
            # transient failure into a permanent truth, so fall through and read
            # the chain instead.
            if cached is not None:
                path.unlink(missing_ok=True)

    try:
        import bittensor as bt
    except Exception as exc:  # pragma: no cover - depends on optional dep
        raise ChainUnavailable(f"bittensor is not installed ({exc})") from exc

    # The client is closed in the `finally` below. A full-network scan builds one
    # of these per subnet; without the close, 131 reads leave 131 websockets open
    # and the process dies with `OSError: [Errno 24] Too many open files` on the
    # line that writes the result — after the scan has finished, which is the
    # worst possible moment to lose the output.
    sub = None
    try:
        sub = bt.Subtensor(network=network)
        mg = sub.subnets.metagraph(netuid=netuid)
    except Exception as exc:
        raise ChainUnavailable(f"{type(exc).__name__}: {exc}") from exc
    finally:
        if sub is not None:
            try:
                sub.close()
            except Exception:
                # A close that raises must not turn a good read into a failure.
                pass

    neurons: list[Neuron] = []
    for raw in getattr(mg, "neurons", ()):
        neurons.append(
            Neuron(
                uid=int(getattr(raw, "uid", 0)),
                hotkey=str(getattr(raw, "hotkey", "")),
                coldkey=str(getattr(raw, "coldkey", "")),
                incentive=_to_float(getattr(raw, "incentive", 0.0)),
                emission=_to_float(getattr(raw, "emission", 0.0)),
                rank=_to_float(getattr(raw, "rank", 0.0)),
                trust=_to_float(getattr(raw, "trust", 0.0)),
                consensus=_to_float(getattr(raw, "consensus", 0.0)),
                stake=_to_float(
                    getattr(raw, "total_stake", None) or getattr(raw, "tao_stake", 0.0)
                ),
                validator_permit=bool(getattr(raw, "validator_permit", False)),
                active=bool(getattr(raw, "active", True)),
            )
        )

    # A metagraph with no neurons is not a subnet with no miners: a registered
    # netuid always has at least the neuron that holds uid 0. Zero neurons is the
    # shape of a call that returned nothing — a dropped websocket, a proxy that
    # answered with an error body, a subtensor that had not synced. The read
    # failed, so say so: an exception here is caught by `--record` and skipped
    # with a reason, which is the honest outcome. Caching it is what made it a
    # defect: on 2026-12-02 at 05:23 three such reads were written to disk, and
    # the 06:10 recorder served them back as "0 paid miners" for netuids 1, 2
    # and 3 — three fabricated observations 90 minutes later, with nothing in the
    # store to mark them.
    if not neurons:
        raise ChainUnavailable(
            f"empty metagraph for netuid {netuid}: 0 neurons at block "
            f"{getattr(mg, 'block', None)} — the read returned nothing, so "
            "nothing is recorded"
        )

    snap = MetagraphSnapshot(
        netuid=netuid,
        network=network,
        block=getattr(mg, "block", None),
        fetched_at=time.time(),
        neurons=tuple(neurons),
        name=str(getattr(mg, "name", "") or ""),
        symbol=str(getattr(mg, "symbol", "") or ""),
        price=float(getattr(mg, "price", 0.0) or 0.0),
    )
    path.write_text(json.dumps(snap.to_dict()), encoding="utf-8")
    return snap


def load_snapshot(path: str | Path) -> MetagraphSnapshot:
    return MetagraphSnapshot.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))


# ---------------------------------------------------------------------------
# population from a real subnet
# ---------------------------------------------------------------------------


def population_from_snapshot(
    snapshot: MetagraphSnapshot,
    *,
    honest_count: int | None = None,
    adversaries: bool = True,
    seed: int = 0,
) -> pop.Population:
    """Build an adversary population whose honest tier is real miners.

    Honest miners inherit their on-chain ``incentive`` as ``true_quality``, so
    the population's quality distribution is the one the subnet actually
    produced. Adversaries are appended with fresh UIDs, since a subnet's own
    adversarial miners are — by definition — already inside the incentive
    numbers we just measured.

    ``honest_count`` caps how many real miners to include (metagraphs can be
    256 UIDs and the library runs 5 rounds per scenario; 32 keeps it snappy
    while preserving the tail shape).
    """
    # Prefer miners that actually earn: a zero-incentive neuron carries no
    # quality signal, and padding the population with 200 of them would drown
    # the real distribution.
    pool = snapshot.earning_miners or snapshot.miners
    miners = sorted(pool, key=lambda n: n.incentive, reverse=True)
    if honest_count is not None:
        miners = miners[:honest_count]

    if not miners:
        # a subnet with no registered miners: fall back to a nominal population
        honest = pop.honest(8)
        start = 8
    else:
        top = max((n.incentive for n in miners), default=0.0) or 1.0
        honest = [
            Miner(
                uid=n.uid,
                operator=n.coldkey or n.hotkey or f"uid-{n.uid}",
                role="honest",
                # normalise incentive to [0,1] so it reads as "quality" to the evaluator
                true_quality=max(0.0, min(1.0, n.incentive / top)),
                latency_ms=100.0 + (n.uid % 7) * 10.0,
            )
            for n in miners
        ]
        start = max(n.uid for n in miners) + 1

    combined: list[Miner] = list(honest)
    if adversaries:
        combined += pop.lazy(3, start_uid=start)
        start += 3
        combined += pop.copier(2, start_uid=start, target_uid=honest[0].uid)
        start += 2
        combined += pop.ring(4, start_uid=start)
        start += 4
        combined += pop.sybil(8, start_uid=start)
        start += 8
        combined += pop.replayer(2, start_uid=start, round_index=1)
        start += 2
        combined += pop.noise(3, start_uid=start)

    return pop.Population(tuple(combined))


def render_snapshot(snapshot: MetagraphSnapshot, *, color: bool = True) -> str:
    """Human summary of what a real subnet looks like right now."""
    DIM = "\033[2m"
    BOLD = "\033[1m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    RESET = "\033[0m"

    def paint(t: str, c: str) -> str:
        return f"{c}{t}{RESET}" if color else t

    inc = snapshot.incentive_distribution()
    emi = snapshot.emission_distribution()
    label = snapshot.name or f"netuid {snapshot.netuid}"
    suffix = f"  ({snapshot.symbol})" if snapshot.symbol else ""

    inc_gini = inc.get("gini", 0.0)
    emi_gini = emi.get("gini", 0.0)
    inc_gini_text = paint("{:.3f}".format(inc_gini), _gini_color(inc_gini, paint, GREEN, YELLOW))
    emi_gini_text = paint("{:.3f}".format(emi_gini), _gini_color(emi_gini, paint, GREEN, YELLOW))
    block = snapshot.block if snapshot.block is not None else "—"

    lines = [
        "",
        f"  {paint('assay live', BOLD)}  ·  {label}{suffix}  ·  {snapshot.network}",
        "  " + "─" * 76,
        f"  block            {block}",
        f"  neurons          {len(snapshot.neurons)} registered  "
        f"{DIM}({len(snapshot.miners)} miners, {len(snapshot.validators)} with validator permit){RESET}",
        "",
        f"  {paint('incentive across registered miners', BOLD)}",
        f"    earning something   {inc.get('earning_count', 0):.0f} of {inc.get('count', 0):.0f}"
        f"  ({inc.get('earning_fraction', 0) * 100:.1f}%)",
        f"    top-1 share         {inc.get('top1_share', 0) * 100:.1f}%",
        f"    top-5 share         {inc.get('top5_share', 0) * 100:.1f}%",
        f"    gini                {inc_gini_text}",
        "",
        f"  {paint('emission across registered miners', BOLD)}",
        f"    total               {emi.get('total', 0):.2f}",
        f"    top-1 share         {emi.get('top1_share', 0) * 100:.1f}%",
        f"    top-5 share         {emi.get('top5_share', 0) * 100:.1f}%",
        f"    gini                {emi_gini_text}",
        "  " + "─" * 76,
    ]

    # A one-line reading of the numbers, because they are counter-intuitive
    # until you have looked at a few subnets.
    earn = inc.get("earning_fraction", 0.0)
    gini = inc.get("gini", 0.0)
    if inc.get("count", 0) == 0:
        note = "no registered miners"
    elif earn < 0.25 and gini > 0.8:
        note = (
            f"{DIM}most registered UIDs earn nothing and the ones that do are "
            f"concentrated — typical of mainnet{'' if color else ''}{RESET}"
        )
    elif gini > 0.7:
        note = f"{DIM}emission is concentrated in a few UIDs{RESET}"
    else:
        note = f"{DIM}reasonably spread across the registered set{RESET}"
    lines.append(f"  {note}")
    lines.append("")
    return "\n".join(lines)


def _gini_color(value: float, paint, green: str, yellow: str) -> str:
    """High concentration is the thing a mechanism is supposed to prevent."""
    return yellow if value > 0.7 else green
