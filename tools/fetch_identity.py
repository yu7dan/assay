"""Fill each subnet's on-chain identity into the registry file.

A subnet's `github_repo`, `subnet_url` and one-line description are not scraped
from a website — they are committed to the chain by the owner, under
`SubtensorModule.Identities`. That matters for a board that claims every figure
is a chain read: the place to enter a subnet, and what it says it does, are as
much a chain fact as its payout.

`metagraph().identity` carries the same data but costs ~20s per subnet because
it builds the whole metagraph; `read('subnet_identity', netuid=n)` costs ~2.5s,
which is the difference between a five-minute backfill and a forty-minute one.

    python tools/fetch_identity.py
"""
from __future__ import annotations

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


def main() -> int:
    try:
        import bittensor as bt
    except Exception as exc:
        print(f"bittensor is not installed ({exc})", file=sys.stderr)
        return 2

    path = newest()
    reg = json.loads(path.read_text(encoding="utf-8"))
    netuids = [int(k) for k, v in reg.items() if k != "0" and "error" not in v]
    print(f"{path.name}: reading identity for {len(netuids)} subnet(s)", flush=True)

    sub = bt.Subtensor(network="finney")
    ok = 0
    try:
        for i, netuid in enumerate(netuids, 1):
            try:
                ident = sub.read("subnet_identity", netuid=netuid) or {}
                fresh = json.loads(path.read_text(encoding="utf-8"))
                fresh[str(netuid)]["github_repo"] = ident.get("github_repo") or ""
                fresh[str(netuid)]["subnet_url"] = ident.get("subnet_url") or ""
                fresh[str(netuid)]["about"] = (ident.get("description") or "")[:240]
                fresh[str(netuid)]["discord"] = ident.get("discord") or ""
                path.write_text(json.dumps(fresh, indent=1, ensure_ascii=False), encoding="utf-8")
                ok += 1
            except Exception as exc:
                print(f"  SN{netuid}: {type(exc).__name__}", flush=True)
            if i % 20 == 0 or i == len(netuids):
                print(f"  {i}/{len(netuids)}", flush=True)
            time.sleep(0.05)
    finally:
        sub.close()

    print(f"wrote identity for {ok} subnet(s) into {path.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
