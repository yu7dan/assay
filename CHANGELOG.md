# Changelog

## 0.5.0 — 2026-11-29

Two commands that turn a one-off measurement into a product you return to.

### `assay history` — record and compare

A scan is a snapshot; it answers *what does this subnet look like* and cannot
answer *is it getting better or worse*. `history` appends one JSONL line per
observation and reports the line through them: paid-miner count, top-1 share,
paid-set gini, and paid-set turnover.

- Append-only JSONL per subnet, no database or service. `tail`-able, greppable.
- Recording is skipped for a subnet observed within 30 minutes, so running the
  command twice in an afternoon cannot fabricate a flat trend.
- **A trend is only reported from three observations onward.** Two points define
  a straight line; the report says so rather than drawing a direction.
- Every rendering carries the interpretation limit: a widening base is not a
  recommendation to hold anything, and a narrowing one is not proof of a defect.

### `assay rate` — structural score

Composes a 0–100 score from supply shape: independent supplier count, evenness
across the paid set, the largest single supplier's share, and participation.
Where history exists, direction of travel joins as a fifth component.

**Four design bugs the first real run exposed.** The original score was a plain
weighted average, and averaging turned out to be the wrong composition:

| case | output | cause |
|---|---|---|
| netuid 42, 5 paid miners, gini 0.000 | 77.1, *"broad supply"* | sqrt curve against 8 saturated at single digits |
| netuid 2, nobody paid | same score as 3 paid miners | one coarse ceiling covered both |
| netuid 18, top miner 90% | 46.4 | three mediocre components averaged the capture away |
| netuid 8, 18 paid miners | *"broad supply"* | grade threshold sat below the supplier ceiling |

The fix was not retuning weights: supplier count and top-1 share now impose
**hard ceilings** on the composite, and grade thresholds are aligned with those
ceilings so a label can never describe a set the ceiling forbids.

The score is never shown alone — every component ships with its weight, its
sub-score, and its evidence — and every rendering carries the disclaimer that it
measures distribution, not value, and cannot see the future.

### Changed

- CLI grows from 9 to 11 commands.
- `assay rate` defaults to `--top 12`; `--format` accepts `table`, `detail`, `json`.
- 42 new tests (132 → 174), covering both modules and pinning all four bugs above.

## 0.4.1 — 2026-11-28

- `assay conformance` no longer reports a run containing SKIPs as a pass. A SKIP
  now renders as `N passed, M skipped — NOT verified` with the extra needed to
  actually verify, and a real FAIL still takes precedence.
- Report renders the numeric value on SKIP rows instead of a blank cell.

## 0.4.0 — 2026-11-28

- Validator-side scenarios: `WeightConcentration` (gated), `ValidatorOutlier` and
  `ValidatorCapture` (informational).
- `assay consensus` — stake-weighted aggregation, with a mechanism run once per
  validator.
- `capture_multiple` returns `inf` rather than `0.0` when a miner's fair share is
  zero, so the scenario no longer passes vacuously against exactly the zero-work
  miner it exists to catch.
- Concentration is measured on the worst round, not the average, so
  winner-take-all cannot slip under the gate.

## 0.3.0

- `assay scan` ranks subnets by concentration **among miners that actually earn**,
  after discovering that ranking across all registered UIDs produced four
  identical verdicts from four different subnets — the metric had become a
  constant.
- `assay fidelity` verifies the reward model against live metagraphs.

## 0.1.0

- First release: seven adversary scenarios, reward model, `btauth/1` conformance,
  `assay run` and `assay report`.
