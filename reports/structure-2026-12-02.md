# Subnet structure report — 2026-12-02

What changed in the paid set of the largest Bittensor subnets since the first observation. Produced by `assay history`; every number below is a recorded measurement, not an estimate.

## Coverage

- **32** subnets recorded
- **30** subnets with enough history to read
- **2** subnets still below three observations: 7 (Tensorader, 1 point), 64 (Chutes, 1 point)
- observation window: 2026-11-28T16:04Z → 2026-12-01T22:18Z (3.3 days at the widest)
- block window: 9,604,793 → 9,629,950 — the earliest first block and the latest last block, at both ends of every series
- panel window: 2026-11-29T09:42Z → 2026-12-01T22:18Z (2.5 days, blocks 9,611,770 → 9,629,950), the 180 reads inside the full passes — what the table below is computed from; the store's window above is wider than this one
- chain: `finney` on 60 of 182 reads; the other 122 predate the field
- **182** chain reads, one per line of the JSONL store — 180 in the 6 full passes, 2 in the earlier record
- **6** recording passes of 30 subnets each

Which subnets these are: the recorder is invoked as `assay history --record --top 30`, which takes the registered subnets with the most neurons on the chain — netuid 0, the root, excluded. The ranking is size, not anything this project thinks looks interesting, and the same rule picks the panel on every pass.

The ranking is re-taken each pass, so membership can shift. Of the 31 subnets the full passes cover, 29 were read on all 6 of them; these were not: 7 (Tensorader, 1 of 6), 31 (rec4ll, 5 of 6).

One more subnet is in the store without a full pass behind it: 64 (Chutes, once, 2026-11-28T16:04Z). That is an ad-hoc record taken before the panel was set, not a member of it — which is why Coverage lists it with a point count and no reading.

The same record also read 1 panel member (8), so that series starts before the panel's first pass. The panel's own window is the full-pass one under Coverage; the store's is the wider number, and the difference is this record.

A subnet that leaves the top set stops being observed until it returns. It stays in the store and is counted here rather than being dropped, because a panel that silently discards its dropouts is not a longitudinal record.

## Moving

| netuid | subnet | pts | days | blocks | paid miners | Δ | top-1 | Δ | top-1 over the window | paid count, read by read | reading |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2 | DaniLabs | 6 | 2.5 | 9,611,776 → 9,629,949 | 3 → 0 | -3 | 33.6% → — | — | 12.4%–50.5% (5 of 6 reads) | 3 · 3 · 2 · 2 · 10 · 0 | stopped paying miners |
| 18 | Zeus | 6 | 2.5 | 9,611,776 → 9,628,932 | 33 → 32 | -1 | 41.6% → 32.5% | -9.1% | 32.5%–59.2% | 33 · 33 · 33 · 33 · 33 · 32 | fewer paid miners |
| 22 | Desearch | 6 | 2.5 | 9,611,790 → 9,628,936 | 243 → 238 | -5 | 0.6% → 2.9% | +2.3% | 0.5%–2.9% | 243 · 242 · 244 · 244 · 241 · 238 | fewer paid miners |
| 15 | ORO | 6 | 2.5 | 9,611,786 → 9,628,935 | 78 → 76 | -2 | 94.2% → 95.3% | +1.1% | 94.0%–95.4% | 78 · 81 · 73 · 75 · 74 · 76 | fewer paid miners |
| 6 | Numinous | 6 | 2.5 | 9,611,780 → 9,628,928 | 162 → 142 | -20 | 7.2% → 7.8% | +0.6% | 7.2%–8.9% | 162 · 154 · 155 · 152 · 151 · 142 | fewer paid miners |
| 24 | ms.computer | 6 | 2.5 | 9,611,770 → 9,628,931 | 978 → 942 | -36 | 0.7% → 0.7% | 0.0% | 0.7%–3.2% | 978 · 957 · 943 · 951 · 867 · 942 | fewer paid miners |
| 13 | Data Universe | 6 | 2.5 | 9,611,785 → 9,628,934 | 241 → 234 | -7 | 0.5% → 0.5% | 0.0% | 0.5%–0.5% | 241 · 239 · 240 · 238 · 238 · 234 | fewer paid miners |
| 25 | UR | 6 | 2.5 | 9,611,791 → 9,628,937 | 9 → 11 | +2 | 25.4% → 70.2% | +44.8% | 25.4%–70.2% | 9 · 9 · 9 · 10 · 11 · 11 | mixed — more miners, but more concentrated |
| 1 | Apex | 6 | 2.5 | 9,611,776 → 9,629,944 | 2 → 3 | +1 | 70.1% → 40.1% | -29.9% | 40.1%–70.1% | 2 · 2 · 2 · 3 · 3 · 3 | supply base widening |
| 28 | SayGM | 6 | 2.5 | 9,611,792 → 9,628,937 | 120 → 127 | +7 | 22.7% → 7.3% | -15.4% | 7.3%–45.4% | 120 · 120 · 114 · 113 · 120 · 127 | supply base widening |
| 19 | blockmachine | 6 | 2.5 | 9,611,787 → 9,628,935 | 34 → 35 | +1 | 19.8% → 16.6% | -3.2% | 16.6%–19.8% | 34 · 36 · 36 · 35 · 35 · 35 | supply base widening |
| 11 | TrajectoryRL | 6 | 2.5 | 9,611,783 → 9,628,934 | 0 → 2 | +2 | — → 50.0% | — | 50.0%–75.1% (4 of 6 reads) | 0 · 0 · 2 · 2 · 2 · 2 | more paid miners, no share to compare against |
| 14 | Cacheon | 6 | 2.5 | 9,611,786 → 9,628,935 | 0 → 3 | +3 | — → 59.7% | — | 59.7%–89.0% (4 of 6 reads) | 0 · 2 · 1 · 3 · 2 · 3 | more paid miners, no share to compare against |

## Unchanged

6 subnet(s) finished the window with the same paid count they started it with, and a top-1 share the reading calls no direction: 116 (Carbon), 8 (Vanta), 4 (Targon), 5 (Hone), 3 (Teutonic), 58 (Attune).

2 subnet(s) gained paid miners while the share held inside that range — the count moved and the structure did not: 42 (CADmind) 5 → 6, 31 (rec4ll) 245 → 250. They are listed here rather than in the table above because the reading is about structure; the count is in the CSV.

**3 paid exactly one miner on every read** — 9 (iota), 17 (404—GEN), 120 (Affine). A paid set of one has no concentration to hold: that single UID took the whole miner payout each time, which is what a set of one means rather than something the window measured. The registered count is in the CSV, and that is the number to read beside this one.

**6 more paid no miner at all** — 0 UIDs earned on every read: 10 (Pareton), 20 (Witness), 21 (AdTAO), 23 (Trishool), 27 (Komms), 29 (hoτfloaτ). They are listed separately because stability is the wrong word for them: a subnet whose miner payout is zero on every read has no payout structure to hold, and the zero is the observation.

Of the 30 subnets with enough history to read, 1 stopped paying their miners entirely, 6 held their structure, 2 gained paid miners while the share held, 3 paid exactly one miner on every read, 6 paid no miner on any read, 6 paid fewer miners, 1 paid more miners into a more concentrated set, 2 paid more miners with no earlier share to compare against, 3 widened. Among the 13 that moved, the paid-set count moved by a median of 3 UIDs, from 1 to 36 — a zero there means the count held while the concentration shifted. How much that means depends on the size of the paid set: one miner joining a set of three is a different event from one miner joining a set of nine hundred, so the counts sit in the table beside the reading. For 8 of the 13 rows the final paid count appears in no earlier read, so the Δ there rests on one observation rather than on the window; the column beside it prints every read, which is what separates a fall across the window from two samples of a count that moves. Over 2.5 days this is not a finding about the network; it becomes one as the window lengthens.

## What a single read would have got wrong

Each of these subnets had a direction earlier in the window that the window has since overturned. Both readings are correct about the reads they were computed from; only the series says which one survived.

- **netuid 2** (DaniLabs): after 5 of 6 reads it looked like *supply base widening*. Over the full 2.5 days the reading is *stopped paying miners*.
- **netuid 18** (Zeus): after 4 of 6 reads it looked like *less concentrated*. Over the full 2.5 days the reading is *fewer paid miners*.
- **netuid 28** (SayGM): after 3 of 6 reads it looked like *supply base narrowing on both measures*. Over the full 2.5 days the reading is *supply base widening*.

This is the reason the tool records instead of sampling. A snapshot cannot be wrong — it has nothing to be wrong about yet.

## How to read this

`paid miners` is the number of UIDs that earned anything in the epoch observed. `top-1` is the largest single supplier's share of that paid set. A paid set shrinking while top-1 rises is the shape a subnet would have if it came to depend on one operator. The longest series here is netuid 8's 7 reads over 3.3 days, and that cannot show that it has.

`top-1` and `Δ` are the first and last read. `top-1 over the window` is every read: the lowest and highest share seen, which is why it can be wider than the pair beside it. Where it is, the subnet's concentration moved in both directions during the window and the delta describes two endpoints rather than a trend.

A word for the direction is only printed when top-1 moves by more than **10 points** between the first and last read, or by more than **2 points** the other way; a smaller movement prints as no direction, and the Δ beside it is still the measured change. The two bands are not the same size, and neither is read from a subnet's code — no subnet defines what "more concentrated" means, so this is the report's own line for when the word is worth printing, stated here so a label can be checked against the numbers next to it. Every read is in the CSV for a reader who would draw that line somewhere else.

A share is only read off a paid set of **two or more miners**. With nobody paid the profile records 0.0 and with exactly one paid miner that miner holds 1.0 — both are arithmetic, not observations about concentration, so those reads print `—` and the window range says how many reads it was taken from. That is why a row can show a paid count that moved and no `Δ` for top-1: the count was measured at both ends and the share was not.

**stopped paying miners** describes the last read, not the distance between two of them: the subnet paid at least one miner earlier in the window, paid none at the last read, and still had miners registered at that read — so the zero is in the payout, not in the read. That separates it from a subnet that paid nobody on every read, which had no miner payout to lose. 1 subnet ended the window that way: netuid 2 (DaniLabs: 10 paid at an earlier read, 249 miners still registered at the last).

`blocks` is the chain height at those two reads, for that subnet. It is the pair to quote when citing a row: the values beside it were read from the state of the chain at that height, and Coverage's range is the whole panel's, not this subnet's. A side with no recorded block reads `—` rather than borrowing its neighbour's.

`paid count, read by read` is the paid-set count at every read, oldest first — the same values the pair and its `Δ` are two of. It is there because a Δ is one number and does not say how many reads it is made of: `978 → 867` can be a fall that happened over four reads or the gap between two samples of a count that never repeats, and the row showed `-111` either way. Nothing is computed from it here — a reader compares it with the Δ beside it, and with the CSV below.

**This is not investment advice and says nothing about price.** A narrowing supply base is not proof of a defect — the commodity may simply need fewer operators now. A widening one is not a reason to hold anything. Both are observations about structure.

## The data under this page

Every observation this report is computed from is written beside this file, by the same command that wrote it: `series-2026-12-02.csv`, one row per chain read, timestamps in UTC, with its column dictionary in `series-2026-12-02.columns.md`.

A copy of this page that did not travel with those two files can recreate both:

```
assay history --all --csv --out series-2026-12-02.csv
assay history --csv-docs --out series-2026-12-02.columns.md
```

The columns are the measurements themselves, not the readings above. The readings are derived; the CSV is what a reader can check them against.

When Coverage prints two windows, quote the panel window: that is the one the table is computed from, and the store's is only longer because of a narrower earlier record.

A citation of this page should carry the hash of its export, not only its date: series-2026-12-02.csv — 182 rows, last block 9,629,950 — has sha256 092c1314f8765c9825d86f42057f7185e1a52e6fe241b720c3aaec7ab1e274d4. The file name carries a day, not a frozen document: re-running the report later the same day rewrites it with the reads that have since arrived, over a window that ends at a later block. A citation of a single number should name the block it was read at instead — every table row prints its own pair — and any copy of the export can be checked against the hash above, without this tool, with: shasum -a 256 series-2026-12-02.csv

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
| `top1_of_earning` | The largest paid miner's incentive / the sum over paid miners. A share of the paid set, not of total emission. With `earning_miners` 0 or 1 the value is fixed by arithmetic — 0.0 and 1.0 respectively — so it is not a reading of concentration; the report prints those as — and the code that computes a range from this column drops them. |
| `incentive_gini_all` | Gini across every registered miner, the idle majority included. Mostly structural — hundreds of registered UIDs earn nothing — so it is context, never a ranking signal. |
| `earning_uids` | Space-separated UIDs of the miners that earned, ascending. |
| `network` | Chain the read came from — `finney`, `test`, or whatever `--network` was given. Empty on rows written before 0.9.13, which did not record it; empty means not recorded, not "mainnet". |
| `pass` | Which recording pass this row was taken in, numbered from 1 oldest first. A pass is one recorder invocation — every read within 20 minutes of the one before it — so the rows sharing a number were read together. A report's panel window comes from the passes that read the whole panel, which is the number of subnets in the widest pass; with this column that is a count over the rows rather than a rule the reader has to infer from minute-round timestamps. |

The same table prints on its own with `assay history --csv-docs`, so a copy of the CSV does not have to travel with the page that cites it.

_Generated by assay-bittensor 0.9.41 on 2026-12-02 09:21 +0800 (2026-12-02T01:21Z) — the version that wrote this page; the sha256 above is the rows it wrote. Observation times are the recorder's, not a market's._

