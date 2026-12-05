# SN22 demo workspace

This is a persisted workspace seeded from the real SN22 adapter, not typed
fixtures:

```
examples/real/sn22_paid_volume.py   # the measured adapter
adapters/registry.json              # subnet/rule provenance
```

It contains the SN22 subnet record, the `sn22_paid_volume` rule record, and one
seven-scenario run. The run's `sybil_farm` row is `0.421875` against its own
`0.40` line, so it is `THROUGH`.

## Open it

From the repository root:

```sh
cd examples/demo-workspace
assay
```

The TUI opens this `.assay` workspace with `subnet 22`, `sn22_paid_volume`, and
the last run already visible; no network scan is needed.

Headless resume:

```sh
assay resume --cwd examples/demo-workspace
assay resume --cwd examples/demo-workspace --session "$(ls examples/demo-workspace/.assay/sessions | tail -1)"
```

## Regenerate

```sh
python tools/seed_demo_workspace.py --out examples/demo-workspace --force
```

The script uses `Session.open(..., journal=True)`, `select_subnet(22)`,
`select_rule("sn22_paid_volume")`, and `run("rule test")`. It reads the adapter
through `assay.runner.run_all` and the rule metadata from
`adapters/registry.json`.
