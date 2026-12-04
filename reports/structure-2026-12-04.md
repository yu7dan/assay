# Subnet structure report — 2026-12-04

What changed in the paid set of every Bittensor subnet the recorder reads, since the first observation. Produced by `assay history`; every number below is a recorded measurement, not an estimate.

## Coverage

- **132 of 132** subnets the chain listed at the newest pass — the panel is the whole network as the chain reported it
- **130** subnets with enough history to read
- **2** subnets still below three observations: 86 (OnSale, 1 point), 131 (Unidroid, 1 point)
- observation window: 2026-11-28T16:04Z → 2026-12-04T02:48Z (5.4 days at the widest)
- block window: 9,604,793 → 9,645,693 — the earliest first block and the latest last block, at both ends of every series
- panel window: 2026-12-04T02:47Z → 2026-12-04T02:48Z (0.0 days, blocks 9,644,303 → 9,645,693) — the 132 reads inside the passes that read the panel as it stands now; the store's window above is wider because it also counts reads a narrower record took
- chain: `finney` on 512 of 634 reads; the other 122 predate the field
- **634** chain reads, one per line of the JSONL store — 132 in the 1 full pass, 502 in the earlier records
- **1 pass** of 132 subnets

Which subnets these are: the registered subnets with the most neurons on the chain — netuid 0, the root, excluded — 132 of them at the newest pass. The ranking is size, not anything this project thinks looks interesting, and the same rule picks the panel on every pass.

The chain listed 132 non-root subnets when that pass ranked the panel, and the panel is all of them: this store covers the whole network as the chain reported it.

All 132 subnets were read on every one of the 1 full pass — the panel has not lost or gained a member.

11 earlier records, narrower than the panel, also read 130 panel members (all but 86, 131), so those series start before the panel's first pass. The panel's own window is the full-pass one under Coverage; the store's is the wider number, and the difference is these records.

A subnet that leaves the top set stops being observed until it returns. It stays in the store and is counted here rather than being dropped, because a panel that silently discards its dropouts is not a longitudinal record.

## Moving

| netuid | subnet | pts | days | blocks | paid miners | Δ | top-1 | Δ | top-1 over the window | paid count, read by read | reading |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 121 | sundae_bar | 3 | 0.5 | 9,641,963 → 9,644,376 | 1 → 0 | -1 | — → — | — | — | 1 · 0 · 0 | stopped paying miners |
| 54 | Yanez | 3 | 0.5 | 9,641,874 → 9,644,346 | 79 → 76 | -3 | 2.1% → 99.5% | +97.3% | 2.1%–99.5% | 79 · 76 · 76 | supply base narrowing on both measures |
| 81 | Reliquary | 3 | 0.5 | 9,641,891 → 9,644,358 | 20 → 9 | -11 | 13.0% → 56.4% | +43.4% | 13.0%–56.4% | 20 · 9 · 9 | supply base narrowing on both measures |
| 97 | Ingot | 3 | 0.5 | 9,641,900 → 9,644,365 | 3 → 2 | -1 | 33.3% → 50.0% | +16.7% | 33.3%–50.0% | 3 · 2 · 2 | supply base narrowing on both measures |
| 18 | Zeus | 11 | 4.7 | 9,611,776 → 9,644,310 | 33 → 31 | -2 | 41.6% → 56.5% | +14.9% | 32.5%–59.2% | 33 · 33 · 33 · 33 · 33 · 32 · 32 · 32 · 32 · 31 · 31 | supply base narrowing on both measures |
| 117 | everyframe.studio | 3 | 0.5 | 9,641,988 → 9,644,382 | 23 → 22 | -1 | 13.8% → 24.3% | +10.6% | 13.8%–24.3% | 23 · 22 · 22 | supply base narrowing on both measures |
| 92 | REAX | 3 | 0.5 | 9,641,898 → 9,644,362 | 240 → 239 | -1 | 30.7% → 37.9% | +7.2% | 30.7%–37.9% | 240 · 239 · 239 | fewer paid miners |
| 51 | lium.io | 3 | 0.5 | 9,641,871 → 9,644,345 | 70 → 61 | -9 | 16.2% → 21.2% | +5.0% | 16.2%–21.2% | 70 · 61 · 61 | fewer paid miners |
| 76 | Ormas | 3 | 0.5 | 9,641,888 → 9,644,356 | 5 → 2 | -3 | 47.9% → 50.2% | +2.3% | 47.9%–50.2% | 5 · 2 · 2 | fewer paid miners |
| 64 | Chutes | 4 | 5.4 | 9,604,793 → 9,644,350 | 13 → 10 | -3 | 18.8% → 21.0% | +2.2% | 18.8%–21.0% | 13 · 11 · 10 · 10 | fewer paid miners |
| 6 | Numinous | 11 | 4.7 | 9,611,780 → 9,644,317 | 162 → 138 | -24 | 7.2% → 8.1% | +0.9% | 7.2%–8.9% | 162 · 154 · 155 · 152 · 151 · 142 · 144 · 144 · 144 · 138 · 138 | fewer paid miners |
| 45 | AlphaRidge.ai | 3 | 0.5 | 9,641,868 → 9,644,342 | 198 → 187 | -11 | 5.0% → 5.7% | +0.8% | 5.0%–5.7% | 198 · 187 · 187 | fewer paid miners |
| 24 | ms.computer | 11 | 4.7 | 9,611,770 → 9,644,303 | 978 → 905 | -73 | 0.7% → 1.4% | +0.7% | 0.7%–3.2% | 978 · 957 · 943 · 951 · 867 · 942 · 884 · 932 · 932 · 905 · 905 | fewer paid miners |
| 38 | ChronoLLM | 3 | 0.5 | 9,641,861 → 9,644,338 | 8 → 7 | -1 | 47.5% → 47.0% | -0.6% | 47.0%–47.5% | 8 · 7 · 7 | fewer paid miners |
| 41 | Almanac | 3 | 0.5 | 9,641,865 → 9,644,340 | 110 → 109 | -1 | 17.3% → 17.1% | -0.2% | 17.1%–17.3% | 110 · 109 · 109 | fewer paid miners |
| 22 | Desearch | 11 | 4.7 | 9,611,790 → 9,644,330 | 243 → 242 | -1 | 0.6% → 0.5% | 0.0% | 0.5%–2.9% | 243 · 242 · 244 · 244 · 241 · 238 · 242 · 244 · 244 · 242 · 242 | fewer paid miners |
| 101 | Tag101 | 3 | 0.5 | 9,641,906 → 9,644,368 | 243 → 241 | -2 | 0.6% → 0.6% | 0.0% | 0.6%–0.6% | 243 · 241 · 241 | fewer paid miners |
| 25 | UR | 11 | 4.7 | 9,611,791 → 9,644,331 | 9 → 11 | +2 | 25.4% → 70.3% | +44.9% | 25.4%–70.3% | 9 · 9 · 9 · 10 · 11 · 11 · 11 · 11 · 11 · 11 · 11 | mixed — more miners, but more concentrated |
| 1 | Apex | 11 | 4.7 | 9,611,776 → 9,644,310 | 2 → 3 | +1 | 70.1% → 40.1% | -30.0% | 35.1%–70.1% | 2 · 2 · 2 · 3 · 3 · 3 · 4 · 3 · 3 · 3 · 3 | supply base widening |
| 2 | DaniLabs | 11 | 4.7 | 9,611,776 → 9,644,311 | 3 → 11 | +8 | 33.6% → 9.2% | -24.3% | 9.1%–50.5% (10 of 11 reads) | 3 · 3 · 2 · 2 · 10 · 0 · 11 · 11 · 11 · 11 · 11 | supply base widening |
| 61 | RedTeam | 3 | 0.5 | 9,641,878 → 9,644,348 | 6 → 17 | +11 | 44.9% → 21.3% | -23.7% | 21.3%–44.9% | 6 · 17 · 17 | supply base widening |
| 7 | Tensorader | 6 | 2.2 | 9,628,928 → 9,644,318 | 24 → 85 | +61 | 22.7% → 6.5% | -16.2% | 5.1%–22.7% | 24 · 55 · 78 · 78 · 85 · 85 | supply base widening |
| 28 | SayGM | 11 | 4.7 | 9,611,792 → 9,644,332 | 120 → 134 | +14 | 22.7% → 9.0% | -13.7% | 6.7%–45.4% | 120 · 120 · 114 · 113 · 120 · 127 · 121 · 126 · 126 · 134 · 134 | supply base widening |
| 114 | bitts.io | 3 | 0.5 | 9,641,960 → 9,644,374 | 45 → 57 | +12 | 53.3% → 42.8% | -10.5% | 42.8%–53.3% | 45 · 57 · 57 | supply base widening |
| 132 | kitani | 3 | 0.5 | 9,641,993 → 9,644,386 | 45 → 65 | +20 | 13.4% → 6.9% | -6.6% | 6.9%–13.4% | 45 · 65 · 65 | supply base widening |
| 53 | engy | 3 | 0.5 | 9,641,873 → 9,644,345 | 6 → 7 | +1 | 45.8% → 40.2% | -5.6% | 40.2%–45.8% | 6 · 7 · 7 | supply base widening |
| 34 | Yugos | 3 | 0.5 | 9,641,856 → 9,644,335 | 2 → 3 | +1 | 90.0% → 85.0% | -5.0% | 85.0%–90.0% | 2 · 3 · 3 | supply base widening |
| 19 | blockmachine | 11 | 4.7 | 9,611,787 → 9,644,326 | 34 → 34 | +0 | 19.8% → 15.3% | -4.6% | 15.3%–19.8% | 34 · 36 · 36 · 35 · 35 · 35 · 32 · 32 · 32 · 34 · 34 | less concentrated |
| 4 | Targon | 11 | 4.7 | 9,611,780 → 9,644,316 | 2 → 2 | +0 | 71.5% → 68.2% | -3.3% | 68.2%–71.5% | 2 · 2 · 2 · 2 · 2 · 2 · 2 · 2 · 2 · 2 · 2 | less concentrated |
| 11 | TrajectoryRL | 11 | 4.7 | 9,611,783 → 9,644,321 | 0 → 4 | +4 | — → 42.0% | — | 42.0%–75.1% (9 of 11 reads) | 0 · 0 · 2 · 2 · 2 · 2 · 2 · 2 · 2 · 4 · 4 | more paid miners, no share to compare against |
| 14 | Cacheon | 11 | 4.7 | 9,611,786 → 9,644,324 | 0 → 3 | +3 | — → 50.4% | — | 50.4%–89.0% (7 of 11 reads) | 0 · 2 · 1 · 3 · 2 · 3 · 3 · 1 · 1 · 3 · 3 | more paid miners, no share to compare against |
| 70 | Fugal | 3 | 0.5 | 9,641,990 → 9,644,384 | 0 → 1 | +1 | — → — | — | — | 0 · 1 · 1 | more paid miners, no share to compare against |

## Unchanged

29 subnet(s) finished the window with the same paid count they started it with, and a top-1 share the reading calls no direction: 116 (Carbon), 96 (Verathos), 77 (Liquidity), 118 (Ditto), 8 (Vanta), 88 (Investing), 89 (InfiniteQuant), 106 (Nodexo), 12 (Horde), 80 (OpenRoboto), 123 (MANTIS), 107 (Minos), 5 (Hone), 3 (Teutonic), 30 (Endure Network), 37 (Aurelius), 39 (Kokoah), 56 (Gradients), 58 (Attune), 63 (Enigma), 67 (Harnyx), 82 (Noah), 85 (Vidaio), 102 (ConnitoAI), 108 (ChipForge), 111 (Claims), 124 (Swarm), 125 (Refinery), 127 (Zils).

13 subnet(s) gained paid miners while the share held inside that range — the count moved and the structure did not: 50 (Synth) 92 → 94, 71 (Leadpoet) 3 → 6, 15 (ORO) 78 → 86, 42 (CADmind) 5 → 7, 79 (MVTRX) 244 → 248, 83 (CliqueAI) 235 → 236, 75 (Hippius) 41 → 60, 13 (Data Universe) 241 → 243, 33 (ReadyAI) 245 → 247, 105 (Beam) 159 → 165, 31 (rec4ll) 245 → 250, 62 (Ridges) 39 → 40, 32 (ItsAI) 239 → 242. They are listed here rather than in the table above because the reading is about structure; the count is in the CSV.

1 subnet(s) moved their paid count by nothing, but at least one end of their window paid fewer than two miners — a share of a set that size is fixed before it is read, so there is no concentration for the reading to call a direction: 17 (404—GEN) paid 1 then 1.

**12 paid exactly one miner on every read** — 9 (iota), 35 (TTedu), 43 (Graphite), 49 (Nepher Robotics), 55 (NIOME), 57 (Roa), 65 (True Performance Network), 66 (conjectures), 68 (NOVA), 90 (KubeTEE), 91 (cascade), 120 (Affine). A paid set of one has no concentration to hold: that single UID took the whole miner payout each time, which is what a set of one means rather than something the window measured. The registered count is in the CSV, and that is the number to read beside this one.

**43 more paid no miner at all** — 0 UIDs earned on every read: 10 (Pareton), 16 (bitads), 20 (Witness), 21 (AdTAO), 23 (Trishool), 26 (Pocket), 27 (Komms), 29 (hoτfloaτ), 36 (Weir), 40 (Ralph), 44 (Score), 46 (Instant), 47 (Optia), 48 (Quantum Compute), 52 (Dojo), 59 (agent-arena), 60 (Bitsec.ai), 69 (Herald), 72 (coldev), 73 (Elenost), 74 (Gittensor), 78 (Sentinel), 84 (Soren), 87 (Provenonce), 93 (Bitcast), 94 (Cathedral), 95 (Actual), 98 (NeverPlayAlone), 99 (Axonry), 100 (Cortex), 103 (Terza Inference), 104 (TAOstatus), 109 (armeni), 110 (Green Compute), 112 (THOR), 113 (Elo), 115 (MoirAI), 119 (CapabilityForge Next), 122 (CookingTAO), 126 (Attelier), 128 (ByteLeap), 129 (Microtensor), 130 (sha). They are listed separately because stability is the wrong word for them: a subnet whose miner payout is zero on every read has no payout structure to hold, and the zero is the observation.

Of the 130 subnets with enough history to read, 1 stopped paying their miners entirely, 29 held their structure, 13 gained paid miners while the share held, 1 had a window end with no share to compare, 12 paid exactly one miner on every read, 43 paid no miner on any read, 5 narrowed on both measures, 11 paid fewer miners, 1 paid more miners into a more concentrated set, 3 paid more miners with no earlier share to compare against, 9 widened, 2 became less concentrated. Among the 32 that moved, the paid-set count moved by a median of 2.5 UIDs, from 0 to 73 — a zero there means the count held while the concentration shifted. How much that means depends on the size of the paid set: one miner joining a set of three is a different event from one miner joining a set of nine hundred, so the counts sit in the table beside the reading. Every one of the 32 rows ended on a paid count an earlier read had already held. Over 5.4 days this is not a finding about the network; it becomes one as the window lengthens.

## What a single read would have got wrong

Each of these subnets had a direction earlier in the window that the window has since overturned. Both readings are correct about the reads they were computed from; only the series says which one survived.

- **netuid 18** (Zeus): after 4 of 11 reads it looked like *less concentrated*. Over the full 4.7 days the reading is *supply base narrowing on both measures*.
- **netuid 2** (DaniLabs): after 3 of 11 reads it looked like *supply base narrowing on both measures*. Over the full 4.7 days the reading is *supply base widening*.
- **netuid 28** (SayGM): after 3 of 11 reads it looked like *supply base narrowing on both measures*. Over the full 4.7 days the reading is *supply base widening*.
- **netuid 19** (blockmachine): after 7 of 11 reads it looked like *fewer paid miners*. Over the full 4.7 days the reading is *less concentrated*.

This is the reason the tool records instead of sampling. A snapshot cannot be wrong — it has nothing to be wrong about yet.

## How to read this

`paid miners` is the number of UIDs that earned anything in the epoch observed. `top-1` is the largest single supplier's share of that paid set. A paid set shrinking while top-1 rises is the shape a subnet would have if it came to depend on one operator. The longest series here is netuid 8's 12 reads over 5.4 days, and that cannot show that it has.

`top-1` and `Δ` are the first and last read. `top-1 over the window` is every read: the lowest and highest share seen, which is why it can be wider than the pair beside it. Where it is, the subnet's concentration moved in both directions during the window and the delta describes two endpoints rather than a trend.

A word for the direction is only printed when top-1 moves by more than **10 points** between the first and last read, or by more than **2 points** the other way; a smaller movement prints as no direction, and the Δ beside it is still the measured change. The two bands are not the same size, and neither is read from a subnet's code — no subnet defines what "more concentrated" means, so this is the report's own line for when the word is worth printing, stated here so a label can be checked against the numbers next to it. Every read is in the CSV for a reader who would draw that line somewhere else.

A share is only read off a paid set of **two or more miners**. With nobody paid the profile records 0.0 and with exactly one paid miner that miner holds 1.0 — both are arithmetic, not observations about concentration, so those reads print `—` and the window range says how many reads it was taken from. That is why a row can show a paid count that moved and no `Δ` for top-1: the count was measured at both ends and the share was not.

**stopped paying miners** describes the last read, not the distance between two of them: the subnet paid at least one miner earlier in the window, paid none at the last read, and still had miners registered at that read — so the zero is in the payout, not in the read. That separates it from a subnet that paid nobody on every read, which had no miner payout to lose. 1 subnet ended the window that way: netuid 121 (sundae_bar: 1 paid at an earlier read, 248 miners still registered at the last).

`blocks` is the chain height at those two reads, for that subnet. It is the pair to quote when citing a row: the values beside it were read from the state of the chain at that height, and Coverage's range is the whole panel's, not this subnet's. A side with no recorded block reads `—` rather than borrowing its neighbour's.

`paid count, read by read` is the paid-set count at every read, oldest first — the same values the pair and its `Δ` are two of. It is there because a Δ is one number and does not say how many reads it is made of: `978 → 867` can be a fall that happened over four reads or the gap between two samples of a count that never repeats, and the row showed `-111` either way. Nothing is computed from it here — a reader compares it with the Δ beside it, and with the CSV below.

**This is not investment advice and says nothing about price.** A narrowing supply base is not proof of a defect — the commodity may simply need fewer operators now. A widening one is not a reason to hold anything. Both are observations about structure.

## The data under this page

Every observation this report is computed from is written beside this file, by the same command that wrote it: `series-2026-12-04.csv`, one row per chain read, timestamps in UTC, with its column dictionary in `series-2026-12-04.columns.md`.

A copy of this page that did not travel with those two files can recreate both:

```
assay history --all --csv --out series-2026-12-04.csv
assay history --csv-docs --out series-2026-12-04.columns.md
```

The columns are the measurements themselves, not the readings above. The readings are derived; the CSV is what a reader can check them against.

When Coverage prints two windows, quote the panel window: that is the one the table is computed from, and the store's is only longer because of a narrower earlier record.

A citation of this page should carry the hash of its export, not only its date: series-2026-12-04.csv — 634 rows, last block 9,645,693 — has sha256 9fe19189996483c8e5f9ee4d993ca38ade180da55dc655724a6291b30651d47b. The file name carries a day, not a frozen document: re-running the report later the same day rewrites it with the reads that have since arrived, over a window that ends at a later block. A citation of a single number should name the block it was read at instead — every table row prints its own pair — and any copy of the export can be checked against the hash above, without this tool, with: shasum -a 256 series-2026-12-04.csv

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
| `network_subnets` | Non-root subnets the chain listed when this pass ranked its panel — the denominator of every coverage claim. The panel is a prefix of that list, so `network_subnets` equal to the widest pass means the store holds the whole network and a larger number means it does not. Empty on rows taken before 0.9.47 and on passes that read named netuids without ranking the registry: empty means not recorded, never zero. |

The same table prints on its own with `assay history --csv-docs`, so a copy of the CSV does not have to travel with the page that cites it.

_Generated by assay-bittensor 0.9.47 on 2026-12-04 10:56 +0800 (2026-12-04T02:56Z) — the version that wrote this page; the sha256 above is the rows it wrote. Observation times are the recorder's, not a market's._

