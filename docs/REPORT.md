# Deliverables: the mechanism report and the series export

Two commands produce files for a reader who was not in the room. Both are
generated from data the tool already holds; neither reads the network at render
time.

## `assay report` — one mechanism, one shareable page

```bash
assay report my_adapter.py --format html --out report.html
assay report my_adapter.py --format pdf  --out report.pdf   # optional extra
```

The command runs the seven scenarios, then writes the report. The exit status is
the run's own: `0` when every scenario held, `1` when at least one scenario is
`THROUGH` or `NOT MODELLED`, `2` when the adapter could not be loaded or written.

| flag | meaning |
|---|---|
| `--format html` | one self-contained file: inline CSS, no scripts, no remote fonts or images |
| `--format pdf` | the same document converted through the optional extra (`pip install 'assay-bittensor[pdf]'`); requires `--out` |
| `--out FILE` | where to write; HTML prints to stdout when omitted, PDF requires a file |
| `--seed N` | seed for this run (default `0`) |
| `--sigma X` | evaluator noise for this run (default `0.12`) |

A saved JSON report is still re-rendered by the same command when the path ends
in `.json`:

```bash
assay run my_adapter.py -f json -o run.json
assay report run.json -f markdown
```

The HTML/PDF formats need the adapter itself because they print facts that only
the run can supply: the adapter path and its `sha256`, the source repository and
commit when the adapter sits in a git checkout, the seed, the suite version, and
the content version of the reference line.

### What the page contains

- mechanism name, adapter path and `sha256`;
- source: repository and `HEAD` commit when available, otherwise a line saying
  it is not available;
- run metadata: suite version, seed, population, generation time (UTC), and the
  reference-line version;
- the scenario table: setup, criterion, measured value, signed distance from the
  line (`measured − limit`), and the CLI word — `HELD`, `THROUGH` or
  `NOT MODELLED`;
- the `Not modelled` list, one scenario per item, with the reason it was
  refused;
- the command that reproduces the page;
- `What this report does not say`.

The reference line is versioned by a digest of every scenario name, criterion
and threshold, printed as `rl-…`. It is **this project's choice**. It is not a
chain rule, a safety standard or an auditor's bar.

### What the page does not say

- It is not a production finding: every number comes from scripted populations,
  not from live miners.
- It is not a rating of a subnet: a `THROUGH` row says this mechanism paid a
  scripted adversary past the line; it does not compare subnets.
- `NOT MODELLED` is not a conclusion: the outcome could not support a verdict,
  and the missing quantity is named beside it.
- One run is one seed; it is not a claim about every population or every round.

## `assay export` — the recorded series, in the `structure/1` shape

```bash
assay export --since 2026-12-01 --until 2026-12-04 --format csv   --out exports/
assay export --since 2026-12-01 --until 2026-12-04 --format jsonl --out exports/
assay export --since 2026-12-01 --until 2026-12-04 --netuid 28 --format csv --out exports/
```

| flag | meaning |
|---|---|
| `--since` | first UTC day, inclusive (`YYYY-MM-DD`) |
| `--until` | last UTC day, inclusive (`YYYY-MM-DD`) |
| `--netuid N` | export one subnet; omitted exports every subnet in the store |
| `--format csv` | header row plus one row per recorded read |
| `--format jsonl` | one JSON object per recorded read, same fields |
| `--out DIR` | output directory; created when absent |
| `--store DIR` | read this history directory instead of `~/.cache/assay/history` |

Output names follow the window, and the subnet when one is named:

```text
series-2026-12-01_2026-12-04.csv
series-2026-12-01_2026-12-04-netuid-28.jsonl
SHA256SUMS
```

An inverted or malformed window is refused before the directory is created.

### Fields

The columns are the ones in [`docs/SCHEMA.md`](SCHEMA.md) (`structure/1`), in
the same order:

| column | type | meaning |
|---|---|---|
| `netuid` | integer | subnet id |
| `observed_at_utc` | ISO-8601 UTC to the minute | when the metagraph was read |
| `block` | integer or empty | chain block; empty means not recorded, never zero |
| `name` | string | name as the chain reported it then |
| `registered_miners` | integer | miner UIDs registered |
| `validators` | integer | validator UIDs registered |
| `earning_miners` | integer | registered miners with incentive above zero |
| `earning_fraction` | float | `earning_miners / registered_miners` |
| `earning_gini` | float | Gini across the paid miners only |
| `top1_of_earning` | float or empty | largest paid miner's share of the paid set; empty when `earning_miners` is 0 or 1, because the value is fixed by arithmetic rather than measured |
| `incentive_gini_all` | float | Gini across every registered miner |
| `earning_uids` | space-separated integers (CSV), array (JSONL) | UIDs that earned, ascending |
| `network` | string or empty | chain the read came from; empty means not recorded |
| `pass` | integer or empty | recording pass, numbered from 1 oldest first |
| `network_subnets` | integer or empty | non-root subnets listed when the pass ranked its panel |

In JSONL, empty values are `null`: `block`, `pass` and `network_subnets` when the
store did not record them, and `top1_of_earning` when `earning_miners` is 0 or 1.
`earning_uids` is an array of integers rather than a space-separated string. No
other fields are written.

### Missing reads and the manifest

A scheduled read that failed is a **missing row**. Nothing is interpolated,
smoothed, carried forward or filled with zero. A window with no recorded read
still writes the header (CSV) or an empty file (JSONL), and the command says so.

`SHA256SUMS` uses the standard `sha256sum` layout, `<hex>  <file>`, and keeps
entries from earlier exports in the same directory:

```bash
cd exports
shasum -a 256 -c SHA256SUMS
```

The export contains observations only. It carries no projections, no market
data, no yield or return figures, and no token data beyond the recorded
incentive columns above.

## Verification

```bash
pytest tests/test_deliverable_report.py tests/test_deliverable_export.py
```

The tests pin the HTML fields and vocabulary, the absence of remote references
and banned claims, the `structure/1` header, absent rows for missing days, the
`SHA256SUMS` arithmetic, and the refusal of impossible windows.
