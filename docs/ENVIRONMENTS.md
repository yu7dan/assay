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
