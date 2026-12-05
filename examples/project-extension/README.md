# A real project extension

This directory is a workspace with one project adapter:

```
.assay/adapters/hello.py   # create(api) + score()
input/rows.json            # the fixture score() reads through api.read_json()
```

`hello.py` imports no assay module. It consumes only the injected read-only API:
`schema`, `cwd`, `read_text`, `read_json`, `run`, and `version`.

## Inspect it

```sh
assay ext list --cwd examples/project-extension
```

The first run shows:

```
hello  adapter  untrusted  project  .../.assay/adapters/hello.py
```

Project code is untrusted by default and is not imported.

## Trust it

For one run:

```sh
assay ext list --cwd examples/project-extension --trust-project
```

The entry becomes `active`, and the adapter's `score()` can be loaded and
called. `--trust-project` does not write trust state, so the next plain
`assay ext list` is untrusted again.

To remember it for this exact file content:

```sh
assay ext list --cwd examples/project-extension --trust-always
```

This records the workspace path hash and manifest hash in
`~/.config/assay/trust.json`. Editing `hello.py` invalidates the remembered
trust.

Trusted extensions are arbitrary Python running with your user permissions.
v1 does not sandbox them.

## Disable it

Create `.assay/extensions.json` in this directory:

```json
{"disabled": ["adapter:hello"]}
```

`assay ext list` then reports `disabled` and does not import the file, even if
the workspace is trusted. `--no-extensions` also disables this project entry
and loads only builtins.
