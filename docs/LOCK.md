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
SINCE:  2026-12-02 00:48
SCOPE:  — (released: 0.9.23, README's "Status, stated plainly" table is spliced
        from the tree instead of typed; it had read v0.7.8 / 267 tests for 25
        releases, in the same file whose badge carried the right count)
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
