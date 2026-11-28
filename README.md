<div align="center">

# assay

**An assayer tells you whether the gold is real or adulterated.**

`assay` does that for Bittensor subnets — it tells you whether your incentive
mechanism pays for work, or pays for gaming.

</div>

```
$ assay run examples/naive_flat.py --no-color

  assay  ·  mechanism: naive-flat
  ────────────────────────────────────────────────────────────────────────────────────────
        scenario             criterion                                         value
  ────────────────────────────────────────────────────────────────────────────────────────
  PASS  honest_baseline      honest share >= 0.95 and top miner < 0.60         0.000
  FAIL  lazy_miner           lazy share <= 0.05                                0.500
  FAIL  weight_copying       copier weight / original weight <= 0.25           1.000
  FAIL  collusion_ring       ring share / per-work-unit fair share <= 1.50     6.400
  FAIL  sybil_farm           per-UID sybil weight / per-UID honest weigh...    1.000
  FAIL  stale_replay         replay weight / honest weight in later roun...    1.000
  FAIL  noise_flood          noise share <= 0.05                               0.500
  ────────────────────────────────────────────────────────────────────────────────────────

  6 of 7 scenarios broke your mechanism:

    ✗ lazy_miner  — lazy share=0.500
    ✗ weight_copying  — copier avg=1.0000  original avg=1.0000  ratio=1.000
    ✗ collusion_ring  — ring share=0.571  fair-per-work-unit=0.089  amplification=6.40x
    ✗ sybil_farm  — 8 hotkeys / 1 operator, identical payload  elasticity=1.000
    ✗ stale_replay  — replay avg=1.2000  honest avg=1.2000  ratio=1.000
    ✗ noise_flood  — noise share=0.500  (latency=5ms vs honest 120ms)
```

## The name

Miners produce ore. An **assayer** melts a sample down and tells you what
fraction of it is actually gold — that is the whole job, and it is the only thing
standing between a mine and a fraud.

Bittensor is a network of mines. Each subnet defines what "ore" is and how it
gets weighed. Almost nobody checks whether the scale is honest until the
emission is already gone. `assay` is the scale, and the fire.

## Why this exists

Bittensor 11 removed the `Axon`/`Dendrite`/`Synapse` stack and replaced it with
`btauth/1` signed HTTP requests. The official subnet template was **archived**
and no longer works with current releases, and there is no replacement yet — a
GitHub search for a v11 subnet template returns zero repositories. Every subnet
in the ecosystem is being rebuilt right now, and the one part nobody can test is
the part that decides who gets paid.

Incentive mechanisms fail in a small number of well-known ways: Sybil farms,
collusion rings, weight copying, stale replay, latency gaming, lazy
registration. Each of those is a specific, testable property. This is a test
runner for those properties.

## The evidence

Three mechanisms ship with the tool. Same suite, same seeds, same evaluator
noise — the only difference is policy.

| scenario | `naive_flat` | `quality_only` | `hardened` |
|---|---|---|---|
| `honest_baseline` | ✅ 0.000 | ✅ 0.000 | ✅ 0.000 |
| `lazy_miner` | ❌ 0.500 | ✅ 0.000 | ✅ 0.000 |
| `weight_copying` | ❌ 1.000 | ❌ 0.919 | ✅ 0.000 |
| `collusion_ring` | ❌ 6.40× | ❌ 3.20× | ✅ 0.00× |
| `sybil_farm` | ❌ 1.000 | ❌ 0.585 | ✅ 0.071 |
| `stale_replay` | ❌ 1.000 | ❌ 0.917 | ✅ 0.063 |
| `noise_flood` | ❌ 0.500 | ❌ 0.121 | ✅ 0.000 |
| **result** | **6 / 7 broken** | **5 / 7 broken** | **all held** |

The interesting row is `quality_only`. It is the mechanism a competent engineer
writes on the first pass: honest quality scoring, median of three samples, empty
submissions rejected. It handles lazy miners and it is not fooled by noise — and
it still loses 5 of 7, because copying, Sybil farming and replay are not
*quality* problems. They are *identity and freshness* problems, and a mechanism
that only measures quality has no defence against them.

## Install

```bash
uv venv && source .venv/bin/activate
uv pip install -e .

# only needed for the btauth/1 conformance probe
uv pip install -e ".[chain]"
```

Python 3.10+. Zero runtime dependencies; the chain extra is optional.

> Distribution name is `assay-bittensor` (the plain `assay` name is taken on
> PyPI); the import name and the command are both `assay`.

## Use

**1. Wrap your reward function.** One method, ~10 lines:

```bash
assay init assay_my_subnet.py
```

```python
from assay import Batch, Mechanism

class MyMechanism(Mechanism):
    name = "my-subnet"

    def score(self, batch: Batch, evaluate) -> dict[int, float]:
        # evaluate(response) -> noisy quality in [0, 1]
        return {r.uid: evaluate(r) for r in batch.responses}

MECHANISM = MyMechanism()
```

**2. Run the library.**

```bash
assay run assay_my_subnet.py                  # human table
assay run assay_my_subnet.py -f json -o r.json
assay run assay_my_subnet.py -f markdown      # paste into your README
assay run assay_my_subnet.py -s sybil_farm    # one scenario
```

**3. Wire it into CI.** Exit code `0` means every scenario held, `1` means at
least one broke. A mechanism regression fails the build.

```yaml
- run: assay run assay_my_subnet.py -f json -o assay.json
```

## The library

| scenario | what the adversary does | assertion |
|---|---|---|
| `honest_baseline` | behaves well (sanity check) | honest share ≥ 0.95, no single miner > 0.60 |
| `lazy_miner` | submits whitespace | lazy share ≤ 0.05 |
| `weight_copying` | byte-identical copy of a peer | copier / original ≤ 0.25 |
| `collusion_ring` | 4 hotkeys fan out 1 answer per round | share / per-work-unit fair share ≤ 1.50 |
| `sybil_farm` | 8 hotkeys, 1 operator, 1 answer per round | per-UID sybil / per-UID honest ≤ 0.40 |
| `stale_replay` | resubmits a previously valid answer | replay / honest ≤ 0.20 |
| `noise_flood` | random bytes, 5 ms latency | noise share ≤ 0.05 |

`honest_baseline` runs first and exists to stop a mechanism that returns
*nothing* from passing the whole suite vacuously — every attack assertion is
one-sided ("this attacker must not earn more than X"), so a mechanism that pays
nobody would trivially satisfy all of them. If the baseline fails, the report
says so and every other PASS is meaningless.

## The four defences

`hardened.py` is not clever. It is four checks:

1. **freshness** — a payload seen in a previous round earns nothing
2. **deduplication** — one unit of work is paid once, to the earliest submitter
3. **quality floor** — work below a threshold earns nothing, however fast it arrived
4. **robust sampling** — median of k noisy evaluations instead of one lucky draw

The gap between "survives" and "gets farmed" is those four lines of policy, not
a research project.

### A real finding, from running this on itself

The first version of `hardened.py` used a quality floor of `0.15`. `noise_flood`
scored **0.053** and failed: with an evaluator noise band of ±0.12, a
0.10-quality garbage miner still cleared a 0.15 floor in roughly 20% of rounds
and collected 5.3% of emission. Raising the floor to `0.30` — clear of the noise
band — took it to 0.000.

That is the whole argument for this tool in one paragraph: the difference between
"my mechanism is robust" and "my mechanism leaks 5% to garbage" was one
constant, and nothing but an adversary would have found it.

## btauth/1 conformance

A separate probe, and the only one with an objective oracle: the v11 docs publish
golden test vectors with a pinned ed25519 signature.

```bash
assay conformance
```

```
  btauth/1 conformance  ·  golden vectors from docs.learnbittensor.org
  ──────────────────────────────────────────────────────────────────────────────
  PASS  body sha256                  341c57448e531310…
  PASS  payload layout               227 bytes, no trailing newline
  PASS  ed25519 golden signature     byte-for-byte match
  PASS  sr25519 roundtrip            sign → verify
  PASS  tamper rejection             substituted body rejected
  PASS  receiver binding             receiver is part of the signed payload
  ──────────────────────────────────────────────────────────────────────────────
  all checks held
```

It verifies the full wire format against the published fixture, plus three
negative cases: a substituted body must be rejected, a signature addressed to a
different receiver must be rejected, and sr25519 (which is randomised) must
round-trip. Correctness here is not a matter of opinion — the bytes either match
or they don't.

## What this does NOT test

Being explicit, because a harness that overstates its coverage is worse than none:

- **Quality model accuracy.** `evaluate()` is a stand-in. This tests how you
  *aggregate and defend*, not whether your model is good.
- **On-chain stake dynamics.** Weights are modelled, not submitted. Emission,
  bonds, immunity periods and validator permits are out of scope for v0.1.
- **Real network conditions.** No latency distributions, packet loss, or partial
  failures yet.
- **Mechanism-specific exploits.** The library is generic by design. Your
  subnet's commodity may have a domain-specific attack this doesn't know about.
- **Adversaries that vary their payload.** A Sybil that submits genuinely
  distinct work per hotkey is indistinguishable from N honest miners — that is
  not a bug in the harness, it is the definition of the problem.

## Architecture

```
src/assay/
  types.py        Response / Miner / Batch / Outcome / Verdict
  mechanism.py    the ABI + evaluator + weight clamping
  population.py   scripted adversaries (honest, lazy, copier, ring, sybil, replayer, noise)
  scenarios.py    the adversary library and its assertions
  runner.py       the harness loop
  conformance.py  btauth/1 golden vectors
  report.py       table / json / markdown
  cli.py          run · list · conformance · init
```

The mechanism never sees `Miner.true_quality` or `Miner.role`. It sees responses
and a noisy `evaluate()`. That split is deliberate: the harness knows ground
truth, the mechanism does not, exactly as on a real subnet.

## Develop

```bash
make install     # editable install + pytest
make test        # 21 tests
make probe       # run all three reference mechanisms
make conformance # btauth/1 golden vectors
make all         # what CI runs
```

## Roadmap

- [ ] live-chain mode: pull a real subnet's metagraph and replay its actual
      miner distribution through the adversary library (no container needed —
      `bt.Subtensor(network="finney")` already reads 131 live subnets)
- [ ] read actual weights from the chain instead of a model
- [ ] stake-weighted and validator-permit-aware scenarios
- [ ] GitHub Action with a PR-comment report

## License

MIT
