"""Fill `registered_at` into data/registry-<date>.json, once per subnet.

The chain exposes no bulk read for a subnet's creation block — `metagraph()`
carries it, and building one costs a connection and about twenty seconds. Doing
that for 130 subnets takes most of an hour, so this runs as a backfill, not as
part of a normal read: an age that is a day stale is still the right age, and
the field never changes once learned.

    python tools/fetch_ages.py            # fill whatever is missing
    python tools/fetch_ages.py --force    # refetch everything

Writes in place, and re-reads the file before each write so an interrupted run
keeps what it already learned.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def newest() -> Path:
    found = sorted(DATA.glob("registry-*.json"))
    if not found:
        raise SystemExit("no data/registry-*.json to fill")
    return found[-1]


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="refetch subnets that already have an age")
    ap.add_argument("--limit", type=int, help="stop after N subnets (for a smoke test)")
    args = ap.parse_args(argv)

    path = newest()
    reg = json.loads(path.read_text(encoding="utf-8"))
    todo = [
        int(k)
        for k, v in reg.items()
        if k != "0" and "error" not in v and (args.force or "registered_at" not in v)
    ]
    if args.limit:
        todo = todo[: args.limit]
    if not todo:
        print(f"{path.name}: every subnet already has an age")
        return 0

    try:
        import bittensor as bt
    except Exception as exc:
        print(f"bittensor is not installed ({exc})", file=sys.stderr)
        return 2

    print(f"{path.name}: filling {len(todo)} subnet(s)", flush=True)
    sub = bt.Subtensor(network="finney")
    written = 0
    try:
        for i, netuid in enumerate(todo, 1):
            try:
                mg = sub.subnets.metagraph(netuid=netuid)
                raw = mg.raw
                fresh = json.loads(path.read_text(encoding="utf-8"))
                fresh[str(netuid)]["block"] = raw.get("block")
                fresh[str(netuid)]["registered_at"] = raw.get("network_registered_at")
                path.write_text(json.dumps(fresh, indent=1), encoding="utf-8")
                written += 1
            except Exception as exc:
                print(f"  SN{netuid}: {type(exc).__name__}", flush=True)
            if i % 10 == 0 or i == len(todo):
                print(f"  {i}/{len(todo)}", flush=True)
    finally:
        sub.close()

    print(f"wrote {written} age(s) into {path.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
