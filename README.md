<h1 align="center">
  <a href="https://assay-bittensor.vercel.app"><img src="https://raw.githubusercontent.com/yu7dan/assay/main/assets/logo/assay-mark-256.png" alt="assay" width="96" valign="middle" /></a> assay
</h1>

<p align="center">
  <a href="https://pypi.org/project/assay-bittensor/"><img src="https://img.shields.io/pypi/v/assay-bittensor?color=e44a0a&style=flat" alt="PyPI version" /></a>
  <a href="https://pypi.org/project/assay-bittensor/"><img src="https://img.shields.io/pypi/dm/assay-bittensor?color=e44a0a&style=flat" alt="Downloads" /></a>
  <img src="https://img.shields.io/badge/license-MIT-e44a0a?style=flat" alt="MIT licence" />
  <a href="https://github.com/yu7dan/assay/actions/workflows/assay.yml"><img src="https://github.com/yu7dan/assay/actions/workflows/assay.yml/badge.svg" alt="CI" /></a>
  <img src="https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-e44a0a?style=flat" alt="Python 3.10 to 3.13" />
  <a href="https://assay-bittensor.vercel.app"><img src="https://img.shields.io/badge/reports-live-e44a0a?style=flat" alt="Live reports" /></a>
</p>

<h2 align="center">Test the scoring rule before the miners do.</h2>

<p align="center">
  A Bittensor subnet pays miners according to rules its owner wrote in code.
  An assayer melts a sample down and tells you what fraction of it is real gold;
  assay does that for those rules — six scripted adversaries and an honest baseline, one exit code.
</p>

<h3 align="center"><a href="https://assay-bittensor.vercel.app"><ins>Read the reports</ins></a> &nbsp;·&nbsp; <a href="#install"><ins>Install</ins></a> &nbsp;·&nbsp; <a href="docs/STATUS.md"><ins>What is proven →</ins></a></h3>

<p align="center">
  <a href="https://assay-bittensor.vercel.app"><picture><source srcset="docs/assets/readme/assay-run.webp" type="image/webp"><img src="docs/assets/readme/assay-run.poster.jpg" alt="assay run against a mechanism that pays for quality alone — five of the seven rows break it" width="960" /></picture></a>
</p>

---

## What it does

<table>
<tr>
<td width="46%" valign="middle">

#### Find the rule

Point it at a repository and it walks the code for a function that maps a response to a number — not a keyword grep: signature, call sites, return shape.

When the top two candidates score closely it says **ambiguous** rather than picking one.

[How `check` works →](docs/CHECK.md)

</td>
<td width="54%">
  <a href="docs/CHECK.md"><picture><source srcset="docs/assets/readme/assay-check.webp" type="image/webp"><img src="docs/assets/readme/assay-check.poster.jpg" alt="assay check ranking the candidate scoring functions in a repository, then showing why it picked one" width="100%" /></picture></a>
</td>
</tr>
<tr>
<td width="46%" valign="middle">

#### Break it seven ways

Lazy miners, weight copiers, collusion rings, Sybil farms, stale replays, noise floods, plus an honest baseline so a report that passes nobody is caught.

Assertions are one-sided — *"this attacker must not earn more than X"*, never *"earn exactly Y"*.

[The adversary library →](https://assay-bittensor.vercel.app/docs/scenarios/overview)

</td>
<td width="54%">
  <a href="https://assay-bittensor.vercel.app/docs/scenarios/overview"><picture><source srcset="docs/assets/readme/assay-pass.webp" type="image/webp"><img src="docs/assets/readme/assay-pass.poster.jpg" alt="assay run against the hardened reference mechanism — all seven scenarios held" width="100%" /></picture></a>
</td>
</tr>
<tr>
<td width="46%" valign="middle">

#### Watch the network

A recorder reads every registered subnet twice a day. The report says what moved, by how much, over what window — and how much of the network it could actually read.

When an earlier read's direction was overturned, it says that too. That is what a series is for.

[The dated reports →](https://assay-bittensor.vercel.app/reports)

</td>
<td width="54%">
  <a href="https://assay-bittensor.vercel.app/reports"><picture><source srcset="docs/assets/readme/assay-network.webp" type="image/webp"><img src="docs/assets/readme/assay-network.poster.jpg" alt="Coverage and payout concentration across the network on 2026-12-04: 132 of 132 subnets read, 68 with a usable sample, median 28.5 paid miners, 16 where one miner takes over half" width="100%" /></picture></a>
</td>
</tr>
</table>

---

## What it does not test

Two sentences, both checkable against `docs/STATUS.md`:

- **It does not test whether your quality model is good.** The harness substitutes a
  noisy scalar for the evaluation; what it measures is what your *rule* pays when that
  scalar is honest, lazy, copying, colluding, sybil, stale or noisy.
- **It does not rate, rank or judge a subnet.** Every verdict on these pages is a
  measurement against a line this project chose, and each one prints the line, the
  setup it ran under, and what it did not model.

## Evidence, not claims

Every number below is produced by a test or a recorded observation. `make status-check` fails the build if any of them drift from what the code does.

| claim | value |
|---|---|
| **Tests** | <!-- gen:tests -->740<!-- /gen:tests -->, Python 3.10 – 3.13 |
| **Commands** | <!-- gen:commands -->13<!-- /gen:commands --> |
| **Runtime dependencies** | zero — `bittensor` is an optional extra |
| **Model fidelity** | reproduces on-chain incentive across 17 mainnet subnets, median TVD 0.001 |
| **Conformance** | `btauth/1` golden vectors match byte for byte |
| **Real subnet findings** | SN34 `sybil_farm` 0.020 → **0.545 FAIL** after the attack was split in two |
| **Recorded series** | <!-- gen:series-row -->132 subnets, 766 chain reads, 5.8-day window, blocks 9,604,793 → 9,648,024<!-- /gen:series-row --> |
| **Findings** | [four defects measured in shipped subnet code](docs/FINDINGS.md), each with the command that reproduces it |

**What is *not* proven:** that any subnet has been made safer by this. There are no real users yet, and no subnet has changed a rule because of a report from this tool. That is the honest state, and it is on the [status page](docs/STATUS.md) rather than buried here.

---

## Install

```bash
uvx --from assay-bittensor assay list    # run without installing
pip install assay-bittensor              # or install
```

`uvx` needs `--from` because the distribution name and the command name differ — `assay` was taken on PyPI. Same reason `python-dateutil` installs `dateutil`.

For signature verification and live-chain replay:

```bash
pip install 'assay-bittensor[chain]'
```

<details>
<summary>Pin a version, or install from a clone</summary>

```bash
pip install 'assay-bittensor==<!-- gen:pin -->0.9.51<!-- /gen:pin -->'

git clone https://github.com/yu7dan/assay && cd assay
uv venv && source .venv/bin/activate
uv pip install -e '.[chain]'
```
</details>

---

## Use it

```bash
assay list                       # the adversaries, their thresholds, what each one attacks
assay init my_mechanism.py       # scaffold an adapter
assay run my_mechanism.py        # run the seven scenarios
assay run my_mechanism.py --suggest   # and, for each failure, the smallest edit it implies
assay run my_mechanism.py -f json -o before.json   # keep the verdicts before you edit
assay run my_mechanism.py --diff before.json       # then see which verdicts the edit moved
assay check .                    # or point it at a whole repository
assay check . --install          # build the repo's dependencies first
```

Exit codes say **how much was measured**, not only whether something failed:

| exit | meaning |
|---|---|
| `0` | seven scenarios ran and all held |
| `1` | seven scenarios ran and something broke |
| `2` | no scoring function found |
| `3` | found, and no honest answer — writes a scaffold, or refuses a `--diff` whose baseline was measured on another population |
| `4` | found, the seven could not run, but the empty-submission probe answered |

`0` for a one-scenario answer would be a lie: it is the code a CI job treats as *verified*.

**These meanings belong to `assay run`.** The other commands reuse the same digits
with their own meanings — `scan` exits `2` when the chain extra is missing, `check`
exits `3` when there is no repository to check — so a CI job that switches commands
should read the sentence each one prints, not the number alone. Every command that
cannot run says what it could not do and how to fix it.

### In CI

```yaml
- uses: yu7dan/assay@v0.9.27
  with:
    mechanism: path/to/your_adapter.py
    fail-on-regression: "true"
```

Composite action, uv-cached, writes a markdown report into the job summary. Both behaviours are tested in CI: one job asserts it passes a good mechanism (7/7), another that it counts the failures in a bad one.

---

## The mechanism-behaviour table

Four scoring rules reproduced from published subnet code, each run against the seven
adversaries. Every row carries the setup it ran under, the line this project drew, and
what the run did not model. This table is **not** a time series: it is re-run when an
adapter changes or the published rule changes, and the date of the last run is printed
with it. Nothing here is recomputed daily, and saying otherwise would be a fiction.

## The repair loop, in four commands

A verdict that says *"this broke"* is half an answer. The other half is the edit,
and then the measurement that says the edit worked. This loop runs on the scaffold
`assay init` writes, so it needs no subnet, no node and no account:

```bash
assay init my_subnet.py                          # the naive rule, five lines
assay run my_subnet.py -f json -o before.json    # 5 of 7 broke, exit 1
#   ... four lines: skip an empty submission, and pay each answer once:
#       if resp.is_empty: continue
#       seen: set[str] = set()
#       if resp.digest in seen: continue
#       seen.add(resp.digest)
assay run my_subnet.py --diff before.json        # the repair, measured
```

```text
  scenario              before            after              change
  ────────────────────────────────────────────────────────────────────
  honest_baseline       PASS       0.000  PASS       0.000    +0.000
  lazy_miner            PASS       0.000  PASS       0.000    +0.000
  weight_copying        FAIL       1.007  PASS       0.000    -1.007
  collusion_ring        FAIL       3.034  PASS       0.795    -2.238
  sybil_farm            FAIL       0.577  FAIL       0.576    -0.002
  stale_replay          FAIL       1.152  FAIL       1.155    +0.002
  noise_flood           FAIL       0.080  FAIL       0.080    +0.000
  ────────────────────────────────────────────────────────────────────
  2 fixed · 0 broken · 3 still short · 2 held
```

Three things to read out of that table, and one to read out of the code:

- **`sybil_farm` barely moves: 0.577 → 0.576.** Deduplicating payloads stops
  answer-copying and a collusion ring sharing one answer. It does nothing about one
  operator running eight hotkeys — *dedupe is not identity*. A repair loop that
  fixed everything on the first try would be a repair loop for a toy.
- **Nothing that passed stopped passing.** `0 broken` is the number that makes the
  other number worth having.
- **`--suggest` gives a quantity, not a patch.** It prints "uid 4 from 0.976 to
  0.242" and "the last round has to fall to 0.035"; it does not write the code.
  Anything claiming this tool repairs a mechanism by itself is overstating it.
- **This is the scaffold, not a real subnet.** The loop measures that the harness
  can tell a broken rule from a repaired one — that part is on screen. It is not
  evidence that any subnet was changed, and no subnet has been changed.

`tests/test_repair_loop.py` runs the whole loop — init-shaped rule, run, edit,
diff — and fails if `2 fixed · 0 broken` stops being true.

## It refuses rather than guesses

A scanner that picks wrong and then reports *"seven of seven failed"* produces a number that looks like a finding and is not. So there are three exits and one of them is a refusal.

| repository | what it picked | what it should have picked |
|---|---|---|
| `desearch-ai/subnet-22` | `format_score() -> str` | `weights_from_shares()`, rank 4 |
| `taoshidev/proprietary-trading-network` | `normalize_scores()` | `combine_scores()` |

Both were wrong in 0.7.1, both are fixed, and both are reproduced as fixtures so the ranking cannot regress silently.

**The bar is measured, not chosen.** A harness that substitutes its own constants manufactures defects — this nearly produced a false vulnerability report on SN22, where `MIN_SAMPLES` is 10 and the first run passed 3. Every threshold in a subnet adapter comes from the subnet's own source.

---

## The record

The real output of this project is a record of measurements that can be checked, not a
score. Two things are sold from it; both are the same data, at two depths.

| | **Rule behaviour report** (one subnet, once) | **Network mechanism history** (all subnets, ongoing) |
|---|---|---|
| what it is | your scoring rule reproduced as one adapter, run against the six adversaries and an honest baseline, plus one validator-side round | the 12-hourly structural reads of every subnet the chain lists, with the mechanism-behaviour table beside them |
| delivered as | a written report: measured values, the line we drew, the distance to that line, what was not modelled | dated CSV + JSONL + the page that cites them, each with a SHA256 and the command that regenerated it |
| cadence | once per rule revision | every 12 hours; a missed read is marked as missed and never interpolated |
| **not included** | anything about price, yield, or whether the subnet will do well | same; plus, there is no backfill before 2026-11-28 and there never will be |

**What we do not sell:** price predictions, yield or emission forecasts, recommendations
to buy or stake, a token, or a number that does not appear in a file we ship. There is no
SLA on top of the published cadence. This project will never produce a price forecast —
that sentence is a rule, not a disclaimer.

The first owner to commission a report gets it free or near-free, on one condition: the
result is published, including the case where the rule fails.

### What a reader can check, and what the record cannot say yet

- **Schema.** Every read carries a `schema_version` (`structure/1`). When the shape or
  the meaning of a column changes, `docs/SCHEMA.md` records what changed, why, the date
  it took effect, and whether old rows were recomputed.
- **Revision policy.** A wrong read is never deleted. It is marked `revised`, with the
  reason, and both versions stay in the file.
- **Last successful read** is printed on the report page and on the site. A run that
  covered 131 of 132 subnets says 131 — the unread subnet is named, not filled in.
- **How to check a row:** take its `block`, re-read that block from a node, recompute
  the column, compare the SHA256 of the export.
- **How long the history is:** the series starts 2026-11-28. A direction needs three
  observations spaced across days; how many subnets meet that today is printed at the
  top of `docs/STATUS.md`, and it is not the same number as the read count. Do not read
  766 reads as 766 samples.

## Status

```
<!-- gen:live -->assay 0.9.51 · 740 tests · 766 chain reads · 132 subnets<!-- /gen:live -->
```

**The tool is free and open source. The audit is the product**: a written review
of a mechanism before its subnet launches, and a hosted check on every change to
the scoring rule afterwards. There are no paying customers yet; the first paid
audit is the next milestone, and [`docs/STATUS.md`](docs/STATUS.md) keeps that
sentence honest.

Full state, including what is unfinished: [`docs/STATUS.md`](docs/STATUS.md).

[`docs/PLAN.md`](docs/PLAN.md) — the four phases, and what is deliberately unscheduled.
[`docs/ENVIRONMENTS.md`](docs/ENVIRONMENTS.md) — the three walls between a cloned repository and a verdict.

---

## Develop

```bash
git clone https://github.com/yu7dan/assay && cd assay
uv venv && source .venv/bin/activate
uv pip install -e '.[dev]'
make test        # <!-- gen:make-tests -->740<!-- /gen:make-tests --> tests
make status      # regenerate every number in this README
make status-check # fail if this README is stale
```

`tools/gen_status.py` owns the marked blocks. Editing one by hand fails `make status-check`, which is the only thing that has kept this file honest — it has drifted three times.

---

## Licence

MIT. See [LICENSE](LICENSE).
