"""Fill each subnet's per-round miner payout, in TAO, into the registry file.

Three quantities had to be separated before any of this could be printed:

  * `emission` is denominated in the subnet's own alpha, not TAO. Comparing
    subnets on it directly is wrong by up to 7.8x — SN19's alpha is worth
    0.0076 TAO and SN64's 0.0592.
  * Half of a subnet's emission goes to validator permits. `sum(emission)` is
    therefore twice what reaches miners, and a "per miner" figure built on it
    would be double the truth.
  * The miner half is not split over the *paid* set alone — a UID with a zero
    incentive earns nothing, so the honest per-miner figure is
    `miner_emission_tao / number_of_paid_uids`.

What is stored here is `miner_tao_per_round` and `per_paid_miner_tao`: both are
"what was distributed in the epoch observed", never "what you would earn". What
a new entrant earns depends on where they rank under a rule this tool does not
model, and on the alpha price, which moves.

    python tools/fetch_yield.py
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
    print(f"{path.name}: reading payout for {len(netuids)} subnet(s)", flush=True)

    sub = bt.Subtensor(network="finney")
    prices = sub.read("alpha_prices")
    ok = 0
    try:
        for i, netuid in enumerate(netuids, 1):
            try:
                raw = sub.subnets.metagraph(netuid=netuid).raw
                emission = raw.get("emission") or []
                incentives = raw.get("incentives") or []
                # A row counts only when the miner actually earned; a zero
                # incentive is a UID that was registered and paid nothing.
                paid_emission = [e for e, inc in zip(emission, incentives) if inc and inc > 0]
                miner_alpha = sum(paid_emission) / 1e9
                price = float(prices.get(netuid) or 0.0)
                tao = miner_alpha * price
                n_paid = len(paid_emission)

                fresh = json.loads(path.read_text(encoding="utf-8"))
                fresh[str(netuid)]["alpha_price_tao"] = price
                fresh[str(netuid)]["miner_emission_tao"] = round(tao, 6)
                fresh[str(netuid)]["paid_incentive_uids"] = n_paid
                fresh[str(netuid)]["per_paid_miner_tao"] = (
                    round(tao / n_paid, 6) if n_paid else None
                )
                path.write_text(json.dumps(fresh, indent=1), encoding="utf-8")
                ok += 1
            except Exception as exc:
                print(f"  SN{netuid}: {type(exc).__name__}", flush=True)
            if i % 20 == 0 or i == len(netuids):
                print(f"  {i}/{len(netuids)}", flush=True)
            time.sleep(0.05)
    finally:
        sub.close()

    print(f"wrote payout for {ok} subnet(s) into {path.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
