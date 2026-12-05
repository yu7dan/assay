# Working lock

Two workers touch this repository: the hourly loop, and the owner's assistant
when the owner asks for something specific. They overlapped on 2026-11-30 —
the assistant wrote `PLAN.md` while the loop was mid-release, and the loop
committed the assistant's file along with its own changes. Nothing was lost, but
that was luck, not design.

**Rule: claim before you write.**

## How to claim

Before touching anything, read this file.

- `HOLDER: loop` → the assistant asks the owner whether the work can be queued.
- `HOLDER: assistant` → the loop skips its write phase and spends the iteration
  reading, measuring, or updating `LOOP-STATE.md` only. It does not touch source.
- `HOLDER: none` → free. Write your name, the scope, and the time, then work.

Release by setting `HOLDER: none` in the same commit that finishes the work. A
lock older than 45 minutes is stale and may be taken — nobody works a single
change for that long.

## Current

```
HOLDER: none
SINCE:  2026-12-05 05:22
```

Scope: released 2026-12-05 05:22 — the supported Python range gets one home.
        It was typed eight times (README badge and test row, the status
        checklist, five site strings) and one copy had drifted: the site's
        installation table said `3.10 – 3.14`, which no CI job runs. It now comes
        out of `python_range()`/`python_span()` in `tools/gen_status.py`, travels
        into `site/lib/facts.json` as `python`, and the site reads `FACT_PYTHON`;
        a test sweeps the site for a typed range, and an unreadable matrix fails
        the page instead of blanking it. Same round: `/reports`' citation
        `assay / assay` restored to `as2ay / assay` (the 12-04 wordmark sweep
        collapsed the reading-side name into the tool), and three stale
        sentences in `docs/LOOP-PROMPT.md` corrected — the panel has been
        `--full-network` since 0.9.47, four shipped rules have real verdicts,
        and the site's wordmark is `assay`. 743 tests, `make status-check` green
        in a clean clone pair; site `866a4a2` + `04e39dc` deployed and read back.
        No version bump: `src/` did not move.

Scope: released 2026-12-05 04:00 — the guard, not the habit. Inline
        `<!-- gen:tests -->` / `<!-- gen:pin -->` markers now work on any page
        under `docs/`, so `docs/checkpoint-1.md` (the submission record) stops
        printing `129 passing` at 731 collected, `docs/subnets.md` stops
        promising "all 174 tests", and `docs/PUBLISHING.md` stops naming `0.8.0`
        at PyPI 0.9.51; `tools/gen_status.py` renders one table of pages for
        `--check` and for the write path, and the `verify` job runs the check,
        so `docs/STATUS.md` saying 16 docs pages after two merged is a red
        build. Same defect across the repo line: `site/lib/facts.json` said 721
        tests while the tree said 731, because `site/scripts/sync-facts.mjs` was
        a step a person ran; `tools/gen_site_facts.py` writes and checks it now
        and the script is deleted. `dfee681`, site `78bb0e6` + `7fd1578`. No
        version bump: `src/` did not move.

Previous scope, released 2026-12-05 02:12 — the site's cross-section is
        generated. Every page reads `site/lib/data/health-current.json`, written
        by `tools/gen_site_facts.py` from the newest health + same-day scan +
        registry passes; the dated imports, the supply page's 12-02 prose, the
        typed hero card, the home x-ray's typed list and the board's stale block
        went with it. `1c2acea`, site `98bbfba` + `8150bcd`. No version bump:
        `src/` did not move.

Previous scope, released 2026-12-04 23:58 — 0.9.51's sync and the studio's 390 table.
        The 22:05 claim went stale with its work committed (`41e0b57`) and its
        sync unfinished: the site's health panel, `facts.json`, `findings.json`
        and `studio-samples.json` were on disk and in no commit. They are
        `site` `3ed0fa6` now, deployed, and read back off the live page;
        `docs/STATUS.md` was regenerated after two docs pages merged (13 → 15);
        and the panel's 390 misread is fixed by `site/lib/transcript.ts`, where
        prose wraps and a table of figures keeps its columns. No version bump:
        nothing in `src/`.

Previous scope, released 2026-12-04 22:26: `assay health` — the two reads it
        joins named on every surface, the filtered-total bug in `-f json`,
        `--snapshot` for a saved payload, and the studio's last hand-typed panel
        generated from a committed one. Released as 0.9.51.

Previous scope, released 2026-12-04 21:47: Track B2's follow-through — the
        `--diff` pair. `docs/evidence/run-single-sample.json` and
        `run-per-coldkey.json` are `assay run -f json` bytes of the two
        adapters, written by `tools/gen_studio_samples.py` through the CLI and
        re-run by `make status-check`; the studio gained a tenth panel that is
        the comparison's own tail, and three tests read the pair as reports
        (shared conditions, the summary line, every row's two statuses). The
        site's CLI page lost a hand-typed "Nine". No version bump: `src/` did
        not move.

Previous scope, released 2026-12-04 20:24: the weight snapshot names its block.
        `WeightSnapshot.block`, carried through `fetch_weights`,
        `measure_fidelity`, the fidelity header and its JSON; the committed SN64
        read retaken at block 9,648,460 (sha256 `d557593a…`); a snapshot written
        before the field prints `not recorded in this snapshot` rather than 0,
        and a test refuses a committed read that does not name a block. Same
        commit: `stubs.fresh_import_state()`, so the studio's generator measures
        every transcript as a fresh process prints it and a stubbed `bittensor`
        cannot put SKIP rows in a recorded panel. Released as 0.9.50.

Previous scope, released 2026-12-04 19:12: the Audit Studio's four typed
        transcripts became generated files (`tools/gen_studio_samples.py` →
        `docs/evidence/studio-samples.json` and the site's copy, plus a recorded
        SN64 weight snapshot), guarded by `make status-check` and seven tests.
        Released as 0.9.49; the site's copy committed and pushed.

Previous scope, released 2026-12-04 18:55: the site's 0.9.48 half was on
        disk and in no commit — coverage read from one measurement, two typed
        transcripts derived from the committed CSV, `cli-catalog.tsx` deleted,
        `.note` wrapping its sha256. Verified (lint, build, 13 routes at 390,
        dark/light at 1440), committed to the site repo and pushed.

Previous scope, released 2026-12-04 18:35: site + reports — the site's coverage
        claims read one derived measurement (`site/lib/scan-coverage.ts` over the
        four committed scans), so it stops saying 130 while its own report says
        132 of 132; the two typed `assay history` transcripts are derived from
        the committed CSV instead (`site/lib/history-sample.ts`); the site counts
        chain reads the way STATUS does (634, not 474); `app/tools/cli/cli-catalog.tsx`
        — 377 lines nobody imported — is deleted; and `.note` in the structure
        report wraps its sha256, which was making the page scroll sideways on a
        phone. Released as 0.9.48.

Previous scope, released 2026-12-04 12:40: Track A — coverage gets its
        denominator. Every surface said "130 subnets"; the chain listed 131 on
        2026-12-03, so the store was one subnet short (SN86, unread) and no page
        could say so. The registry count now travels in the recorded observation,
        the CSV column, the report's Coverage, `history --record --full-network`,
        the scan payload, and — this iteration — the header of both `assay scan`
        exports, through one `coverage_phrase`. The recorder's schedule outside
        the repo moved to `--full-network`. Released as 0.9.47.

Previous scope, released 2026-12-04 09:10: Track B2, `assay run --diff
before.json`. A run records the conditions that produced its verdicts
(`"run": {"seed", "sigma"}` in the JSON), and the comparison refuses rather
than subtracts when the baseline was measured at another seed, sigma or chain
snapshot, or by a version that recorded neither. Rows land in exactly one of
fixed/broken/still short/held; a moved limit or a different mechanism is said
out loud. Same commit: the README's two dead `docs/SCENARIOS.md` links (the
library lives on the site) and its "twelve commands" caption for `assay list`,
which lists seven scenarios. 18 tests in `tests/test_diff.py`.

## Why a file and not a convention

A convention is what we had this morning, and it produced two writers on one
tree. A file is visible to both processes through `git status`, survives a
restart, and shows up in the diff if someone ignores it.

## What each worker may not do, ever

- Force-push, or rewrite history on `main`
- Delete another worker's uncommitted changes (`git checkout --`, `git reset --hard`)
- Change the PyPI package name or the CLI command name
- Publish anything on the project's behalf without the owner

## 2026-12-01

`docs/LOOP-PROMPT.md` is now the loop's instruction sheet — priority order,
non-negotiables, anti-stall. It replaced a prompt that had drifted into a status
log. Read it before taking the lock; it is what the loop is following.
