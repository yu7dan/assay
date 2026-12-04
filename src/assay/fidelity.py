"""Fidelity — verify the harness's model of weights-into-rewards against the chain.

Every other part of `assay` assumes a transformation: a mechanism emits
``uid -> weight``, and that becomes a reward. Until this module existed, that
assumption was untested. If the model is wrong, every verdict downstream is
built on sand.

The model is:

    incentive[m] = Σ_v (stake_v × weight[v][m]) / Σ_v stake_v

i.e. the stake-weighted average of validator weight vectors, normalised over
participants. This module reconstructs it from live data — real stake, real
weight rows — and measures how far it lands from the incentive the chain
actually paid out, as total variation distance.

What this establishes, and what it does not:

  ESTABLISHED — measured across 17 mainnet subnets on 2026-11-28: 16 landed
  within TVD ≤ 0.05 of the chain's own figure, median 0.001. That makes the
  downstream model empirical rather than assumed.

  A caveat worth knowing: the chain stores weight rows for *any* hotkey that
  submitted them, but a row from a hotkey without a validator permit never
  enters consensus. Eight of the 17 subnets had such rows. Counting them is the
  easiest way to make a reconstruction look wildly wrong — the first version of
  this module did exactly that, and one subnet scored TVD 0.37 until the filter
  was added.

  NOT ESTABLISHED — this is not a reimplementation of Yuma consensus. Real
  consensus clips and medians; it is not a plain mean. Where validators
  disagree, the mean and the consensus part company, and that divergence is
  what the TVD here detects rather than a bug in the model.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping, Sequence

from .live import ChainUnavailable, MetagraphSnapshot, fetch_metagraph

DEFAULT_CACHE = Path.home() / ".cache" / "assay" / "weights"
CACHE_TTL_SECONDS = 60 * 60 * 3

#: Below this, the reconstruction is indistinguishable from the chain's own number.
EXACT = 0.01
#: Below this, the reconstruction is close enough to trust for downstream ranking.
CLOSE = 0.05


@dataclass(frozen=True, slots=True)
class WeightSnapshot:
    """Real validator weight rows for one subnet, plus the stake that backs them."""

    netuid: int
    network: str
    mechid: int
    fetched_at: float
    #: validator uid -> {miner uid: fraction}, each row summing to ~1
    rows: dict[int, dict[int, float]]
    #: uid -> total stake (alpha units of this subnet)
    stake: dict[int, float]
    #: uid -> on-chain incentive at snapshot time
    incentive: dict[int, float]
    #: uids holding a validator permit. Only these can set weights that count:
    #: the chain stores weight vectors for any hotkey that submits them, but a
    #: non-permitted hotkey's row never enters consensus. Including those rows
    #: is the single easiest way to make a reconstruction look wildly wrong.
    permitted: frozenset[int] = frozenset()
    #: Block height the read was taken at, when the node reported one. A
    #: snapshot is a *state* of two pallets, not a moment in a day: without this
    #: "read 2026-12-04" names a date and the rows belong to no state anyone can
    #: re-read. ``None`` for snapshots written before 0.9.50, which is why it
    #: defaults to ``None`` and the renderer says so rather than printing 0.
    block: int | None = None

    @property
    def qualifying_rows(self) -> dict[int, dict[int, float]]:
        """Weight rows from permit-holding validators only."""
        if not self.permitted:
            return dict(self.rows)
        return {v: row for v, row in self.rows.items() if v in self.permitted}

    @property
    def excluded_rows(self) -> dict[int, dict[int, float]]:
        """Rows present on chain but from hotkeys without a permit."""
        if not self.permitted:
            return {}
        return {v: row for v, row in self.rows.items() if v not in self.permitted}

    @property
    def validators_with_weights(self) -> int:
        return len(self.qualifying_rows)

    @property
    def total_validator_stake(self) -> float:
        return sum(self.stake.get(v, 0.0) for v in self.qualifying_rows)

    @property
    def excluded_stake(self) -> float:
        return sum(self.stake.get(v, 0.0) for v in self.excluded_rows)

    def stake_share(self, validator_uid: int) -> float:
        total = self.total_validator_stake
        if total <= 0:
            return 0.0
        return self.stake.get(validator_uid, 0.0) / total

    def to_dict(self) -> dict[str, Any]:
        return {
            "netuid": self.netuid,
            "network": self.network,
            "mechid": self.mechid,
            "fetched_at": self.fetched_at,
            "block": self.block,
            "rows": {str(v): {str(m): f for m, f in row.items()} for v, row in self.rows.items()},
            "stake": {str(u): s for u, s in self.stake.items()},
            "incentive": {str(u): i for u, i in self.incentive.items()},
            "permitted": sorted(int(u) for u in self.permitted),
        }

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "WeightSnapshot":
        return cls(
            netuid=int(d["netuid"]),
            network=d.get("network", "?"),
            mechid=int(d.get("mechid", 0)),
            fetched_at=float(d.get("fetched_at", 0.0)),
            rows={int(v): {int(m): float(f) for m, f in row.items()} for v, row in d["rows"].items()},
            stake={int(u): float(s) for u, s in d["stake"].items()},
            incentive={int(u): float(i) for u, i in d["incentive"].items()},
            permitted=frozenset(int(u) for u in d.get("permitted", [])),
            block=None if d.get("block") is None else int(d["block"]),
        )


# ---------------------------------------------------------------------------
# fetching
# ---------------------------------------------------------------------------


def fetch_weights(
    netuid: int,
    *,
    network: str = "finney",
    mechid: int = 0,
    cache_dir: Path | None = None,
    use_cache: bool = True,
    max_age: float = CACHE_TTL_SECONDS,
) -> WeightSnapshot:
    cache_dir = cache_dir or DEFAULT_CACHE
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / f"{network}-{netuid}-{mechid}.json"

    if use_cache and path.is_file():
        if time.time() - path.stat().st_mtime < max_age:
            try:
                return WeightSnapshot.from_dict(json.loads(path.read_text(encoding="utf-8")))
            except Exception:
                pass

    try:
        import bittensor as bt
    except Exception as exc:  # pragma: no cover - optional dep
        raise ChainUnavailable(f"bittensor is not installed ({exc})") from exc

    try:
        sub = bt.Subtensor(network=network)
        mg = sub.subnets.metagraph(netuid=netuid)
        raw_rows = sub.weights.weights(netuid=netuid, mechid=mechid)
    except Exception as exc:
        raise ChainUnavailable(f"{type(exc).__name__}: {exc}") from exc

    stake: dict[int, float] = {}
    incentive: dict[int, float] = {}
    permitted: set[int] = set()
    for n in mg.neurons:
        ts = getattr(n, "total_stake", 0.0)
        uid = int(n.uid)
        stake[uid] = float(getattr(ts, "amount", ts) or 0.0)
        incentive[uid] = float(getattr(n, "incentive", 0.0) or 0.0)
        if bool(getattr(n, "validator_permit", False)):
            permitted.add(uid)

    rows = {
        int(v): {int(m): float(f) for m, f in row.items()}
        for v, row in (raw_rows or {}).items()
    }

    snap = WeightSnapshot(
        netuid=netuid,
        network=network,
        mechid=mechid,
        fetched_at=time.time(),
        rows=rows,
        stake=stake,
        incentive=incentive,
        permitted=frozenset(permitted),
        block=getattr(mg, "block", None),
    )
    path.write_text(json.dumps(snap.to_dict()), encoding="utf-8")
    return snap


def load_weight_snapshot(path: str | Path) -> WeightSnapshot:
    return WeightSnapshot.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))


# ---------------------------------------------------------------------------
# the model
# ---------------------------------------------------------------------------


def reconstruct(snapshot: WeightSnapshot) -> dict[int, float]:
    """Stake-weighted average of validator weight rows, normalised to sum 1."""
    total = snapshot.total_validator_stake
    if total <= 0:
        return {}
    acc: dict[int, float] = {}
    for validator, row in snapshot.qualifying_rows.items():
        stake = snapshot.stake.get(validator, 0.0)
        if stake <= 0:
            continue
        for miner, fraction in row.items():
            acc[miner] = acc.get(miner, 0.0) + stake * fraction
    return {m: v / total for m, v in acc.items()}


def total_variation_distance(
    a: Mapping[int, float], b: Mapping[int, float]
) -> float:
    """Half the L1 distance between two distributions. 0 = identical, 1 = disjoint."""
    keys = set(a) | set(b)
    if not keys:
        return 0.0
    return 0.5 * sum(abs(a.get(k, 0.0) - b.get(k, 0.0)) for k in keys)


@dataclass(frozen=True, slots=True)
class FidelityResult:
    netuid: int
    network: str
    tvd: float
    reconstructed: dict[int, float]
    onchain: dict[int, float]
    validators_with_weights: int
    total_validator_stake: float
    participants: int
    #: block height the snapshot was read at; ``None`` when it did not record one
    block: int | None = None
    #: rows on chain from hotkeys with no validator permit (not counted)
    excluded_validators: int = 0
    excluded_stake: float = 0.0
    #: uids where the two disagree most, biggest first
    worst: tuple[tuple[int, float, float, float], ...] = ()

    @property
    def verdict(self) -> str:
        if self.tvd <= EXACT:
            return "exact"
        if self.tvd <= CLOSE:
            return "close"
        return "diverged"

    @property
    def explanation(self) -> str:
        if self.tvd <= EXACT:
            return (
                "the stake-weighted model reproduces the chain's own incentive "
                "figure to within rounding"
            )
        if self.tvd <= CLOSE:
            return (
                "close but not exact — validators disagree slightly, and real "
                "consensus medians rather than averages"
            )
        if self.validators_with_weights <= 2:
            return (
                f"only {self.validators_with_weights} validator(s) set weights, so the gap "
                "between the incentive snapshot and the weights snapshot dominates. "
                "This is a timing sensitivity, not a broken model — re-run to confirm."
            )
        return (
            "validators disagree substantially, so a plain stake-weighted mean "
            "departs from what consensus actually paid. Read the per-uid table "
            "to see which miners the two models value differently."
        )


def measure_fidelity(snapshot: WeightSnapshot, *, worst_n: int = 10) -> FidelityResult:
    recon = reconstruct(snapshot)
    onchain = {u: v for u, v in snapshot.incentive.items() if v > 0 or recon.get(u, 0.0) > 0}
    tvd = total_variation_distance(recon, onchain)

    rows = []
    for uid in set(recon) | set(onchain):
        r = recon.get(uid, 0.0)
        o = onchain.get(uid, 0.0)
        rows.append((uid, o, r, o - r))
    rows.sort(key=lambda row: -abs(row[3]))

    return FidelityResult(
        netuid=snapshot.netuid,
        network=snapshot.network,
        tvd=tvd,
        reconstructed=recon,
        onchain=onchain,
        validators_with_weights=snapshot.validators_with_weights,
        total_validator_stake=snapshot.total_validator_stake,
        participants=len(onchain),
        block=snapshot.block,
        excluded_validators=len(snapshot.excluded_rows),
        excluded_stake=snapshot.excluded_stake,
        worst=tuple(rows[:worst_n]),
    )


# ---------------------------------------------------------------------------
# rendering
# ---------------------------------------------------------------------------


def render_fidelity(result: FidelityResult, *, color: bool = True) -> str:
    BOLD = "\033[1m"
    DIM = "\033[2m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    RED = "\033[31m"

    def paint(t: str, c: str) -> str:
        return f"{c}{t}\033[0m" if color else t

    tone = {"exact": GREEN, "close": YELLOW, "diverged": RED}[result.verdict]
    dim = (lambda s: f"{DIM}{s}\033[0m") if color else (lambda s: s)

    tvd_text = paint("{:.4f}".format(result.tvd), tone)
    verdict_text = paint(result.verdict, tone)
    # The state the numbers belong to, or an admission that it is unknown. A
    # snapshot written before the field existed cannot name its block, and 0 is
    # genesis rather than "unrecorded".
    block_text = (
        f"{result.block:,}" if result.block is not None else "not recorded in this snapshot"
    )

    lines = [
        "",
        f"  {paint('assay fidelity', BOLD)}  ·  netuid {result.netuid}  ·  {result.network}",
        "  " + "─" * 78,
        dim("  model  incentive[m] = Σ_v stake_v × weight[v][m] / Σ_v stake_v"),
        f"  block                     {block_text}",
        f"  validators with weights    {result.validators_with_weights}",
        f"  stake across them          {result.total_validator_stake:,.1f}",
    ]
    if result.excluded_validators:
        lines.append(
            dim(
                f"  excluded                   {result.excluded_validators} row(s) from "
                f"hotkeys without a validator permit ({result.excluded_stake:,.1f} stake)"
            )
        )
    lines += [
        f"  miners receiving incentive {result.participants}",
        "",
        f"  agreement   TVD {tvd_text}   {verdict_text}",
        dim("  " + result.explanation),
        "",
        dim("  {:>6} {:>12} {:>15} {:>11}".format("uid", "on-chain", "reconstructed", "delta")),
        "  " + "─" * 78,
    ]

    for uid, onchain, recon, delta in result.worst:
        lines.append(
            f"  {uid:>6} {onchain:>12.6f} {recon:>15.6f} {delta:>+11.6f}"
        )

    lines += [
        "  " + "─" * 78,
        dim("  TVD is half the L1 distance between the two distributions: 0 = identical."),
        dim(f"  trust thresholds: <={EXACT} exact, <={CLOSE} close, above that read the deltas."),
        "",
    ]
    return "\n".join(lines)


def render_fidelity_json(result: FidelityResult) -> str:
    return json.dumps(
        {
            "netuid": result.netuid,
            "network": result.network,
            "model": "incentive[m] = sum_v(stake_v * weight[v][m]) / sum_v(stake_v)",
            "tvd": round(result.tvd, 6),
            "verdict": result.verdict,
            "explanation": result.explanation,
            "validators_with_weights": result.validators_with_weights,
            "total_validator_stake": round(result.total_validator_stake, 4),
            "participants": result.participants,
            "block": result.block,
            "worst": [
                {
                    "uid": uid,
                    "onchain": round(onchain, 8),
                    "reconstructed": round(recon, 8),
                    "delta": round(delta, 8),
                }
                for uid, onchain, recon, delta in result.worst
            ],
        },
        indent=2,
    )
