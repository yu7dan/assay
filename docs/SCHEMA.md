# The dated report schema — `structure/1`

`schema_version` names the shape of the observation series and the summary the
site's `/reports` page derives from it. The current value is **`structure/1`**.
It is a string, not a number, so a reader can see that a break is a different
document rather than a build of the same one.

The schema exists because the page that cites a report has to be checkable
against the rows behind it. Every number on `/reports` is computed from the CSV
beside it; `schema_version` says which columns and which derived fields that
computation is allowed to read.

## The series file

`series-YYYY-MM-DD.csv` — one row per chain read, UTF-8, comma-separated, one
header row. The column dictionary is generated beside each file as
`series-YYYY-MM-DD.columns.md`; the same table, for the newest file, is what the
page links under “Raw CSV”.

| column | type | meaning |
|---|---|---|
| `netuid` | integer | Subnet id on the network read. |
| `observed_at_utc` | ISO-8601 UTC | When the metagraph was read, to the minute. The newest value is the report's `last_successful_read`. |
| `block` | integer or empty | Chain block at that read; empty when the node reported none. Empty means *not recorded*, never zero. |
| `name` | string | Subnet name as the chain reported it then — not a stable label. |
| `registered_miners` | integer | Miner UIDs registered at that read. |
| `validators` | integer | Validator UIDs registered at that read. |
| `earning_miners` | integer | Registered miners whose incentive was above zero. |
| `earning_fraction` | float | `earning_miners / registered_miners`. |
| `earning_gini` | float | Gini of incentive across the paid miners only. The column `scan` ranks on. |
| `top1_of_earning` | float or empty | Largest paid miner's share of the paid set. Fixed by arithmetic when `earning_miners` is 0 or 1, so those rows print `—` and are dropped from any range. |
| `incentive_gini_all` | float | Gini across every registered miner, idle majority included. Context, never a ranking signal. |
| `earning_uids` | space-separated integers | UIDs of the miners that earned, ascending. |
| `network` | string or empty | `finney`, `test`, or the network the read used. Empty on rows written before 0.9.13; empty means *not recorded*, not *mainnet*. |
| `pass` | integer | Recording pass, numbered from 1 oldest first. One recorder invocation; rows within 20 minutes share a pass. |
| `network_subnets` | integer or empty | Non-root subnets the chain listed when a pass ranked its panel. Empty means *not recorded*, never zero. |

## The summary `/reports` derives

These fields are computed from the newest series file, not stored and not typed:

| field | derivation |
|---|---|
| `schema_version` | this document: `structure/1` |
| `reads` | number of data rows |
| `subnets` | distinct `netuid` values |
| `first` | minimum `observed_at_utc` |
| `last_successful_read` | maximum `observed_at_utc` — the last read that actually landed |
| `days` | `last − first`, rounded to one decimal |
| `block_first` / `block_last` | minimum / maximum `block` that parsed as an integer |

## The cadence promise

The recorder reads the network every **12 hours**. The series is append-only:
a scheduled read that failed is a *missing row*. The page shows the last
successful read time, and the raw CSV carries the missing row; nothing fills a
missing point by interpolation, and no derived field above is computed across a
gap as if the read had happened.

## Versioning

`structure/1` is frozen. A column removed, renamed, or given a new meaning is
`structure/2`, with a migration note here and the derived fields listed above
re-derived against the new shape. Adding a field that existing consumers ignore
does not move the version.
