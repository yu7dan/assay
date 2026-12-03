# Reports

Dated reports produced by `assay history`, committed as they were written. One
name per date: `structure-<date>.md` and its `.html` twin are the report,
`series-<date>.csv` is the evidence under it. A report that a later version of
the tool rewrote is moved to `superseded/`, keeping its content and naming the
version that printed it.

<!-- gen:reports-current -->**Start here:** [`structure-2026-12-03.md`](structure-2026-12-03.md) (`structure-2026-12-03.html` for the page the site serves).

Its evidence is `series-2026-12-03.csv` — 372 rows over 130 subnets, window 2026-11-28T16:04Z → 2026-12-03T14:29Z, blocks 9,604,793 → 9,641,997.<!-- /gen:reports-current -->

## Citing a number from one of these

The date in a filename names a **day**, not a frozen file — the report is
regenerated as that day's reads arrive. What fixes a number is the block it was
read at plus the version in the footer. Quote both.

Every row of the Moving table now prints its own block pair (`blocks`, first read
→ last read for that subnet) rather than only the page-wide range under Coverage.
The page-wide range is the panel's: the recorder reads subnet by subnet, so a
single pass spans several thousand blocks and no row was read at both ends of it.

When Coverage prints **two** windows, quote the **panel window**. That is the one
the tables are computed from. The other is the store's — every read this project
holds — and it is longer only because a narrower record was taken before the
panel was set.

## 2026-12-01

| file | what it is |
|---|---|
| `structure-2026-12-01.md` / `.html` | the report for 2026-12-01. Its numbers are in the file, where they cannot drift from the rows under it; the section above points at whichever date is newest. |
| `series-2026-12-01.csv` | the observations the report is computed from — one row per chain read, 152 rows. The `network` column is `finney` on the 30 rows written since 0.9.13 and empty on the other 122, which predate the field; it was not backfilled, and empty means not recorded rather than "mainnet". |
| `series-2026-12-01.columns.md` | what each column of that CSV means — 13 columns. |
| `network-2026-12-01.html` | a different measurement: one read of the whole network, not the time series. |

## 2026-11-30

`structure-2026-11-30.md` — the first report, from a window holding one subnet
with three points. Kept because it is the start of the series. Written before the
footer carried a version, and in that version's layout; it is not regenerated.

## superseded/

| file | what it is |
|---|---|
| `superseded/2026-12-01-0.9.2.md` / `.html` | the 2026-12-01 report as **0.9.2** printed it, wrong on one point: it says *0 subnets still below three observations* while the store held netuid 64 with one. The coverage count was fixed in 0.9.4. Kept unedited — read it as a record of what that version printed, not as coverage of this date. |

These sat at the top level as `2026-12-01.md` until 0.9.16, which is also the
name `assay history --report` wrote by default — so the no-argument invocation
overwrote the record it was meant to sit beside. The default is now
`reports/structure-<date>.md`, the name this project publishes, and the old files
moved here.

## Regenerating

```bash
make daily
```

One command, because the step after the recording pass used to be a person. It
writes today's `structure-<date>.md`, `structure-<date>.html`, the
`series-<date>.csv` under both of them and the CSV's column dictionary, copies
the whole set into `../site/reports/`, and then re-reads the copy: every page
that cites `series-<date>.csv … has sha256 <hash>` is published only beside a
CSV whose bytes hash to that value. The recorder runs it right after its pass
(`~/.local/bin/assay-record-history`, which launchd calls at 06:10 and 18:10), so
the set the site serves is written by the same job that recorded the reads.

Exit codes: 0 published and agree, 1 the export ran but the published set
contradicts itself, 2 nothing to export — in which case the site keeps the last
set and says nothing new.

The four invocations underneath, if you need one of them on its own (a report
dated by something other than today, or a narrowed `--netuid` export):

```bash
assay history --report   --out reports/structure-<date>.md
assay history --html     --out reports/structure-<date>.html
assay history --csv      --out reports/series-<date>.csv
assay history --csv-docs --out reports/series-<date>.columns.md
```

The first two write the CSV and its dictionary beside the page themselves, so the
four commands are only needed to pin a date. Publishing that set by hand is still
`make publish-reports`, which applies the same hash check.

Nothing in these files is typed by hand; every number is a recorded observation.
`make status-check` keeps the statistics on the README and `docs/STATUS.md` from
drifting away from the source.
