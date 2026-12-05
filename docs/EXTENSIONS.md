# Extensions

assay v1 opens two extension points: **adapters** (`adapter:name`) and
**scenarios** (`scenario:name`). Renderers, commands, and report formats are
reserved for later.

## Files

```
.assay/adapters/<name>.py
.assay/scenarios/<name>.py
~/.config/assay/adapters/<name>.py
~/.config/assay/scenarios/<name>.py
```

The file stem is the extension name; `create(api)` must declare the same name.
Priority is project > user > builtin. A same-name higher-priority entry wins;
the lower entries are listed as `shadowed`.

## Plugin shape

```python
def create(api):
    if api.schema != "assay.ext/1":
        raise RuntimeError(api.schema)
    return {
        "name": "example",
        "description": "what this adapter does",
        "entry": "score",
        "version": "1",
    }


def score(batch, evaluate):
    return {response.uid: evaluate(response) for response in batch.responses}
```

`api` has exactly `cwd`, `read_text`, `read_json`, `run`, `schema`, and
`version`. `run(argv)` takes an argument list, not a shell string.

A trusted caller can load the same file with `assay.ext.load_plugin(...)`; the
returned `Extension.entrypoint` is the callable named by `entry`, after
`create(api)` has run. `assay ext list` only inspects and classifies.

```python
from assay.ext import load_plugin

extension = load_plugin(path, cwd=workspace)
result = extension.entrypoint(batch, evaluate)
```

`kind` and `source` are inferred from the path (`.assay/adapters/` or
`scenarios/`). `load_plugin` does no trust check; the caller must make that
decision first.

## Trust and security

- Project `.assay/` code is untrusted by default and is not imported.
- `assay ext list --trust-project` trusts the current manifest for one run.
- `assay ext list --trust-always` remembers the workspace path hash and
  manifest hash in `~/.config/assay/trust.json`.
- A trust flag never applies when no readable project manifest exists:
  `--trust-project` is ignored, and `--trust-always` refuses with exit 2
  instead of writing an empty manifest.
- Symlinks resolving outside the workspace are listed as `untrusted`; their
  target is not read for hashing and is never executed.
- `--no-extensions` wins over both trust flags.
- Editing, adding, or removing a project extension changes the manifest hash
  and invalidates remembered trust.
- `--no-extensions` or `ASSAY_NO_EXTENSIONS=1` loads only builtins. User and
  project entries are listed as `disabled`.
- `.assay/extensions.json` or `~/.config/assay/extensions.json` may contain
  `{"disabled": ["adapter:name"]}`. A disabled higher-priority entry still
  claims its name, so it does not silently reveal a lower-priority same-name
  entry.

**Trusted extensions are arbitrary Python with your user permissions.** v1 does
not sandbox them. Untrusted extensions are never imported. Importing
`assay.*` internals from an extension is unsupported and may break across
versions; it is not a security boundary and is not blocked.

Project code is compiled from the exact bytes hashed for the trust check, so
swapping a file after the check does not change what runs. v1 project
extensions are single files; multi-file packages are v1.1.

## Listing

`assay ext list` shows `active`, `shadowed`, `disabled`, `suppressed`,
`untrusted`, and `invalid`, with level, provider, source path, and reason.
`--json` emits the shared `ViewSet` vocabulary (a table plus notices), not a
private schema.
