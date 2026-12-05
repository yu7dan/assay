# The pull-request gate

`assay run` fails on **any** THROUGH. A pull request needs a different question:

> Did *this change* move a scenario from inside the line to past it?

A rule may already be THROUGH on the base branch. A branch may also legitimately
move one back inside. The gate therefore runs the **base** adapter and the
**head** adapter with the same seed and population, and fails only when a
scenario that was not THROUGH on base is THROUGH on head.

```
assay gate --base /tmp/base_adapter.py --head path/to/adapter.py --seed 0 \
  --comment gate.md --json gate.json
```

- `--base` is the adapter as it exists on the base branch (extract it from git).
- `--head` is the adapter in the working tree.
- `--seed` / `--sigma` must be the same on both sides; the fingerprint records
  them with the two adapter sha256s, the suite version and the rule's commit.
- `--comment` writes the markdown table for the PR comment; `--json` writes the
  fingerprint and the rows for an artifact.
- Exit `0` when no scenario is newly THROUGH, `1` when one is, `2` when an
  adapter could not be loaded.

The table has one row per scenario: `base`, `head` and the change
(`new THROUGH`, `fixed`, `still THROUGH`). A THROUGH that was already on the
base branch is shown as `still THROUGH` and does not fail the gate.

## A workflow to copy

```yaml
name: assay gate
on: pull_request

permissions:
  pull-requests: write
  contents: read

jobs:
  gate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - uses: astral-sh/setup-uv@v5
        with:
          enable-cache: true

      # `assay gate` ships after 0.9.52. Pin ASSAY_REF to an assay tag or commit
      # that contains `gate` (not the subnet PR's head, which is a different
      # repository). Replace the SHA below with the release tag once one exists.
      - name: Environment
        env:
          ASSAY_REF: "2df9956"   # a real assay commit; pin to the release tag later
        run: |
          uv venv --python 3.12
          uv pip install "assay-bittensor @ git+https://github.com/yu7dan/assay@${ASSAY_REF}"

      # The adapter as the base branch has it. Pass the ref through the
      # environment, never interpolated into the shell line.
      - name: Base adapter
        env:
          BASE_REF: ${{ github.base_ref }}
        run: |
          git show "origin/$BASE_REF:path/to/adapter.py" > /tmp/base_adapter.py
          echo "BASE_COMMIT=$(git rev-parse "origin/$BASE_REF")" >> "$GITHUB_ENV"

      - name: Gate
        env:
          BASE_REF: ${{ github.base_ref }}
          HEAD_REF: ${{ github.head_ref }}
          HEAD_SHA: ${{ github.event.pull_request.head.sha }}
        run: |
          uv run assay gate \
            --base /tmp/base_adapter.py \
            --head path/to/adapter.py \
            --base-ref "$BASE_REF" \
            --head-ref "$HEAD_REF" \
            --base-commit "$BASE_COMMIT" \
            --head-commit "$HEAD_SHA" \
            --seed 0 \
            --comment gate.md \
            --json gate.json

      # Forks get a read-only token; the gate still runs, the comment is skipped.
      - name: Comment
        if: always() && github.event.pull_request.head.repo.full_name == github.repository && hashFiles('gate.md') != ''
        uses: marocchino/sticky-pull-request-comment@v2
        with:
          path: gate.md

      - name: Fingerprint
        if: always() && hashFiles('gate.json') != ''
        uses: actions/upload-artifact@v4
        with:
          name: assay-gate
          path: gate.json
```

## What the gate does not say

- It is not a production finding. The populations are scripted; no live miner is
  involved.
- It does not compare two different mechanisms as if one repaired the other: both
  sides are the same adapter path, one from base and one from head.
- A `NOT MODELLED` row is not a pass; the table prints it as the harness's
  refusal, with the reason on the run.
- The reference line is this project's choice, not a chain standard. Moving it
  changes which rows are THROUGH; the gate uses one fixed line for both sides.
- A fingerprint identifies the comparison; it is not a signature.
