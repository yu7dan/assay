# Subnet structure report — 2026-12-01

What changed in the paid set of the largest Bittensor subnets since the first observation. Produced by `assay history`; every number below is a recorded measurement, not an estimate.

## Coverage

- **31** subnets recorded
- **30** subnets with enough history to report a direction
- **1** subnet still below three observations: 64 (Chutes, 1 point)
- observation window: 2026-11-28T16:04Z → 2026-11-30T22:16Z (2.3 days at the widest)
- block window: 9,604,793 → 9,622,742, at both ends of every series
- chain: not recorded for any of the 122 reads — the store kept no network until 0.9.13. The recorder runs `assay history --record --top 30` without `--network`, so those passes read the CLI default (`finney`); the file cannot prove it
- **122** chain reads, one per line of the JSONL store
- **4** recording passes of 30 subnets each, plus 1 smaller ad-hoc record

Which subnets these are: the recorder is invoked as `assay history --record --top 30`, which takes the registered subnets with the most neurons on the chain — netuid 0, the root, excluded. The ranking is size, not anything this project thinks looks interesting, and the same rule picks the panel on every pass.

All 30 subnets were read on every one of the 4 full passes — the panel has not lost or gained a member.

One more subnet is in the store without a full pass behind it: 64 (Chutes, once, 2026-11-28T16:04Z). That is an ad-hoc record taken before the panel was set, not a member of it — which is why the table above gives it a point count and no direction.

A subnet that leaves the top set stops being observed until it returns. It stays in the store and is counted here rather than being dropped, because a panel that silently discards its dropouts is not a longitudinal record.

## Moving

| netuid | subnet | pts | days | paid miners | Δ | top-1 | Δ | top-1 over the window | reading |
|---|---|---|---|---|---|---|---|---|---|
| 2 | DaniLabs | 4 | 1.5 | 3 → 2 | -1 | 33.6% → 50.3% | +16.7% | 33.6%–50.5% | supply base narrowing on both measures |
| 28 | SayGM | 4 | 1.5 | 120 → 113 | -7 | 22.7% → 20.8% | -1.9% | 10.4%–45.4% | fewer paid miners |
| 6 | Numinous | 4 | 1.5 | 162 → 152 | -10 | 7.2% → 8.9% | +1.8% | 7.2%–8.9% | fewer paid miners |
| 24 | ms.computer | 4 | 1.5 | 978 → 951 | -27 | 0.7% → 2.1% | +1.4% | 0.7%–2.1% | fewer paid miners |
| 15 | ORO | 4 | 1.5 | 78 → 75 | -3 | 94.2% → 95.1% | +0.9% | 94.0%–95.2% | fewer paid miners |
| 13 | Data Universe | 4 | 1.5 | 241 → 238 | -3 | 0.5% → 0.5% | -0.0% | 0.5%–0.5% | fewer paid miners |
| 11 | TrajectoryRL | 4 | 1.5 | 0 → 2 | +2 | 0.0% → 66.7% | +66.7% | 0.0%–75.1% | mixed — more miners, but more concentrated |
| 14 | Cacheon | 4 | 1.5 | 0 → 3 | +3 | 0.0% → 59.7% | +59.7% | 0.0%–100.0% | mixed — more miners, but more concentrated |
| 1 | Apex | 4 | 1.5 | 2 → 3 | +1 | 70.1% → 41.1% | -29.0% | 41.1%–70.1% | supply base widening |
| 19 | blockmachine | 4 | 1.5 | 34 → 35 | +1 | 19.8% → 16.6% | -3.2% | 16.6%–19.8% | supply base widening |
| 18 | Zeus | 4 | 1.5 | 33 → 33 | +0 | 41.6% → 36.4% | -5.2% | 33.3%–59.2% | less concentrated |
| 22 | Desearch | 4 | 1.5 | 243 → 244 | +1 | 0.6% → 0.8% | +0.3% | 0.5%–0.8% | stable over this window |
| 25 | UR | 4 | 1.5 | 9 → 10 | +1 | 25.4% → 25.4% | +0.1% | 25.4%–29.5% | stable over this window |
| 31 | rec4ll | 4 | 1.5 | 245 → 248 | +3 | 0.4% → 0.4% | -0.0% | 0.4%–0.4% | stable over this window |
| 5 | Hone | 4 | 1.5 | 242 → 243 | +1 | 0.7% → 0.7% | +0.0% | 0.7%–0.7% | stable over this window |

## Unchanged

9 subnet(s) moved by nothing measurable over this window: 116 (Carbon), 8 (Vanta), 3 (Teutonic), 4 (Targon), 9 (iota), 17 (404—GEN), 42 (CADmind), 58 (Attune), 120 (Affine).

**6 more paid no miner at all** — 0 UIDs earned on every read: 10 (Pareton), 20 (Witness), 21 (AdTAO), 23 (Trishool), 27 (Komms), 29 (hoτfloaτ). They are listed separately because stability is the wrong word for them: a subnet whose miner payout is zero on every read has no payout structure to hold, and the zero is the observation.

## How to read this

`paid miners` is the number of UIDs that earned anything in the epoch observed. `top-1` is the largest single supplier's share of that paid set. A paid set shrinking while top-1 rises is the shape a subnet would have if it came to depend on one operator; four reads over two days cannot show that it has.

`top-1` and `Δ` are the first and last read. `top-1 over the window` is every read: the lowest and highest share seen, which is why it can be wider than the pair beside it. Where it is, the subnet's concentration moved in both directions during the window and the delta describes two endpoints rather than a trend.

**This is not investment advice and says nothing about price.** A narrowing supply base is not proof of a defect — the commodity may simply need fewer operators now. A widening one is not a reason to hold anything. Both are observations about structure.

## The data under this page

Every observation this report is computed from, as one CSV — one row per chain read, timestamps in UTC:

```
assay history --csv --out series-2026-12-01.csv
```

The columns are the measurements themselves, not the readings above. The readings are derived; the CSV is what a reader can check them against.

Three things identify this page: the date in its title, the version in its footer, and the block range under Coverage. The date names the day, not a frozen file — re-running the report later the same day rewrites it with the reads that have since arrived, over a window that ends at a later block. A citation of a number here should name the block it was read at, or the CSV beside it.

### What each column is

| column | meaning |
| --- | --- |
| `netuid` | Subnet id on the network read. |
| `observed_at_utc` | When the metagraph was read, UTC to the minute. |
| `block` | Chain block at that read; empty when the node reported none. |
| `name` | Subnet name as the chain reported it then — not a stable label. |
| `registered_miners` | Miner UIDs registered in the metagraph at that read. |
| `validators` | Validator UIDs in the metagraph at that read. |
| `earning_miners` | Registered miners whose incentive was above zero. |
| `earning_fraction` | earning_miners / registered_miners. |
| `earning_gini` | Gini of incentive across the paid miners only. 0 = those paid split it evenly; 1 = one of them took all of it. This is the column the scan ranks on. |
| `top1_of_earning` | The largest paid miner's incentive / the sum over paid miners. A share of the paid set, not of total emission. |
| `incentive_gini_all` | Gini across every registered miner, the idle majority included. Mostly structural — hundreds of registered UIDs earn nothing — so it is context, never a ranking signal. |
| `earning_uids` | Space-separated UIDs of the miners that earned, ascending. |
| `network` | Chain the read came from — `finney`, `test`, or whatever `--network` was given. Empty on rows written before 0.9.13, which did not record it; empty means not recorded, not "mainnet". |

The same table prints on its own with `assay history --csv-docs`, so a copy of the CSV does not have to travel with the page that cites it.

_generated by assay-bittensor 0.9.13_

