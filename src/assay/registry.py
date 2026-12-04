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

from .health import Stage, State, age_in_days, state_of, SubnetState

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


def _i(value: object) -> int | None:
    """An int from a payload value, or None. Same rule as `_f`: absent ≠ zero."""
    if value is None or value == "":
        return None
    try:
        return int(value)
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
    reg_path = registry_path or _newest("registry-*.json")
    registry = load_registry(reg_path)
    # The date the capacity columns were read. Taken from the file the fields
    # came out of, never from the scan's date: the two passes are separate, and
    # printing one date over both columns is how a board becomes unciteable.
    capacity_day = _day_of(reg_path) if reg_path is not None and reg_path.is_file() else None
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
                capacity_sampled=capacity_day,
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


def _state_from_health_row(row: dict, capacity_day: str | None) -> SubnetState:
    """One row of a saved health export, as a state. Refuses an unreadable one."""
    if not isinstance(row, dict):
        raise ValueError(f"a subnet row is a {type(row).__name__}, not an object")
    try:
        netuid = int(row["netuid"])
        state = State(row["state"])
        stage = Stage(row["stage"]) if row.get("stage") else None
    except KeyError as exc:
        raise ValueError(f"a row has no {exc.args[0]}") from exc
    except ValueError as exc:
        raise ValueError(f"SN{row.get('netuid')}: {exc}") from exc

    return SubnetState(
        netuid=netuid,
        name=row.get("name") or f"SN{netuid}",
        state=state,
        stage=stage,
        free_slots=_i(row.get("free_slots")),
        max_slots=_i(row.get("max_slots")),
        registered=_i(row.get("registered")),
        paid_miners=_i(row.get("paid_miners")),
        top1_share=_f(row.get("top1_share")),
        emission=_f(row.get("emission")),
        burn_tao=_f(row.get("burn_tao")),
        registration_open=None,
        age_days=_f(row.get("age_days")),
        sampled=row.get("sampled") or None,
        # Every row in one payload is joined to the same registry read, so the
        # date lives once at the top of the file and is stated here for each row.
        capacity_sampled=capacity_day,
        github_repo=row.get("github_repo") or "",
        subnet_url=row.get("subnet_url") or "",
        about=row.get("about") or "",
        miner_emission_tao=_f(row.get("miner_tao")),
        per_paid_miner_tao=_f(row.get("per_miner_tao")),
        alpha_price_tao=_f(row.get("alpha_price")),
    )


def load_health_payload(
    path: Path,
) -> tuple[list[SubnetState], dict[str, int], str | None, str | None]:
    """A saved `assay health -f json` payload, back into states.

    This is what makes a health board reproducible on a machine that cannot
    reach the chain: the payload already holds every fact, so nothing is
    re-derived from `data/`. The verdicts are the ones the export stated rather
    than what today's thresholds would make of the same numbers — a dated record
    has to print what was said on the day, and re-classifying it would quietly
    restate another day's judgement under this day's name.

    Returns the rows in the file's order (the order `build()` sorted them into),
    the recorded stage histogram, and the two read dates. A payload written
    before the capacity date was recorded returns None for it rather than
    borrowing the payout date — the two reads are separate files and separate
    days, and a board that prints one date over both columns cannot be cited.
    """
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or not isinstance(payload.get("subnets"), list):
        raise ValueError("no `subnets` list — this is not an `assay health -f json` export")

    capacity_day = payload.get("as_of_registry") or None
    states = [_state_from_health_row(row, capacity_day) for row in payload["subnets"]]

    # The histogram is the board's, not the rows': a payload written with
    # `--netuid` holds one row and the whole network's counts, and recomputing
    # from the rows would turn a network summary into a count of one.
    counts = payload.get("counts")
    if not isinstance(counts, dict) or not counts:
        counts = stage_counts(states)
    return (
        states,
        {str(key): int(value) for key, value in counts.items()},
        payload.get("as_of_scan") or None,
        capacity_day,
    )
