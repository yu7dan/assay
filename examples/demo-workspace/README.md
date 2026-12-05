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

## Inspect it

From the repository root:

```sh
assay resume examples/demo-workspace
assay resume examples/demo-workspace --session "$(ls examples/demo-workspace/.assay/sessions | tail -1)"
```

The first command prints the workspace/session plus `SN22 · sn22_paid_volume`
and `3 record(s)`. The second shows the same state for a named session.

## Open it in the TUI

The TUI does not open a workspace just because `assay` starts in that directory.
Start it, then open the demo explicitly:

```sh
cd examples/demo-workspace
assay
# at the : prompt
:open .
```

On current main, `:open .` does not resume the persisted SN22 session and does
not populate the rule/last-run panes; it reports
`v0: no Session or discovery probe is wired; nothing was opened`. Use
`assay resume examples/demo-workspace` above for the real state. Opening the
persisted Session and refreshing rule/last run in the TUI lands with #52.

## Regenerate

```sh
python tools/seed_demo_workspace.py --out examples/demo-workspace --force
```

The script uses `Session.open(..., journal=True)`, `select_subnet(22)`,
`select_rule("sn22_paid_volume")`, and `run("rule test")`. It reads the adapter
through `assay.runner.run_all` and the rule metadata from
`adapters/registry.json`.
