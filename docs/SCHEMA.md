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

## How to check one reading

1. Take one row from `series-YYYY-MM-DD.csv` and note its `netuid`,
   `observed_at_utc` and `block`. That row is evidence only if the file's bytes
   hash to the digest the page cites.
2. Fetch that block from a node or index you trust, then read the metagraph for
   `netuid` as it was at that block. A read of today's chain is a different
   object, even when the subnet name and the UIDs look the same.
3. Recompute the row from that metagraph with the definitions above:
   `registered_miners`, `validators`, `earning_miners`, `earning_fraction`,
   `earning_gini`, `top1_of_earning`, `earning_uids`, `incentive_gini_all`.
4. Compare the recomputed values with the row. `top1_of_earning` is empty when
   `earning_miners` is 0 or 1; an empty cell means *not a measured share*, never
   zero.
5. Hash the CSV bytes (`shasum -a 256 series-YYYY-MM-DD.csv`) and compare with
   the digest printed on the page. Matching bytes mean the file you checked is
   the one the page was computed from.

The same five steps are on the public `/reports` page under
["How to check a reading"](https://assay-bittensor.vercel.app/reports#verify-a-reading).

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

## The rule-change log — `rulechanges/1`

`adapters/registry.json` says which rules are watched and what was transcribed
from where; [`docs/ADAPTERS.md`](ADAPTERS.md) is the generated provenance page
(netuid, adapter path, adapter sha256, source commit, reviewed_at).
`tools/rule_changes.py` defines the machine; no page is written yet.

It answers one question — did a published scoring rule assay reproduces change,
and what did the harness measure afterwards — and it is allowed to say very
little:

- **It watches four rules**, not the network. `coverage` carries
  `{watched: 4, panel: 132, selection_rule, as_of, list}` in the registry, the
  JSON and (later) the page. The selection rule is readability and reproduction,
  not a ranking.
- **"No entry" does not mean "unchanged".** The other 128 subnets are not
  watched, and a failed read is a status event, never a silent pass.
- **A source is in one of ten states**: `ok`, `fetch_failed`, `rate_limited`,
  `archived`, `private`, `deleted`, `moved`, `default_branch_changed`,
  `parse_failed`, `adapter_stale`. `ok` and `archived` are *known*: `archived` is
  read-only and only an unarchive changes it, so it is reported separately and
  does not make coverage incomplete. The other eight are failed reads and do.
  Only `ok` can produce a change entry. An `archived → ok` transition is a
  `resumed` status event; monitoring resumes.
- **An entry needs two successful reads.** The first successful read is a
  baseline. A failure between them is a status event.
- **The adapter is a consumer, not the source of truth.** If
  `source.sha256 != adapter.transcribed_from_source_sha256`, the row is
  `adapter_stale` and `rerun.comparable` is false; no delta may be shown.
- **A moved row is a measurement.** `rerun` carries `suite_version`, `seed`,
  `line_version`, `line_owner: this project`, and the before/after status. The
  only allowed outcome words are `HELD`, `THROUGH` and `NOT MODELLED`.

Entry fields: `schema_version`, `observed_at` (when the fetch completed), `adapter{id,sha256,transcribed_from_sha256,
extractor,version,state: ok|stale|unverified}`, `source{url,repo,ref,commit,
sha256,state}`, `change{kind:source|param|adapter|tool, source_changed,
params_changed, source_before, source_after, params_before, params_after,
source_location}`, `rerun`, `coverage{watched,panel,selection_rule,as_of,list}`,
`not_modelled`, `disclaimer`. In a change entry `source.state` is always `ok`;
adapter health lives in `adapter.state` (`stale` and `unverified` are not source
failures).

`rerun` has two shapes. P1a writes `{status: "not run", reason, suite_version,
line_version: null, line_owner, comparable}` and **may not** carry `seed`,
`adapter_sha256`, before/after statuses, `measured` or `threshold`. P1b fills
those only for a rerun that actually happened (`status: "measured"`). A
`comparable: false` rerun may never carry a delta. The log is append-only; a correction is a `revised` entry with the
old value and the reason.
