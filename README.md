<h1 align="center">
  <a href="https://assay-bittensor.vercel.app"><img src="https://raw.githubusercontent.com/yu7dan/assay/main/assets/logo/assay-mark-256.png" alt="assay" width="96" valign="middle" /></a> assay
</h1>

<p align="center">
  <a href="https://pypi.org/project/assay-bittensor/"><img src="https://img.shields.io/pypi/v/assay-bittensor?color=e44a0a&style=flat" alt="PyPI version" /></a>
  <a href="https://pypi.org/project/assay-bittensor/"><img src="https://img.shields.io/pypi/dm/assay-bittensor?color=e44a0a&style=flat" alt="Downloads" /></a>
  <img src="https://img.shields.io/badge/license-MIT-e44a0a?style=flat" alt="MIT licence" />
  <a href="https://github.com/yu7dan/assay/actions/workflows/assay.yml"><img src="https://github.com/yu7dan/assay/actions/workflows/assay.yml/badge.svg" alt="CI" /></a>
  <!-- gen:python-badge --><img src="https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-e44a0a?style=flat" alt="Python 3.10 to 3.13" /><!-- /gen:python-badge -->
  <a href="https://assay-bittensor.vercel.app"><img src="https://img.shields.io/badge/reports-live-e44a0a?style=flat" alt="Live reports" /></a>
</p>

<h2 align="center">Test the scoring rule before the miners do.</h2>

<p align="center">
  A Bittensor subnet pays miners according to rules its owner wrote in code.
  An assayer melts a sample down and tells you what fraction of it is real gold;
  assay does that for those rules — six scripted adversaries and an honest baseline, one exit code.
</p>

<p align="center">
  The reference line is this project's choice, used to make a measurement legible;
  the tool reports measurements and what it does not model, not a rating or a verdict.
  It does not test whether your quality model is good, and no subnet has been made
  safer by it yet.
</p>

<h3 align="center"><a href="https://assay-bittensor.vercel.app"><ins>Read the reports</ins></a> &nbsp;·&nbsp; <a href="#install"><ins>Install</ins></a> &nbsp;·&nbsp; <a href="docs/STATUS.md"><ins>What is proven →</ins></a></h3>

<p align="center">
  <a href="https://assay-bittensor.vercel.app"><picture><source srcset="docs/assets/readme/assay-run.webp" type="image/webp"><img src="docs/assets/readme/assay-run.poster.jpg" alt="assay run against a mechanism that pays for quality alone — five of the six scripted adversaries get through" width="960" /></picture></a>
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

#### Break it six ways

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

## The record

The recorder is scheduled twice a day (06:10 and 18:10 local, UTC+8 = 22:10
and 10:10 UTC). Until 2026-12-03 it read a 30-subnet panel; since then it reads
the whole network. A missed read is a missing row:
[`/reports`](https://assay-bittensor.vercel.app/reports) prints the last
successful read, and the raw CSV carries the gap. The window is short and spans
the panel's growth from 30 subnets to the whole network (two changes); a
per-subnet direction is not a network trend. The generated series row above
states the current counts.

The `766 chain reads` in the status line is a **read count**, not a sample count.
The sample count is the `with a usable payout sample` figure in that row;
`/reports` prints the schema version and the last successful read.

The series is documented as `structure/1` in [`docs/SCHEMA.md`](docs/SCHEMA.md).
That schema is a definition here and a string in the report, not a column on
every CSV row; `/reports` prints the schema version and the last successful read
alongside the citation.

The four watched rules and their source states are at
[Changes in the four reproduced rules](https://assay-bittensor.vercel.app/changes);
the two claims fixed before their window opened are at
[Pre-registered tests](https://assay-bittensor.vercel.app/prereg).

---

## Evidence, not claims

Every number below is produced by a test or a recorded observation. `make status-check` fails the build if any of them drift from what the code does.

| claim | value |
|---|---|
| **Tests** | <!-- gen:tests -->1149<!-- /gen:tests -->, Python <!-- gen:python -->3.10–3.13<!-- /gen:python --> |
| **Commands** | <!-- gen:commands -->20<!-- /gen:commands --> |
| **Runtime dependencies** | one — `jinja2`, for the share renderer. `bittensor` is an optional extra |
| **Model fidelity** | reproduces on-chain incentive across 17 mainnet subnets, median TVD 0.001 |
| **Conformance** | `btauth/1` golden vectors match byte for byte |
| **Real subnet findings** | SN34 `sybil_farm` 0.020 → **0.545 THROUGH** after the attack was split in two |
| **Recorded series** | <!-- gen:series-row -->132 subnets read · 130 with at least three reads · 68 with a usable payout sample on 2026-12-04 · 5.8 days · not enough for a trend conclusion<!-- /gen:series-row --> |
| **Findings** | [four rules where an adversary got THROUGH](docs/FINDINGS.md), each with the command that reproduces it |

**What is *not* proven:** that any subnet has been made safer by this. There are no real users yet, and no subnet has changed a rule because of a report from this tool. It does not test whether your quality model is good. That is the honest state, and it is on the [status page](docs/STATUS.md) rather than buried here.

---

## Install

```bash
uvx --from assay-bittensor assay list    # run without installing
pip install assay-bittensor              # or install
```

`uvx` needs `--from` because the distribution name and the command name differ — `assay` was taken on PyPI. Same reason `python-dateutil` installs `dateutil`.

Do not `pip install assay`; that is an unrelated package. The distribution here is `assay-bittensor`.

For signature verification and live-chain replay:

```bash
pip install 'assay-bittensor[chain]'
```

<details>
<summary>Pin a version, or install from a clone</summary>

```bash
pip install 'assay-bittensor==<!-- gen:pin -->0.9.52<!-- /gen:pin -->'

git clone https://github.com/yu7dan/assay && cd assay
uv venv && source .venv/bin/activate
uv pip install -e '.[chain]'
```
</details>

---

## Interactive shell

The optional TUI is the same measurement engine, with a real journaled Session:

```bash
pip install 'assay-bittensor[tui]'
cd examples/demo-workspace
assay
```

At the `>` prompt, `:open .` opens the workspace and restores its SN22 rule, run, and source. `:` opens the command palette; `Enter` runs the selected rule; `Tab` cycles the pane (`navigator → rule → source → detail`); `q` exits.

If the workspace contains `.assay/` project code, the TUI shows the trust prompt before importing it. `t` trusts this run only, `a` remembers the workspace's path and manifest hash, and `n` runs without project extensions. Untrusted project code is never executed.

![assay TUI at 120×40](docs/tui/tui-120x40.svg)
![assay TUI at 80×24](docs/tui/tui-80x24.svg)
![assay command palette](docs/tui/tui-palette-120x40.svg)
![assay trust prompt](docs/tui/tui-trust-120x40.svg)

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
| `1` | at least one measured past the line this project draws, or at least one scenario was not modelled |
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

## The repair loop, in four commands

A verdict that says *"this got through"* is half an answer. The other half is the edit,
and then the measurement that says the edit worked. This loop runs on the scaffold
`assay init` writes, so it needs no subnet, no node and no account:

```bash
assay init my_subnet.py                          # the naive rule, five lines
assay run my_subnet.py -f json -o before.json    # 5 of 7 THROUGH, exit 1
#   ... four lines: skip an empty submission, and pay each answer once:
#       if resp.is_empty: continue
#       seen: set[str] = set()
#       if resp.digest in seen: continue
#       seen.add(resp.digest)
assay run my_subnet.py --diff before.json        # the repair, measured
```

```text
  scenario              before                 after                   change
  ──────────────────────────────────────────────────────────────────────────────
  honest_baseline       HELD            0.000  HELD            0.000    +0.000
  lazy_miner            HELD            0.000  HELD            0.000    +0.000
  weight_copying        THROUGH         1.007  HELD            0.000    -1.007
  collusion_ring        THROUGH         3.034  HELD            0.795    -2.238
  sybil_farm            THROUGH         0.577  THROUGH         0.576    -0.002
  stale_replay          THROUGH         1.152  THROUGH         1.155    +0.002
  noise_flood           THROUGH         0.080  THROUGH         0.080    +0.000
  ──────────────────────────────────────────────────────────────────────────────
  2 fixed · 0 THROUGH · 3 still short · 2 HELD
```

Three things to read out of that table, and one to read out of the code:

- **`sybil_farm` barely moves: 0.577 → 0.576.** Deduplicating payloads stops
  answer-copying and a collusion ring sharing one answer. It does nothing about one
  operator running eight hotkeys — *dedupe is not identity*. A repair loop that
  fixed everything on the first try would be a repair loop for a toy.
- **Nothing that passed stopped passing.** `0 THROUGH` is the number that makes the
  other number worth having.
- **`--suggest` gives a quantity, not a patch.** It prints "uid 4 from 0.976 to
  0.242" and "the last round has to fall to 0.035"; it does not write the code.
  Anything claiming this tool repairs a mechanism by itself is overstating it.
- **This is the scaffold, not a real subnet.** The loop measures that the harness
  can tell a rule that got through from a repaired one — that part is on screen. It is not
  evidence that any subnet was changed, and no subnet has been changed.

`tests/test_repair_loop.py` runs the whole loop — init-shaped rule, run, edit,
diff — and fails if `2 fixed · 0 THROUGH` stops being true.

## It refuses rather than guesses

A scanner that picks wrong and then reports *"all seven scenarios failed"* produces a number that looks like a finding and is not. So there are three exits and one of them is a refusal.

| repository | what it picked | what it should have picked |
|---|---|---|
| `desearch-ai/subnet-22` | `format_score() -> str` | `weights_from_shares()`, rank 4 |
| `taoshidev/proprietary-trading-network` | `normalize_scores()` | `combine_scores()` |

Both were wrong in 0.7.1, both are fixed, and both are reproduced as fixtures so the ranking cannot regress silently.

**The bar is measured, not chosen.** A harness that substitutes its own constants manufactures findings — this nearly produced a false report on SN22, where `MIN_SAMPLES` is 10 and the first run passed 3. Every threshold in a subnet adapter comes from the subnet's own source.

---

## Status

```
<!-- gen:live -->assay 0.9.52 · 1149 tests · 766 chain reads · 132 subnets<!-- /gen:live -->
```

**The tool is free and open source. The record is the commercial offer**: a
rule-behaviour report for one subnet's mechanism, and a subscription to the
network-wide mechanism history. Not forecasts, price, returns or tokens. There
are no paying customers yet; the first paid audit is the next milestone, and
[`docs/STATUS.md`](docs/STATUS.md) keeps that sentence honest.

Full state, including what is unfinished: [`docs/STATUS.md`](docs/STATUS.md).

[`docs/PLAN.md`](docs/PLAN.md) — the four phases, and what is deliberately unscheduled.
[`docs/ENVIRONMENTS.md`](docs/ENVIRONMENTS.md) — the three walls between a cloned repository and a verdict.

---

## Develop

```bash
git clone https://github.com/yu7dan/assay && cd assay
uv venv && source .venv/bin/activate
uv pip install -e '.[dev]'
make test        # <!-- gen:make-tests -->1149<!-- /gen:make-tests --> tests
make status      # regenerate every number in this README
make status-check # fail if this README is stale
```

`tools/gen_status.py` owns the marked blocks. Editing one by hand fails `make status-check`, which is the only thing that has kept this file honest — it has drifted three times.

---

## Licence

MIT. See [LICENSE](LICENSE).
