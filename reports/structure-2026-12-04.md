# Subnet structure report — 2026-12-04

What changed in the paid set of every Bittensor subnet the recorder reads, since the first observation. Produced by `assay history`; every number below is a recorded measurement, not an estimate.

## Coverage

- **132 of 132** subnets the chain listed at the newest pass
- **130** subnets with enough history to read
- **2** subnets still below three observations: 86 (2 points), 131 (2 points)
- observation window: 2026-11-28T16:04Z → 2026-12-04T10:34Z (5.8 days at the widest)
- block window: 9,604,793 → 9,648,024 — the earliest first block and the latest last block, at both ends of every series
- panel window: 2026-12-04T02:47Z → 2026-12-04T10:34Z (0.3 days, blocks 9,644,303 → 9,648,024) — the 264 reads inside the passes that read the panel as it stands now; the store's window above is wider because it also counts reads a narrower record took
- chain: `finney` on 644 of 766 reads; the other 122 predate the field
- **766** chain reads, one per line of the JSONL store — 264 in the 2 full passes, 502 in the earlier records
- **2 passes** of 132 subnets each

Which subnets these are: the registered subnets with the most neurons on the chain — netuid 0, the root, excluded — 132 of them at the newest pass. The ranking is size, not anything this project thinks looks interesting, and the same rule picks the panel on every pass.

The chain listed 132 non-root subnets when that pass ranked the panel, and the panel is all of them: this store covers the whole network as the chain reported it.

All 132 subnets were read on every one of the 2 full passes — the panel has not lost or gained a member.

11 earlier records, narrower than the panel, also read 130 panel members (all but 86, 131), so those series start before the panel's first pass. The panel's own window is the full-pass one under Coverage; the store's is the wider number, and the difference is these records.

A subnet that leaves the top set stops being observed until it returns. It stays in the store and is counted here rather than being dropped, because a panel that silently discards its dropouts is not a longitudinal record.

## Moving

| netuid | subnet | pts | days | blocks | paid miners | Δ | top-1 | Δ | top-1 over the window | paid count, read by read | reading |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 55 | NIOME | 4 | 0.8 | 9,641,875 → 9,647,965 | 1 → 0 | -1 | — → — | — | — | 1 · 1 · 1 · 0 | stopped paying miners |
| 121 | sundae_bar | 4 | 0.8 | 9,641,963 → 9,648,004 | 1 → 0 | -1 | — → — | — | — | 1 · 0 · 0 · 0 | stopped paying miners |
| 102 | ConnitoAI | 4 | 0.8 | 9,641,953 → 9,647,994 | 28 → 3 | -25 | 3.6% → 33.3% | +29.8% | 3.6%–33.3% | 28 · 28 · 28 · 3 | supply base narrowing on both measures |
| 18 | Zeus | 12 | 5.0 | 9,611,776 → 9,647,912 | 33 → 31 | -2 | 41.6% → 65.3% | +23.7% | 32.5%–65.3% | 33 · 33 · 33 · 33 · 33 · 32 · 32 · 32 · 32 · 31 · 31 · 31 | supply base narrowing on both measures |
| 97 | Ingot | 4 | 0.8 | 9,641,900 → 9,647,988 | 3 → 2 | -1 | 33.3% → 50.0% | +16.7% | 33.3%–50.0% | 3 · 2 · 2 · 2 | supply base narrowing on both measures |
| 117 | everyframe.studio | 4 | 0.8 | 9,641,988 → 9,648,013 | 23 → 18 | -5 | 13.8% → 26.3% | +12.6% | 13.8%–26.3% | 23 · 22 · 22 · 18 | supply base narrowing on both measures |
| 4 | Targon | 12 | 5.0 | 9,611,780 → 9,647,921 | 2 → 1 | -1 | 71.5% → — | — | 68.2%–71.5% (11 of 12 reads) | 2 · 2 · 2 · 2 · 2 · 2 · 2 · 2 · 2 · 2 · 2 · 1 | fewer paid miners |
| 67 | Harnyx | 4 | 0.8 | 9,641,883 → 9,647,972 | 122 → 108 | -14 | 30.8% → 19.6% | -11.2% | 19.6%–30.8% | 122 · 122 · 122 · 108 | fewer paid miners |
| 92 | REAX | 4 | 0.8 | 9,641,898 → 9,647,985 | 240 → 210 | -30 | 30.7% → 37.5% | +6.8% | 30.7%–37.9% | 240 · 239 · 239 · 210 | fewer paid miners |
| 51 | lium.io | 4 | 0.8 | 9,641,871 → 9,647,963 | 70 → 66 | -4 | 16.2% → 22.8% | +6.6% | 16.2%–22.8% | 70 · 61 · 61 · 66 | fewer paid miners |
| 64 | Chutes | 5 | 5.8 | 9,604,793 → 9,647,969 | 13 → 11 | -2 | 18.8% → 21.5% | +2.7% | 18.8%–21.5% | 13 · 11 · 10 · 10 · 11 | fewer paid miners |
| 50 | Synth | 4 | 0.8 | 9,641,870 → 9,647,962 | 92 → 83 | -9 | 14.1% → 16.5% | +2.5% | 14.1%–17.9% | 92 · 94 · 94 · 83 | fewer paid miners |
| 76 | Ormas | 4 | 0.8 | 9,641,888 → 9,647,976 | 5 → 2 | -3 | 47.9% → 50.2% | +2.3% | 47.9%–50.2% | 5 · 2 · 2 · 2 | fewer paid miners |
| 15 | ORO | 12 | 5.0 | 9,611,786 → 9,647,935 | 78 → 75 | -3 | 94.2% → 95.3% | +1.1% | 93.6%–95.4% | 78 · 81 · 73 · 75 · 74 · 76 · 76 · 81 · 81 · 86 · 86 · 75 | fewer paid miners |
| 24 | ms.computer | 12 | 5.0 | 9,611,770 → 9,647,903 | 978 → 814 | -164 | 0.7% → 1.7% | +1.0% | 0.7%–3.2% | 978 · 957 · 943 · 951 · 867 · 942 · 884 · 932 · 932 · 905 · 905 · 814 | fewer paid miners |
| 6 | Numinous | 12 | 5.0 | 9,611,780 → 9,647,923 | 162 → 138 | -24 | 7.2% → 8.1% | +0.9% | 7.2%–8.9% | 162 · 154 · 155 · 152 · 151 · 142 · 144 · 144 · 144 · 138 · 138 · 138 | fewer paid miners |
| 45 | AlphaRidge.ai | 4 | 0.8 | 9,641,868 → 9,647,960 | 198 → 187 | -11 | 5.0% → 5.6% | +0.6% | 5.0%–5.7% | 198 · 187 · 187 · 187 | fewer paid miners |
| 8 | Vanta | 13 | 5.8 | 9,604,809 → 9,647,924 | 18 → 15 | -3 | 8.7% → 9.3% | +0.6% | 7.0%–9.3% | 18 · 18 · 18 · 18 · 18 · 18 · 18 · 17 · 18 · 18 · 18 · 18 · 15 | fewer paid miners |
| 38 | ChronoLLM | 4 | 0.8 | 9,641,861 → 9,647,955 | 8 → 7 | -1 | 47.5% → 47.0% | -0.6% | 47.0%–47.5% | 8 · 7 · 7 · 7 | fewer paid miners |
| 83 | CliqueAI | 4 | 0.8 | 9,641,892 → 9,647,980 | 235 → 234 | -1 | 1.6% → 1.3% | -0.2% | 1.3%–1.8% | 235 · 236 · 236 · 234 | fewer paid miners |
| 5 | Hone | 12 | 5.0 | 9,611,780 → 9,647,922 | 242 → 240 | -2 | 0.7% → 0.7% | 0.0% | 0.7%–0.7% | 242 · 239 · 241 · 243 · 240 · 242 · 241 · 241 · 241 · 242 · 242 · 240 | fewer paid miners |
| 101 | Tag101 | 4 | 0.8 | 9,641,906 → 9,647,994 | 243 → 240 | -3 | 0.6% → 0.6% | 0.0% | 0.6%–0.6% | 243 · 241 · 241 · 240 | fewer paid miners |
| 96 | Verathos | 4 | 0.8 | 9,641,900 → 9,647,987 | 13 → 13 | +0 | 24.7% → 47.2% | +22.5% | 24.7%–47.2% | 13 · 13 · 13 · 13 | more concentrated |
| 25 | UR | 12 | 5.0 | 9,611,791 → 9,647,944 | 9 → 11 | +2 | 25.4% → 70.1% | +44.7% | 25.4%–70.3% | 9 · 9 · 9 · 10 · 11 · 11 · 11 · 11 · 11 · 11 · 11 · 11 | mixed — more miners, but more concentrated |
| 1 | Apex | 12 | 5.0 | 9,611,776 → 9,647,913 | 2 → 3 | +1 | 70.1% → 41.1% | -28.9% | 35.1%–70.1% | 2 · 2 · 2 · 3 · 3 · 3 · 4 · 3 · 3 · 3 · 3 · 3 | supply base widening |
| 2 | DaniLabs | 12 | 5.0 | 9,611,776 → 9,647,913 | 3 → 16 | +13 | 33.6% → 6.3% | -27.3% | 6.3%–50.5% (11 of 12 reads) | 3 · 3 · 2 · 2 · 10 · 0 · 11 · 11 · 11 · 11 · 11 · 16 | supply base widening |
| 61 | RedTeam | 4 | 0.8 | 9,641,878 → 9,647,967 | 6 → 17 | +11 | 44.9% → 21.3% | -23.7% | 21.3%–44.9% | 6 · 17 · 17 · 17 | supply base widening |
| 28 | SayGM | 12 | 5.0 | 9,611,792 → 9,647,946 | 120 → 124 | +4 | 22.7% → 6.4% | -16.3% | 6.4%–45.4% | 120 · 120 · 114 · 113 · 120 · 127 · 121 · 126 · 126 · 134 · 134 · 124 | supply base widening |
| 7 | Tensorader | 7 | 2.5 | 9,628,928 → 9,647,924 | 24 → 103 | +79 | 22.7% → 6.8% | -15.9% | 5.1%–22.7% | 24 · 55 · 78 · 78 · 85 · 85 · 103 | supply base widening |
| 53 | engy | 4 | 0.8 | 9,641,873 → 9,647,964 | 6 → 7 | +1 | 45.8% → 40.2% | -5.6% | 40.2%–45.8% | 6 · 7 · 7 · 7 | supply base widening |
| 118 | Ditto | 4 | 0.8 | 9,641,962 → 9,648,003 | 8 → 10 | +2 | 40.1% → 35.2% | -4.9% | 35.2%–40.1% | 8 · 8 · 8 · 10 | supply base widening |
| 132 | kitani | 4 | 0.8 | 9,641,993 → 9,648,015 | 45 → 92 | +47 | 13.4% → 9.6% | -3.8% | 6.9%–13.4% | 45 · 65 · 65 · 92 | supply base widening |
| 114 | bitts.io | 4 | 0.8 | 9,641,960 → 9,648,002 | 45 → 63 | +18 | 53.3% → 49.8% | -3.5% | 42.8%–53.3% | 45 · 57 · 57 · 63 | supply base widening |
| 77 | Liquidity | 4 | 0.8 | 9,641,888 → 9,647,977 | 10 → 11 | +1 | 25.5% → 22.3% | -3.1% | 22.3%–29.4% | 10 · 10 · 10 · 11 | supply base widening |
| 34 | Yugos | 4 | 0.8 | 9,641,856 → 9,647,951 | 2 → 2 | +0 | 90.0% → 66.7% | -23.3% | 66.7%–90.0% | 2 · 3 · 3 · 2 | less concentrated |
| 106 | Nodexo | 4 | 0.8 | 9,641,956 → 9,647,998 | 6 → 6 | +0 | 62.6% → 53.8% | -8.8% | 53.8%–62.6% | 6 · 6 · 6 · 6 | less concentrated |
| 19 | blockmachine | 12 | 5.0 | 9,611,787 → 9,647,937 | 34 → 34 | +0 | 19.8% → 15.3% | -4.6% | 15.3%–19.8% | 34 · 36 · 36 · 35 · 35 · 35 · 32 · 32 · 32 · 34 · 34 · 34 | less concentrated |
| 11 | TrajectoryRL | 12 | 5.0 | 9,611,783 → 9,647,929 | 0 → 5 | +5 | — → 46.6% | — | 42.0%–75.1% (10 of 12 reads) | 0 · 0 · 2 · 2 · 2 · 2 · 2 · 2 · 2 · 4 · 4 · 5 | more paid miners, no share to compare against |
| 14 | Cacheon | 12 | 5.0 | 9,611,786 → 9,647,935 | 0 → 2 | +2 | — → 93.4% | — | 50.4%–93.4% (8 of 12 reads) | 0 · 2 · 1 · 3 · 2 · 3 · 3 · 1 · 1 · 3 · 3 · 2 | more paid miners, no share to compare against |
| 35 | TTedu | 4 | 0.8 | 9,641,857 → 9,647,952 | 1 → 2 | +1 | — → 57.3% | — | 57.3%–57.3% (1 of 4 reads) | 1 · 1 · 1 · 2 | more paid miners, no share to compare against |
| 70 | Fugal | 4 | 0.8 | 9,641,990 → 9,648,015 | 0 → 1 | +1 | — → — | — | — | 0 · 1 · 1 · 1 | more paid miners, no share to compare against |
| 84 | Soren | 4 | 0.8 | 9,641,893 → 9,647,980 | 0 → 2 | +2 | — → 94.4% | — | 94.4%–94.4% (1 of 4 reads) | 0 · 0 · 0 · 2 | more paid miners, no share to compare against |
| 90 | KubeTEE | 4 | 0.8 | 9,641,989 → 9,648,014 | 1 → 2 | +1 | — → 72.5% | — | 72.5%–72.5% (1 of 4 reads) | 1 · 1 · 1 · 2 | more paid miners, no share to compare against |
| 129 | Microtensor | 4 | 0.8 | 9,641,988 → 9,648,014 | 0 → 8 | +8 | — → 30.0% | — | 30.0%–30.0% (1 of 4 reads) | 0 · 0 · 0 · 8 | more paid miners, no share to compare against |

## Unchanged

17 subnet(s) finished the window with the same paid count they started it with, and a top-1 share the reading calls no direction: 116 (Carbon), 124 (Swarm), 125 (Refinery), 12 (Horde), 30 (Endure Network), 22 (Desearch), 107 (Minos), 3 (Teutonic), 37 (Aurelius), 56 (Gradients), 58 (Attune), 63 (Enigma), 82 (Noah), 85 (Vidaio), 108 (ChipForge), 111 (Claims), 127 (Zils).

18 subnet(s) gained paid miners while the share held inside that range — the count moved and the structure did not: 81 (Reliquary) 20 → 42, 88 (Investing) 49 → 59, 71 (Leadpoet) 3 → 5, 89 (InfiniteQuant) 29 → 32, 39 (Kokoah) 10 → 11, 42 (CADmind) 5 → 7, 54 (Yanez) 79 → 84, 105 (Beam) 159 → 168, 79 (MVTRX) 244 → 247, 41 (Almanac) 110 → 115, 75 (Hippius) 41 → 64, 123 (MANTIS) 235 → 236, 32 (ItsAI) 239 → 242, 80 (OpenRoboto) 21 → 23, 13 (Data Universe) 241 → 244, 31 (rec4ll) 245 → 250, 33 (ReadyAI) 245 → 246, 62 (Ridges) 39 → 40. They are listed here rather than in the table above because the reading is about structure; the count is in the CSV.

1 subnet(s) moved their paid count by nothing, but at least one end of their window paid fewer than two miners — a share of a set that size is fixed before it is read, so there is no concentration for the reading to call a direction: 17 (404—GEN) paid 1 then 1.

**9 paid exactly one miner on every read** — 9 (iota), 43 (Graphite), 49 (Nepher Robotics), 57 (Roa), 65 (True Performance Network), 66 (conjectures), 68 (NOVA), 91 (cascade), 120 (Affine). A paid set of one has no concentration to hold: that single UID took the whole miner payout each time, which is what a set of one means rather than something the window measured. The registered count is in the CSV, and that is the number to read beside this one.

**41 more paid no miner at all** — 0 UIDs earned on every read: 10 (Pareton), 16 (bitads), 20 (Witness), 21 (AdTAO), 23 (Trishool), 26 (Pocket), 27 (Komms), 29 (hoτfloaτ), 36 (Weir), 40 (Ralph), 44 (Score), 46 (Instant), 47 (Optia), 48 (Quantum Compute), 52 (Dojo), 59 (agent-arena), 60 (Bitsec.ai), 69 (Herald), 72 (coldev), 73 (Elenost), 74 (Gittensor), 78 (Sentinel), 87 (Provenonce), 93 (Bitcast), 94 (Cathedral), 95 (Actual), 98 (NeverPlayAlone), 99 (Axonry), 100 (Cortex), 103 (Terza Inference), 104 (TAOstatus), 109 (armeni), 110 (Green Compute), 112 (THOR), 113 (Elo), 115 (MoirAI), 119 (CapabilityForge Next), 122 (CookingTAO), 126 (Attelier), 128 (ByteLeap), 130 (sha). They are listed separately because stability is the wrong word for them: a subnet whose miner payout is zero on every read has no payout structure to hold, and the zero is the observation.

Of the 130 subnets with enough history to read, 2 stopped paying their miners entirely, 17 held their structure, 18 gained paid miners while the share held, 1 had a window end with no share to compare, 9 paid exactly one miner on every read, 41 paid no miner on any read, 4 narrowed on both measures, 16 paid fewer miners, 1 became more concentrated, 1 paid more miners into a more concentrated set, 7 paid more miners with no earlier share to compare against, 10 widened, 3 became less concentrated. Among the 44 that moved, the paid-set count moved by a median of 2 UIDs, from 0 to 164 — a zero there means the count held while the concentration shifted. How much that means depends on the size of the paid set: one miner joining a set of three is a different event from one miner joining a set of nine hundred, so the counts sit in the table beside the reading. For 24 of the 44 rows the final paid count appears in no earlier read, so the Δ there rests on one observation rather than on the window; the column beside it prints every read, which is what separates a fall across the window from two samples of a count that moves. Over 5.8 days this is not a finding about the network; it becomes one as the window lengthens.

## What a single read would have got wrong

Each of these subnets had a direction earlier in the window that the window has since overturned. Both readings are correct about the reads they were computed from; only the series says which one survived.

- **netuid 18** (Zeus): after 4 of 12 reads it looked like *less concentrated*. Over the full 5.0 days the reading is *supply base narrowing on both measures*.
- **netuid 4** (Targon): after 8 of 12 reads it looked like *less concentrated*. Over the full 5.0 days the reading is *fewer paid miners*.
- **netuid 2** (DaniLabs): after 3 of 12 reads it looked like *supply base narrowing on both measures*. Over the full 5.0 days the reading is *supply base widening*.
- **netuid 28** (SayGM): after 3 of 12 reads it looked like *supply base narrowing on both measures*. Over the full 5.0 days the reading is *supply base widening*.
- **netuid 19** (blockmachine): after 7 of 12 reads it looked like *fewer paid miners*. Over the full 5.0 days the reading is *less concentrated*.

This is the reason the tool records instead of sampling. A snapshot cannot be wrong — it has nothing to be wrong about yet.

## How to read this

`paid miners` is the number of UIDs that earned anything in the epoch observed. `top-1` is the largest single supplier's share of that paid set. A paid set shrinking while top-1 rises is the shape a subnet would have if it came to depend on one operator. The longest series here is netuid 8's 13 reads over 5.8 days, and that cannot show that it has.

`top-1` and `Δ` are the first and last read. `top-1 over the window` is every read: the lowest and highest share seen, which is why it can be wider than the pair beside it. Where it is, the subnet's concentration moved in both directions during the window and the delta describes two endpoints rather than a trend.

A word for the direction is only printed when top-1 moves by more than **10 points** between the first and last read, or by more than **2 points** the other way; a smaller movement prints as no direction, and the Δ beside it is still the measured change. The two bands are not the same size, and neither is read from a subnet's code — no subnet defines what "more concentrated" means, so this is the report's own line for when the word is worth printing, stated here so a label can be checked against the numbers next to it. Every read is in the CSV for a reader who would draw that line somewhere else.

A share is only read off a paid set of **two or more miners**. With nobody paid the profile records 0.0 and with exactly one paid miner that miner holds 1.0 — both are arithmetic, not observations about concentration, so those reads print `—` and the window range says how many reads it was taken from. That is why a row can show a paid count that moved and no `Δ` for top-1: the count was measured at both ends and the share was not.

**stopped paying miners** describes the last read, not the distance between two of them: the subnet paid at least one miner earlier in the window, paid none at the last read, and still had miners registered at that read — so the zero is in the payout, not in the read. That separates it from a subnet that paid nobody on every read, which had no miner payout to lose. 2 subnets ended the window that way: netuid 55 (NIOME: 1 paid at an earlier read, 249 miners still registered at the last), netuid 121 (sundae_bar: 1 paid at an earlier read, 248 miners still registered at the last).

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

A citation of this page should carry the hash of its export, not only its date: series-2026-12-04.csv — 766 rows, last block 9,648,024 — has sha256 fb76c7fe36c2763fe6044204febcfb7473d771b50f5e90c6ff5f9605ecbdebd5. The file name carries a day, not a frozen document: re-running the report later the same day rewrites it with the reads that have since arrived, over a window that ends at a later block. A citation of a single number should name the block it was read at instead — every table row prints its own pair — and any copy of the export can be checked against the hash above, without this tool, with: shasum -a 256 series-2026-12-04.csv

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

_Generated by assay-bittensor 0.9.49 on 2026-12-04 19:01 +0800 (2026-12-04T11:01Z) — the version that wrote this page; the sha256 above is the rows it wrote. Observation times are the recorder's, not a market's._

