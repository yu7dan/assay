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
SINCE:  2026-12-04 08:05
SCOPE:  — (released: the studio's sandbox is drawn from the runs.
        `site/components/audit-studio.tsx` lost its hand-typed measurement
        columns, its fabricated patch panes, its "Apply Hardened Fix" toggle and
        the 35-number hardened column behind it; every label, bar, limit,
        PASS/FAIL tone and suggested edit now comes from
        `site/lib/findings.json`, which `tools/gen_findings.py` emits from
        `assay run -f json --suggest`. The payload gained `label`, `netuid`,
        `value`, `threshold`, `suggestion`; 6 tests in `tests/test_findings.py`
        hold the second surface to the first. Also released: the dark-mode
        studio headline, which the @astryxdesign base sheet had painted
        #111318 on #0b0d11, and the markdown backticks in the narrative prose.)
```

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
