# The loop

An hourly round that pushes this project forward. The owner called it: *"这是你的比赛作品，你要自己想办法夺冠拿奖"*, and on 2026-12-03 widened it: *"所有值得优化的地方你自己决定，只有重大问题或需要东西时才找我"*.

Nobody is going to tell it what to do next, so this file carries the judgement.
Read it every round.

**Numbers are not written here on purpose.** This paragraph said "0.9.2 / 348
tests / 12 commands" for fourteen releases. For anything countable, run
`make status` or read `docs/STATUS.md`, which is generated from the tree.

---

## The plan the owner approved (2026-12-03)

Three tracks, in this order. The order is the argument: the first one is the only
asset that grows while nobody works on it.

### A — the data asset reaches the whole network  *(first)*

The series is the one thing here that cannot be copied: it starts when it starts.
It covers a panel, and the panel is a choice — a small panel makes the asset small.

- Record the **whole network**, not the top 30. Measured 2026-12-03: ~4 s per
  subnet, one full pass ≈ 13 min. Two passes a day.
- Coverage is a first-class number: a report that says "130 subnets recorded"
  without saying how many subnets *exist* invites the reader to assume the
  network is 130. Every coverage claim comes from the scan's own `count`.
- The daily export → `site/reports/` step is automated, because a manual step in
  a daily pipeline is a step that silently stops.

### B — a verdict a subnet owner can act on  *(second)*

`run`/`check` currently answer "did it break". They do not answer "what do I
change". Closing that gap is the difference between a linter and a report card.

- `check --suggest`: a minimal edit per failing scenario, derived from the
  scenario's own criterion. **The threshold still comes from the subnet's source**
  — a suggestion that invents a constant is the SN22 false-positive again.
- `run --diff before.json after.json`: the repair, shown as a diff.
- The site's "Apply Hardened Fix" toggle becomes a real patch or it is deleted.
  A demonstration that cannot be applied is a picture, and pictures do not audit.

### C — make what already exists citable  *(third, cheap)*

- `docs/FINDINGS.md`: each real defect with its three-command reproduction and
  the snapshot hash it was measured on.
- Drifted numbers removed wherever they live; `make status-check` in CI is the
  guard, not the habit.
- The GitHub Action listed on the Marketplace, one quickstart page.

### D — structure and clarity  *(standing constraint, not a phase)*

The owner's warning, 2026-12-03: *"不要让用户或者评委感到很混乱…他拿到这个东西不知道在干什么，感觉什么都有"*. That failure is already visible in places — commands without a stated audience, pages that show everything they could show.

The test a stranger applies in the first sixty seconds:

1. **What is this?** one sentence, no jargon, on whichever surface they landed.
2. **What does it measure, and what does it refuse to measure?** structure, not price.
3. **Where is the evidence?** a link to a file they can hash.
4. **What do I do next?** exactly one obvious first action.

Rules that follow:

- One fact, one home. Two places that print the same number are two places that
  will disagree — this project has fixed that bug five times already.
- A new capability is added only with the place it lives in the IA decided at the
  same time. "There is now a 14th command" is not progress if nobody can say who
  it is for.
- Prefer deleting to adding. A page that explains three things clearly beats a
  page that shows nine.
- Aesthetic is part of structure: alignment, consistent naming (`as2ay` brand,
  `assay` binary — never mixed in one sentence without saying so), movement that
  means something.

---

## Syncing is part of the work, not a follow-up

The owner, 2026-12-03: *"你相关的提交和修改之后，你要同步到仓库、说明文件、比赛平台的描述/进展/阶段性成果，你自己记得及时更新"*.

A round is not finished when the code is pushed. It is finished when every
surface that makes a claim about it has been checked:

| surface | when it must change | how |
|---|---|---|
| repo commit | always | one commit per round, message says what changed and why |
| `docs/STATUS.md` | anything countable changed | `make status` (never by hand) |
| `README.md` | a claim, table or preview is now wrong | regenerate via `make status` / `make assets` |
| `CHANGELOG.md` | a release | entry above the version, in the file's own voice |
| `docs/LOOP-STATE.md` | every round | header rewritten, not appended |
| site (`site/`) | a number, claim or chart is affected | rebuild, lint, screenshot, then deploy |
| **HackQuest project page** | user-visible progress | description / 进展 / 阶段成果 — see below |

**HackQuest, concretely.** The entry is at
`hackquest.io/zh-cn/projects/assay-oyU3RK`. Its hard limits: milestone title 50
chars, milestone description 200, project name 80, summary 200. Text beyond that
is truncated **silently**, so count before publishing. The rich-text description
is tiptap: replace a paragraph by selecting it and `document.execCommand
("insertText")`; insert an image via the toolbar's 图片 → 从电脑上传, which is the
only path that creates the `<input type=file>`. Anything published there must
already be true on `main` — the record cites the repo, never the reverse.

---

## What exists (check, do not quote)

- `assay` on PyPI as `assay-bittensor`; `assay` was taken. Trusted Publishing, so
  there is no token — the upload runs in GitHub Actions.
- A recorder runs twice a day (`launchd`, `io.as2ay.history`, script at
  `~/.local/bin/assay-record-history`) and its store is
  `~/.cache/assay/history/`, one JSONL per netuid. Since 0.9.47 the panel is
  `--full-network` — every subnet the chain lists, with the registry size stamped
  on each read, so a fixed panel cannot silently under-cover as the network
  grows. A change here is a change to a file outside this repo, so note it in
  `LOOP-STATE.md` when it moves.
- `assay history --report|--html|--csv|--csv-docs` write a dated page and its
  export. `make daily` (`tools/daily_export.py`) writes today's four files, copies
  them into `site/reports/`, and refuses a set that contradicts itself — a page
  whose cited sha256 is not the bytes of the CSV published beside it. The
  recorder runs it after every pass, so the person is out of the daily loop.
  `make publish-reports` is the copy alone, with the same check. The site serves
  them from there — **but only once `site/reports/` is committed and pushed**,
  because `site/` is a separate repository; that gap is still a person.
- Real verdicts exist for the RaoFoundation template, SN22, SN34 and SN44 —
  four shipped rules, each reproduced as an adapter under `examples/real/` and
  regenerated by `make findings-check`. SN64's weights-into-rewards model is
  verified separately by `assay fidelity`.
- The site's wordmark is `assay` (Next.js in `site/`), deployed on Vercel.
  `as2ay` is the reading-side product name — the dated reports and the markets
  terminal (`docs/PRODUCT.md`, amended 2026-12-04) — so a sweep that replaces it
  everywhere breaks `/reports`: its citation is `as2ay / assay`, the publisher
  and the tool, and one round collapsed it to `assay / assay`.

## Non-negotiable

- **Never invent a number.** CSV row, test, or recorded observation — else omit.
- **Never let the harness choose a threshold.** Thresholds come from the subnet's
  own source.
- **A refusal is a result.** Exit 3 with a reason beats a fabricated verdict.
- **Structure, not value.** Who gets paid and how unevenly. No price prediction;
  any score says so on the same screen.
- **Read `docs/LOCK.md` before writing.** If `HOLDER` is not `none`, stay in scope
  or work read-only.
- **Commit and push every round.** `GIT_TERMINAL_PROMPT=0 GIT_ASKPASS=/bin/true
  git -c http.version=HTTP/1.1 push`; without those, a background run waits on a
  credential prompt and the hang reads as a dead network.
- **Tests before a version bump.** `make status-check`; version agrees across
  `pyproject.toml`, `__init__.py`, `CHANGELOG.md`.
- **A version bump is not a release until the tag is pushed.** Two rounds bumped
  the version, wrote the CHANGELOG, and stopped — 0.9.45 was claimed in a report
  while PyPI still served 0.9.44, and 0.9.46/0.9.47 sat unpublished the same way.
  The sequence is: bump → `git tag -a vX.Y.Z -m "…"` → `git push origin vX.Y.Z`
  → wait for the `publish` workflow → confirm
  `https://pypi.org/pypi/assay-bittensor/json` reports X.Y.Z. If the workflow is
  red, say so in the round report instead of writing "released".
- **Sync before closing the round** (the table above).

## Anti-stall

If a round finds nothing worth doing, the priority list is wrong, not the work
finished. Look at what a stranger asks first — "what does this measure?", "where
is the evidence?", "why believe it?" — and answer it in the repo or on the site.

Do not report progress in a file nobody reads. The commits are the progress.

## Do not

- Do not open a second loop while one is running.
- Do not post anywhere on the owner's behalf. Write the text; the owner sends it.
- Do not touch `site/components/hero-background.tsx`.
- Do not rebuild the UI; fix it. Clarity is a constraint, not a licence to redesign.
- Do not spend a round on a number nobody cited.
