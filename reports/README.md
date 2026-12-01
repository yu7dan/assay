# Reports

Dated reports produced by `assay history`, committed as they were written. Each
date has **one** current report; older files under the same name were superseded
and are kept only so the output of an earlier version can still be inspected.

**Start here: [structure-2026-12-01.md](structure-2026-12-01.md)** — the current
report, and the one the site publishes.

## 2026-12-01

| file | what it is |
|---|---|
| `structure-2026-12-01.md` / `.html` | **current.** 31 subnets recorded, 30 with a direction, 1 below three observations (netuid 64, Chutes, one point). |
| `series-2026-12-01.csv` | the observations the report is computed from — one row per chain read. |
| `series-2026-12-01.columns.md` | what each column of that CSV means. |
| `network-2026-12-01.html` | a different measurement: one read of the whole network, not the time series. |
| `2026-12-01.md` / `.html` | **superseded** — written by 0.9.2 and wrong on one point: it says *0 subnets still below three observations* while the store held netuid 64 with one. The coverage count was fixed in 0.9.4. Both are kept unedited; read them as a record of what that version printed, not as coverage of this date. |

## 2026-11-30

`2026-11-30.md` — the first report, from a window holding one subnet with three
points. Kept because it is the start of the series.

## Regenerating

```bash
assay history --report   --out reports/structure-<date>.md
assay history --html     --out reports/structure-<date>.html
assay history --csv      --out reports/series-<date>.csv
assay history --csv-docs --out reports/series-<date>.columns.md
```

Nothing in these files is typed by hand; every number is a recorded
observation. `make status-check` keeps the statistics on the README and
`docs/STATUS.md` from drifting away from the source.
