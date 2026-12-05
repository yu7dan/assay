# Publishing to PyPI

**Status: live at https://pypi.org/project/assay-bittensor/ (<!-- gen:pin -->0.9.52<!-- /gen:pin -->, trusted
publisher). Each release is re-installed from PyPI into a clean venv before it
counts as shipped.**


Two paths. Either works; the first needs no secret anywhere, the second was the
one actually used for the first release and is simpler if you already have a
token.

## Before every release

`make status` rewrites `docs/STATUS.md` from the tree — version, test count,
command list, and the three-tier table re-run from the reference mechanisms.
`make status-check` exits non-zero if any generated page no longer matches, and
is what catches a page claiming a version that shipped two releases ago. It runs
in CI, in the `verify` job, so a pull request that changes a countable thing
without running `make status` is red before it merges rather than stale after.

This page's own version line is one of those generated values; it said `0.8.0`
while PyPI served `0.9.51`, which is what a typed number does when nothing
re-reads it.

## Token hygiene after the first upload

An account-scoped token was used for the initial release and was shared in a
chat transcript. **Rotate it.** Create a new token scoped to `assay-bittensor`
only, revoke the old one at https://pypi.org/manage/account/token/, and keep the
replacement in a password manager rather than a chat window.

---

## Path A — Trusted Publishing (recommended)

No API token exists. PyPI trusts GitHub's identity token instead, so there is
nothing to leak, store, or rotate. Once configured, publishing is `git push`
a tag.

**Status: the workflow is built and verified. One PyPI-side step remains, and it
needs a logged-in human.**

### The one manual step

Open this page while logged in to PyPI:

**https://pypi.org/manage/account/publishing/**

Click **"Add a new pending publisher"** and fill exactly these five fields:

| Field | Value |
|---|---|
| PyPI Project Name | `assay-bittensor` |
| Owner | `yu7dan` |
| Repository name | `assay` |
| Workflow name | `publish.yml` |
| Environment name | `pypi` |

Click **Add**.

These values are not guesses. They were read back from the OIDC claims of a real
GitHub Actions run on tag `v0.4.0`:

```
sub:                repo:yu7dan@229129755/assay@...:environment:pypi
repository:         yu7dan/assay
repository_owner:   yu7dan
workflow_ref:       yu7dan/assay/.github/workflows/publish.yml@refs/tags/v0.4.0
environment:        pypi
```

That run failed with `invalid-publisher: valid token, but no corresponding
publisher` — which is the expected result before the step above is done, and
confirms the GitHub side is correct.

### Then, forever after

```bash
git tag v0.4.1
git push origin v0.4.1
```

The workflow refuses to publish if the tag and the `pyproject.toml` version
disagree, installs the built wheel into a clean environment and runs the CLI
before publishing, then uploads. A package that cannot be installed should not
reach the index.

---

## Path B — Manual upload with an API token

If Trusted Publishing is not an option, a token works.

### 1. Enable 2FA first

PyPI requires it. Without 2FA the token page will not give you a button.

https://pypi.org/manage/account/ → **Two factor authentication (2FA)** →
**Add 2FA with authentication application** → scan the QR with any authenticator
app (Google Authenticator, 1Password, Authy) → confirm a 6-digit code.

### 2. Create the token

https://pypi.org/manage/account/token/ → **Add API token**

- Token name: `assay-upload`
- Scope: **Entire account (all projects)** — required for the first upload,
  because `assay-bittensor` does not exist yet and you cannot scope a token to a
  project that does not exist.

It is shown **once**. Copy it.

### 3. Upload

```bash
cd assay
uv build
uvx twine upload dist/* -u __token__ -p pypi-AgEIcHlwaS5vcmc...
```

`__token__` is literal — it is not your username.

### 4. Afterwards

Replace that account-wide token with one scoped to `assay-bittensor` only, and
store it in a password manager rather than a shell history.

---

## Why the package is called `assay-bittensor` but the command is `assay`

`assay` is taken on PyPI. The distribution name and the import/command name are
allowed to differ, and this is standard practice — `python-dateutil` installs
`dateutil`, `beautifulsoup4` installs `bs4`.

```bash
uv pip install assay-bittensor   # distribution
assay run my_subnet.py           # command
from assay import Mechanism      # import
```

---

## You do not need PyPI at all

Worth stating plainly, because it is easy to treat publishing as a blocker:

```bash
uvx --from git+https://github.com/yu7dan/assay assay --version
```

Verified working: that command builds from the tagged commit and prints
`assay 0.4.0`. Anyone can use the tool today with no index involved. PyPI is
convenience and discoverability, not a prerequisite.
