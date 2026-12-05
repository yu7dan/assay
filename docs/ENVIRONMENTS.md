# Building an environment for a subnet

`assay check` used to answer every missing dependency the same way: with a
placeholder module that answers any attribute. That default is right — a verdict
produced through placeholders is not a verdict — but it made the tool's most
useful answer "no".

This page records what actually stands between a cloned subnet repository and a
verdict, measured on three real ones on 2026-12-01.

## The flag

```
assay check <repo> --install
```

Reads the repository's dependency declarations, builds a virtual environment
under `~/.cache/assay/envs/`, and reads the rule with its real dependencies.

- **Opt-in.** Building runs the repository's own install metadata, which is
  arbitrary code. Nothing is fetched without `--install`.
- **Isolated.** One environment per repository, keyed by path and by the content
  of its declarations. The caller's interpreter is never modified; the
  environment is put on `PYTHONPATH` for the subprocess that imports the rule.
- **Idempotent.** A built environment carries a marker holding its digest.
  Change a requirement and the digest changes, so the next run builds somewhere
  new rather than mutating a tree pip already resolved.

## What it reads

| file | when |
|---|---|
| `requirements.txt` | always preferred when present at the root |
| `pyproject.toml` | `[project] dependencies`, or `[tool.poetry.dependencies]` |
| nested declarations | only when the root declares nothing — a uv/hatch workspace root declares `dependencies = []` and lists members |

Two things are deliberately not honoured:

- **pip options.** `--index-url`, `--find-links`, `-r` are dropped. Forwarding
  them would make this tool fetch from wherever a repository's author builds.
- **workspace siblings.** In a monorepo, `dependencies = ["common"]` names a
  package the repository builds itself. It is not on any index, and asking pip
  for it fails halfway through the build. Dropped, and said so.

## The three walls

Measured on 2026-12-01 with assay 0.8.2. Only the first is about installing
anything.

### 1. Dependencies — solved

| repository | before `--install` | after |
|---|---|---|
| `desearch-ai/subnet-22` | imports, scaffold | imports, scaffold |
| `macrocosm-os/prompting` | `unsupported operand type(s) for |: '_Any' and 'NoneType'` | dependencies resolve; fails on a system library (below) |
| `taoshidev/proprietary-trading-network` | imports, scaffold | see below |
| `DaniLabsAI/subnet` (SN2) | `ModuleNotFoundError: bittensor_wallet`, `certifi` | dependencies resolve; fails on the same system library |

SN22 needed Python 3.10+ and seven packages. Neither is hard; both were reported
as "could not import the rule", which is true and useless. That message now names
the remedy.

### 2. System libraries — not solved, and not ours

`macrocosm-os/prompting` builds, then fails:

```
a native library the rule needs is missing
  — /opt/homebrew/opt/openssl@3/lib/libssl.3.dylib
```

The cause is a wheel, not the subnet. `bittensor-wallet` ships
`bittensor_wallet.cpython-312-darwin.so` with Homebrew's OpenSSL path baked into
its load commands:

```
$ otool -L .../bittensor_wallet.cpython-312-darwin.so
  /opt/homebrew/opt/openssl@3/lib/libssl.3.dylib (compatibility version 3.0.0)
```

That path exists only on a machine with Homebrew's `openssl@3` installed. On a
Mac without it, the import fails with a message about a directory the reader has
never heard of. Version 4.1.1, the current one, still does this.

Two of the three repositories checked now stop here — SN2 (`DaniLabsAI/subnet`)
as well as `macrocosm-os/prompting` — and both declare the same pinned
`bittensor-wallet==4.1.1`. That makes it the most common wall in practice,
ahead of the data model: it is a packaging fact about a dependency the whole
ecosystem shares, so it is not something any single subnet can be blamed for,
and it is why the message says "belongs to the machine" rather than naming a
subnet error.

This is worth naming precisely because it is not a subnet defect and not an assay
defect: it is a published artifact that only runs on its author's machine. A tool
that says so is more useful than one that says "could not import".

### 3. The subnet's own data model — the real wall

Both repositories that import cleanly refuse for the same reason:

```
this rule takes 2 arguments and 2 of them (hotkeys, shares) describe the
subnet's own data model, which assay does not invent
```

`score(rows, assigned, fetched, seed, min_samples, match_ratio)` on SN22 and
`combine_scores(scoring_dict)` on SN8 both take the subnet's own vocabulary.
No generic adapter can supply it, because supplying it means inventing what the
subnet receives — which is the one thing this tool refuses to do.

**That is not a bug to fix.** It is the shape of the problem: a mechanism is a
function of its own world, and a harness that does not know the world cannot
judge the mechanism.

The way through is the tunnel (`examples/real/sn22_tunnel.py`): write the world
once, by hand, from the repository's own schema — then run many synthetic
populations through it. The input builder is per-subnet work. The scenarios are
not.

## What `--install` is actually for

Not "make every subnet judgeable". It is:

1. **Turning an unactionable refusal into an actionable one.** "could not import
   the rule" became "this repository declares its dependencies in
   `pyproject.toml`" or "a native library the rule needs is missing — <path>".
2. **Making the tunnel cheap.** A hand-written input builder still has to run
   inside the subnet's dependencies. That is what this builds.
3. **Finding infrastructure defects.** A wheel that only runs on its author's
   machine is exactly the kind of thing a dataset of 131 subnets should surface,
   and it took one `otool` to confirm.

## Two more walls, found on the subnet the scan flagged

netuid 114 (Bitts) is the most concentrated subnet in the 2026-12-01 snapshot:
217 miners paid and one takes 99.2%. Running `assay check --netuid 114` against
it exercised the whole chain — chain → repository → environment → probe — and
found three more ways a repository can refuse to be read.

### One bad dependency was costing the whole environment

SOMA declares 134 requirements. One of them is a benchmark harness fetched from
git, and its wheel fails to build:

```
ERROR: Failed to build 'git+https://github.com/Qiushao-E/SWE-Explore-Bench.git@main'
```

Installation was all-or-nothing, so that single failure left a virtualenv
containing nothing but `pip` and `_self_check` reported the rule unimportable for
a reason that had nothing to do with the rule.

Now: index requirements install as one batch, anything fetched from a URL or VCS
installs one at a time. A failure is isolated to the package that caused it,
recorded on `Build.skipped`, and printed. An environment missing one declared
package can still read the rule; a missing package it actually needs is then
reported by name at import time, which is the honest place for it.

### A monorepo hides its packages

```
ModuleNotFoundError: No module named 'app'
```

`app` was not missing. It was at `mcp_platform_services/common/app/`, and the
rule imports it as `app.services...` — resolvable only if that subdirectory is on
`sys.path`. Adding the repository root is not enough for the multi-service layout
most subnets use.

The generated adapter and the probe script now add every second-level directory
that contains a package (`child/__init__.py`) to `sys.path`. That is a heuristic,
and it is the one that works: it is what a human does by hand in these repos.

### A mechanism can return a dataclass

`calculate_incentive_weights()` returns an `IncentiveCalculationResult`, not a
dict. The probe rendered it as an opaque repr and reported "cannot read".

It now lifts dataclass fields into a mapping before rendering, and looks for a
weights-bearing field: empty means no miner was paid, non-empty means the
mechanism assigned weight to a submission carrying nothing.

### The result

```
· HELD*  results/app/services/incentive_calculator.py:177 calculate_incentive_weights()
  returned no weights for an empty submission
  called with miner_category_scores={}, categories=[], burn_ratio=0.0
```

Bitts burns the whole emission when nothing is submitted. The 99.2% concentration
is therefore **not** the mechanism paying freeloaders — which is the first time
this tool has been able to say that about a subnet it flagged itself.
