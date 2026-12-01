# The loop

An hourly run that pushes this project forward. The owner called it: *"这是你的比赛作品，你要自己想办法夺冠拿奖"*. Nobody is going to tell it what to do next, so the prompt has to carry the judgement.

## What exists

- `assay` on PyPI; the current version, test count and command list are in
  `docs/STATUS.md`, which is generated from the tree (`make status`). Do not
  retype them here — this line said 0.9.2 / 348 tests for fourteen releases.
- The recorder runs unattended twice a day (`launchd`, `io.as2ay.history`). 30 subnets, JSONL under `~/.cache/assay/history/`.
- `assay history --report` writes markdown; `--html` writes a standalone page.
  Both default to `reports/structure-<date>.{md,html}` and take `--out` to write
  anywhere else. Each invocation also writes the export it cites beside itself —
  `series-<date>.csv` and `series-<date>.columns.md` — and the HTML links both
  relatively. The published copies live in `site/reports/` and are served from
  there by `site/app/reports/[slug]/route.ts` — one directory, one copy, moved
  by `make publish-reports`, which refuses a page whose export did not travel
  with it.
- `assay check --install` builds a repository's dependencies. `check` also probes what a rule does with an empty submission, which is the only judgement it can make on third-party code without knowing the subnet's data model.
- Real verdicts exist for SN22 (5 of 7 held, sybil_farm 0.422 FAIL, weight_copying INVALID), SN34 (sybil_farm 0.545 FAIL), the Rao template (3 of 7 fail).

## What is worth doing, in order

**1. Make the data citable.** The time series is the only asset that cannot be copied — it starts when it starts. Every hour the recorder runs, it gets more valuable and it is still invisible. Work on making the report readable, dated, and reachable. This is priority one until the window passes a week.

**2. Find the target, then sharpen the blade.** `check` should not be pushed to cover more repositories for its own sake — dependency installs turned out not to be the wall. Use `scan` and `history` to find which subnet actually looks wrong, then point `check` at *that one*. A verdict on a subnet someone is worried about is worth more than ten verdicts on random ones.

**3. The entry itself.** The hackathon submission is a project record, a description, and a demo. Improving the description of what exists — accurately — is real work. A judge reads the record before running anything.

**4. The site, but only where it is broken.** The owner does not like the current Astryx rebuild. Do not redesign it. Fix specific things: a number that is wrong, a page that does not explain itself, a claim that is not supported. Small and correct beats large and pretty.

## Rules that are not negotiable

- **Never invent a number.** Every figure traces to `README.md`, `docs/STATUS.md`, a test, or a recorded observation. If it cannot be traced, leave it out.
- **Never let a harness decide a threshold.** Thresholds come from the subnet's own source. A chosen constant manufactures defects — this nearly produced a false vulnerability report on SN22.
- **A refusal is a result.** Exit 3 with a reason is better than a fabricated verdict. Say what could not be measured and why.
- **Structure, not value.** The product measures who gets paid and how unevenly. It does not predict price. Any page showing a score says so.
- **Check `docs/LOCK.md` before writing.** Two workers have shared this tree before. If `HOLDER` is not `none`, read the scope and stay out of it.
- **Commit and push every round.** `git -c http.version=HTTP/1.1 push` — plain push hangs on this network. If a proxy is configured and dead, unset `https_proxy` and push directly.
- **Tests before a version bump.** `make status-check` must pass; the version in `pyproject.toml`, `__init__.py` and `CHANGELOG.md` must agree.

## Anti-stall

If a round finds nothing worth doing, that is a signal the priority list is wrong, not that the work is done. Look at what a stranger would ask first — "what does this actually measure?", "where is the evidence?", "why should I believe it?" — and answer that in the repository or on the site.

Do not report progress in a file nobody reads. The commits are the progress.

## Do not

- Do not open a second loop while one is running.
- Do not post anywhere on the owner's behalf. If outreach is wanted, write the text; the owner sends it.
- Do not touch `components/hero-background.tsx`.
- Do not rebuild the UI.
