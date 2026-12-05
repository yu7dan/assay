# Security policy

## What this covers

- **The package and CLI** — `assay-bittensor`, the `run`, `check`, `history`,
  `report` and `export` commands, and the Python modules they import.
- **Generated artefacts** — the HTML/PDF mechanism report, the dated structure
  pages, the series CSV/JSONL files and their `SHA256SUMS`.
- **Published claims** — a number on a page, a citation in a report, or a row in
  `adapters/registry.json` that does not match the bytes it names.
- **This repository's own code and workflows** — including the composite GitHub
  Action and the scripts under `tools/`.

Out of scope: third-party subnet repositories, the upstream `bittensor` package
itself, and a subnet's on-chain behaviour. Report those to their maintainers.

## Supported versions

Fixes land on `main` and the latest release published to PyPI. Older tagged
releases are handled case by case; we may ask you to reproduce on the current
release before a fix is written. The package declares Python 3.10–3.13, and CI
runs that matrix.

## Report a security issue

Use a **private GitHub security advisory**:

<https://github.com/yu7dan/assay/security/advisories/new>

Please do not open a public issue with the details. If GitHub advisories are not
available to you, open a minimal public issue that says only that you need a
private channel, and wait for a reply.

A report is actionable when it includes:

- the version or commit you tested, and the command you ran;
- the smallest reproduction you can give, or the affected file and line;
- what an attacker gains, or which published claim is wrong;
- whether you want to be credited, and whether you intend to publish.

Do not include private keys, seeds, mnemonics, API tokens, or any credential in a
report or an attachment.

## Response targets

These are targets for a small project, **not a service-level agreement**:

| step | target |
|---|---|
| acknowledgement | within 5 business days |
| initial assessment | within 10 business days |
| fix or mitigation | depends on severity and reachability; no fixed date is promised |

We will say what we know, including when we cannot reproduce a report. There is
no paid bug bounty.

## What we will not do

- Hold, request, or use a private key, seed phrase, or wallet.
- Run a validator, miner, or node on your behalf, or sign a transaction for you.
- Accept credentials for a live account or a hosting provider.
- Tell you that a subnet is safe. The harness measures a rule against scripted
  populations; it is not a security audit of a live network.
- Promise that third-party code is free of problems, or that a passing run
  covers every population and round.

## Disclosure and corrections

We aim to ship a fix or a documented mitigation before publishing details, and
to credit the reporter unless asked not to. If a published reading or finding is
wrong, the correction path is the issue template — see
[`.github/ISSUE_TEMPLATE/correction.md`](.github/ISSUE_TEMPLATE/correction.md).
A correction is published with its evidence, not silently edited away.
