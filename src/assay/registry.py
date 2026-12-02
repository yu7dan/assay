"""Join what the chain says about a subnet's capacity to what it pays.

`scan` answers "who got paid"; the registry fields answer "can I get in, and at
what cost". Neither is useful alone — a subnet with free slots that pays nobody
is a trap, and one that pays well with no slots is a waiting list. This module
joins them into one row per subnet and hands back `SubnetState` values, so the
CLI, the JSON export and the site cannot disagree about what a subnet is.

Two inputs, both JSON files written by earlier commands:

  * `data/scan-<date>.json`      — `assay scan -f json -o ...`
  * `data/registry-<date>.json`  — capacity, burn and age fields

The join is by netuid. A subnet missing from either side is kept and marked,
never dropped: "not in this scan" is information.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from .health import Stage, age_in_days, state_of, SubnetState

ROOT = Path(__file__).resolve().parent.parent.parent
DATA = ROOT / "data"

RAO_PER_TAO = 1_000_000_000


def _repo_url(value: object) -> str:
    """A clickable repository URL from whatever the owner typed.

    `SubtensorModule.Identities` stores free text, and 118 of 119 owners wrote a
    full URL. SN57 wrote `roa-network/roa-subnet` — the GitHub `owner/repo`
    shorthand. Left alone it renders as a relative href, so the cell looks like a
    link and lands on this site's own 404.

    Only the shorthand is expanded. Anything already carrying a scheme, and
    anything that is not a plausible `owner/repo` pair, is returned as written:
    guessing at a string this shape is how a link ends up pointing somewhere the
    owner never named.
    """
    if not isinstance(value, str):
        return ""
    text = value.strip()
    if not text:
        return ""
    if "://" in text or text.startswith("git@"):
        return text
    if text.count("/") == 1:
        head, tail = text.split("/")
        if head and tail and " " not in text and "." not in head:
            return f"https://github.com/{head}/{tail}"
    return text


def _f(value: object) -> float | None:
    """A float from a registry value, or None.

    `tools/fetch_yield.py` writes these as strings so they round-trip exactly
    through `json.dump`; a missing key and a zero are different facts and both
    survive that way.
    """
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _newest(pattern: str) -> Path | None:
    found = sorted(DATA.glob(pattern))
    return found[-1] if found else None


def _day_of(path: Path) -> str:
    return path.stem.split("-", 1)[-1]


def load_scan(path: Path | None = None) -> tuple[dict[int, dict], str | None]:
    """The newest scan payload, keyed by netuid, with the date it was taken."""
    path = path or _newest("scan-*.json")
    if path is None or not path.is_file():
        return {}, None
    payload = json.loads(path.read_text(encoding="utf-8"))
    rows = {int(r["netuid"]): r for r in payload.get("subnets") or []}
    return rows, _day_of(path)


def load_registry(path: Path | None = None) -> dict[int, dict]:
    """The newest registry payload, keyed by netuid. Netuid 0 (root) is dropped."""
    path = path or _newest("registry-*.json")
    if path is None or not path.is_file():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    out: dict[int, dict] = {}
    for key, row in raw.items():
        netuid = int(key)
        if netuid == 0 or "error" in row:
            continue
        out[netuid] = row
    return out


def _older_scans(current: str | None) -> list[tuple[dict[int, dict], str]]:
    """Scan payloads older than `current`, newest first, parsed.

    A subnet whose sample was too thin today may have been readable yesterday.
    Falling back is not the same as inventing a number: the row keeps the date it
    came from in `sampled`, so a reader can see the reading is a day old.
    """
    found = sorted(DATA.glob("scan-*.json"))
    if current is not None:
        found = [p for p in found if _day_of(p) < current]
    out = []
    for path in reversed(found):
        payload = json.loads(path.read_text(encoding="utf-8"))
        out.append(
            ({int(r["netuid"]): r for r in payload.get("subnets") or []}, _day_of(path))
        )
    return out


def _pick_sample(
    netuid: int,
    today: dict[int, dict],
    today_day: str | None,
    older: list[tuple[dict[int, dict], str]],
) -> tuple[dict | None, str | None]:
    """Today's row if it has a paid count, else the newest row that does.

    "Usable" means a paid count at all. It deliberately does **not** consult
    `sample_reliable`: that flag exists so concentration statistics can skip paid
    sets too small to compute a share over, and it is the wrong question for "is
    anyone being paid". A subnet with one paid miner is a finding worth printing,
    not a bad sample to throw away.
    """
    row = today.get(netuid)
    if row is not None and row.get("earning_miners") is not None:
        return row, today_day
    for rows, day in older:
        row = rows.get(netuid)
        if row is not None and row.get("earning_miners") is not None:
            return row, day
    return None, None


def build(
    scan_path: Path | None = None,
    registry_path: Path | None = None,
) -> list[SubnetState]:
    """One `SubnetState` per subnet, sorted by what a newcomer wants first."""
    today, today_day = load_scan(scan_path)
    registry = load_registry(registry_path)
    older = _older_scans(today_day)

    states: list[SubnetState] = []
    for netuid in sorted(registry):
        reg = registry[netuid]
        sample, sampled = _pick_sample(netuid, today, today_day, older)

        max_slots = reg.get("max_uids")
        registered = reg.get("num_uids")
        free = (
            max_slots - registered
            if max_slots is not None and registered is not None
            else None
        )
        burn_rao = reg.get("burn_rao")

        states.append(
            state_of(
                netuid,
                reg.get("name") or f"SN{netuid}",
                free_slots=free,
                max_slots=max_slots,
                registered=registered,
                paid_miners=sample.get("earning_miners") if sample else None,
                top1_share=sample.get("top1_of_earning") if sample else None,
                emission=reg.get("subnet_emission"),
                burn_tao=(burn_rao / RAO_PER_TAO) if burn_rao is not None else None,
                registration_open=reg.get("registration_allowed"),
                sampled=sampled,
                age_days=age_in_days(reg.get("block"), reg.get("registered_at")),
                github_repo=_repo_url(reg.get("github_repo")),
                subnet_url=reg.get("subnet_url") or "",
                about=reg.get("about") or "",
                miner_emission_tao=_f(reg.get("miner_emission_tao")),
                per_paid_miner_tao=_f(reg.get("per_paid_miner_tao")),
                alpha_price_tao=_f(reg.get("alpha_price_tao")),
            )
        )

    return sorted(states, key=sort_key)


#: Display order: the stages a newcomer can act on come first.
STAGE_ORDER: dict[Stage | None, int] = {
    Stage.LAUNCHED: 0,
    Stage.OPEN: 1,
    Stage.NEARLY_FULL: 2,
    Stage.NEW: 3,
    Stage.LISTED: 4,
    Stage.HELD: 5,
    Stage.VOID: 6,
    None: 7,
}


def sort_key(s: SubnetState) -> tuple[int, float, int]:
    """Enterable first, then cheapest to enter, then by netuid.

    Deliberately not sorted by emission or by any score. A list ordered by "best"
    invites optimising whatever makes a subnet look best, and the one quantity a
    newcomer actually spends first is the registration cost.
    """
    burn = s.burn_tao if s.burn_tao is not None else float("inf")
    return (STAGE_ORDER.get(s.stage, 7), burn, s.netuid)


def stage_counts(states: Iterable[SubnetState]) -> dict[str, int]:
    """How many subnets sit in each stage, for a header line."""
    counts: dict[str, int] = {}
    for s in states:
        key = s.stage.value if s.stage is not None else "unknown"
        counts[key] = counts.get(key, 0) + 1
    return counts
