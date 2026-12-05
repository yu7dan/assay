# Loop state

This file is the project's working memory across loop iterations. Every
iteration reads it first and updates it last. If a claim here is stale, the next
iteration will act on a lie, so it is corrected immediately rather than appended
to.
Last updated: 2026-12-05 05:20. **The Python range the site advertises is the
one the CI matrix runs — on every surface that prints it.**

The installation table said `3.10 – 3.14`. No job has ever run 3.14; the compat
matrix stops at 3.13. Meanwhile the site's home page, its docs index, the audit
studio, the command panel, the README, the status checklist and the submission
record all said `3.10–3.13`. Eight hand-typed copies of one matrix fact, and the
one nothing was checking was wrong. That was found by reading the built site,
not by a red test: no check compared a page to the matrix.

`tools/gen_status.py` already read the matrix for the status table. It now
exposes `ci_versions()`, `python_range()` (still `None` when the matrix cannot be
read) and `python_span()`, which raises rather than let a marker print `Python ,
CI on every one`. The README's shields badge is drawn from the same list instead
of being typed beside a generated test count; the README's test row and STATUS's
checklist quote `<!-- gen:python -->`; and `gen_site_facts.py` writes the range
into `site/lib/facts.json` as `python`, where five site strings read
`FACT_PYTHON`. Two tests hold the other end: the site is swept for a typed range
and fails on sight, and an unreadable matrix fails the page that quotes it.

Same round, found while reading the deployed site: `/reports`' block-pinned
citation printed `assay / assay (2026-12-04)`. The 12-04 wordmark sweep replaced
every `as2ay` with `assay` and collapsed the pair — the dated reports publish
under the reading-side name and `assay` is the tool that wrote them
(`docs/PRODUCT.md`, amended 2026-12-04). Restored to `as2ay / assay` with the
reason in the code, so the next sweep does not read it as a typo.

`docs/LOOP-PROMPT.md` lost three stale sentences it had been carrying: the panel
is `--full-network` since 0.9.47 (not `--top 130`), real verdicts exist for four
shipped rules (template, SN22, SN34, SN44 — SN64's reward model is verified
separately), and the site's wordmark is `assay` while `as2ay` names the reading
side.

Verified: 743 tests in a fresh clone pair of both mains (`pytest`, 126.85s) and
`make status-check` clean there — the pair a stranger gets, not this machine's
branch checkouts. Site: lint 0 errors (9 pre-existing warnings), production
build, no horizontal overflow at 390 on `/`, `/docs/installation`, `/reports`,
`/tools/check` and `/tools/cli`, dark and light at 1440 on `/reports`. Read back
off the deployed pages through a real browser: `Python 3.10–3.13` on
`/docs/installation` (was `3.10 – 3.14`) and `as2ay / assay (2026-12-04)` in the
`/reports` citation. Commits: `43820d3` (assay), site `866a4a2` + `04e39dc`,
pushed to both mains. No version bump: nothing under `src/` moved.

HackQuest: the description's `Current state.` sentence said `At the time of
submission: 13 commands, 740 tests … 132 of 132`. All four figures are 12-04/05
facts — on 29-11 the package was 0.6.0 with 11 commands, and the suite measured
188 at 07:06 and 253 at 19:38 that day. It now reads `As of 2026-12-05: 13
commands, 743 tests on Python 3.10–3.13, and 132 of 132 …`, and the milestone's
`190 → 740 tests` is `190 → 743 tests`. Replaced inside the tiptap editors with
`document.execCommand("insertText")` over a range covering only the words and
digits, then read back off the public page: no `740` left.

Known, not fixed:

- This machine's two checkouts are the assistant's branches
  (`chore/guard-the-generators`, `chore/facts-from-generator`), so running
  `make status-check` or `pytest` in `../assay` right now reports the sibling
  `site/` as stale — correctly, because that checkout is not on main. Verified
  green in the clean pair above. Pulling both branches to main clears it.
- The assistant's site branch moves `site/lib/facts.json` from 743 to 744 tests
  (their assay branch adds one test) and is scheduled as a PR. 743 is what main
  collects today; 744 will be true when that test lands.
- `AGENTS.md` at the workspace root (not in either repo) still says "Brand name
  is `as2ay`; technical CLI/PyPI/repo identifier stays `assay`", which
  `docs/PRODUCT.md`'s 2026-12-04 amendment supersedes: the reader-facing wordmark
  is `assay`, `as2ay` names the reading-side product. The line to replace it
  with: "Reader-facing wordmark is `assay`; `as2ay` names the reading-side
  product (dated reports, markets terminal) — see assay/docs/PRODUCT.md."
- The site's board says `Live Board 130` while the hero pill says `132 subnets
  read`: 130 is how many the health pass profiled, 132 is what the scan read.
  The board carries no denominator and the two subnets it could not profile are
  not named anywhere on the page. That is the coverage-denominator defect Track A
  fixed in the CSV, still standing on the site. Next round's first item.
- The 390 table swipe is not the defect the last header called it. The diff
  table's six cells are ~43 characters at 7.7px = ~331px against a 316px box, so
  a grid can only fit them by re-interpreting the command's own two-field
  `before`/`after` columns — which is what `lib/transcript.ts` refuses to do,
  because a number under the wrong heading is the misread it exists for. The
  caret and fade make the swipe legible. Dropped from the list unless a table
  gets narrower.
- `assay report`'s markdown rows still wrap at 390: its criterion cell is a
  sentence (~50 characters), so the block is prose by design.
- The box-drawing rule lines stay wider than the card (U+2500 falls back to
  12.2px where the digits are 7.7px), so a rule inside a table scrolls with it
  and a standalone rule has its own scroll box.
- The 12-02 and 12-03 structure pages still scroll at 390 by design — dated
  artifacts, and re-rendering one now would put today's window under another
  day's name.
- `fetch_weights` returns a cache entry written before 0.9.50 with no block for
  up to three hours after an upgrade; the renderer says `not recorded` rather
  than guessing.
- The site's cross-section is generated from `assay/data/`, but publishing it
  still needs `site/` committed and pushed; the recorder writes the snapshots
  outside both repositories, so the commit is still a person.
- The hero card still selects four netuids by hand (19, 51, 82, 4); every figure
  on them is derived, the selection is an editorial choice.
- `docs/MARKETPLACE.md` says the GitHub Release list stops at `v0.9.27` and that
  a listing attaches to a release. Nothing in this repo can create either; it
  needs the owner, and until then Track C's last item is materials, not a
  listing.
- HackQuest's milestone says `Since then: 0.9.23 → 0.9.51, and 190 → 743 tests`.
  The 190 is the suite at the 29-11 submission (plausible: 188 at 07:06, 253 at
  19:38); `0.9.23 → 0.9.51` is a range from an earlier milestone, not from
  submission — 0.9.23 already collected 493. Left as written, noted here.

Next round, in this order: the board's `130` gets its denominator and the two
unprofiled subnets are named (the same fix Track A made to the CSV, on the
surface a judge actually counts); then the site's docs prose for numbers no
marker reaches; then the Marketplace listing once the owner creates the release
and the listing.

Previous header (2026-12-05 03:55 — the drift guard runs in CI. `make
status-check` was never wired into the workflow, and the README's evidence pages
were typing `129 passing` at 731 collected; `tools/gen_status.py` renders one
table of pages for `--check` and for the write path, the `verify` job runs it,
and `site/lib/facts.json` is written by `tools/gen_site_facts.py` instead of a
script a person ran. 740 tests, no version bump.)

Previous header (2026-12-04 21:45 — `run --diff` gets a committed pair to
compare. `docs/evidence/run-single-sample.json` and `run-per-coldkey.json` are
the two adapters' `-f json` bytes, written by `tools/gen_studio_samples.py`
through the CLI and re-run by `make status-check`; the studio gained a tenth panel
that is the comparison's own tail, and three tests read the pair as reports. The
site's CLI page lost a hand-typed "Nine". 706 tests, no version bump because
`src/` did not move. Its own next step was `assay health --snapshot`, which the
round after it committed.)

Previous header (2026-12-04 20:20 — the one committed chain read names its
block. `WeightSnapshot.block` travels through `fetch_weights`,
`measure_fidelity`, the fidelity header and its JSON; the SN64 read was retaken
at block 9,648,460 (sha256 `d557593a…`) rather than back-filled, because a block
nobody read at the time is an invented number, and a snapshot without the field
prints `not recorded in this snapshot` where a zero would print genesis. Same
commit: `stubs.fresh_import_state()`, so every studio panel measures what a fresh
process prints and a stubbed `bittensor` cannot put SKIP rows in a recorded one;
and `docs/subnets.md`'s `make fidelity` line, which described a 17-subnet sweep
the target does not run. 703 tests; v0.9.50 tagged, pushed, published and read
back off PyPI. The HackQuest milestone was drafted, not published, and its text
is preserved in `git log` — no surface reachable from this machine adds one.)

Previous header (2026-12-04 19:12 — the studio's four typed transcripts became
generated files. `fidelity`, `conformance`, `init` and `report` were typed into
`site/components/audit-studio.tsx` and two had drifted: the `report` card drew
four rows and a `…` where the command prints seven verdicts, and `fidelity` drew
a three-line summary no version has ever printed. `tools/gen_studio_samples.py`
now runs each command in process and writes the stdout, the exit code and the cut
line to `docs/evidence/studio-samples.json` and to `site/lib/studio-samples.json`,
one function writing both; `make status-check` fails when either goes stale.
`fidelity` was given an input — the SN64 read above — so the panel is
reproducible with no chain access, a smaller claim than the 17-subnet sweep it
was paraphrasing and a checkable one. Found on the way: both cards mislabelled
their exit code (`0 ok` where the command exits 1), and a comment in
`site/lib/subnet-series.ts` quoted a read count that the next pass moved. Not
fixed and carried into this round: the snapshot had no block, and `conformance`
was vulnerable to a stubbed `bittensor` in the same process.)
Previous header (2026-12-04 18:55 — **the header described work on disk and in
no commit, and this round made that impossible to repeat for the site half:
`site/` held thirty-four changed files at 10:31Z, from a round whose record said
it had shipped them.** The work itself was sound — 693 tests, `status-check`
clean, coverage on every page read from one derived measurement
(`site/lib/scan-coverage.ts`), the supply KPI renamed from "whole-network daily
scans" to "daily network scans" because three of the four passes had read a
panel, and `network_total_tao ?? 200.65` gone: `totalTao` is `number | null` and
both places that render it print `—`. v0.9.48 was released (tag pushed, PyPI
serving it) before that site half was committed; it is committed now as
`02b16d2`, and the lesson this round adds is that a release is not a round
finished — the second repository is part of the same change.)

Previous header (2026-12-04 18:05 — **the site said 130 in about twenty places
while the report it publishes said 132 of 132.** Written as that round's record
before its work was committed; kept as it stood, because what it got right about
the work is still right and what it got wrong about the state is the lesson at the
top of this file.)

`site/lib/scan-coverage.ts` is now the one measurement coverage is read from:
`NETWORK_SCANS` (four committed passes) → `LATEST_SCAN`, `LATEST_COVERAGE`,
`LATEST_SCAN_HEAD`. `coveragePhrase` is `src/assay/scan.py`'s function word for
word — a ratio when the payload carries the registry size it was drawn from, a
bare count when it does not — copied deliberately and short, because two
implementations of one sentence is one more than this project wants. The
numerator is the rows, not the file's `count`, so a header and body that
disagreed would report what the file contains. Surfaces that moved: the supply
page (h1 without the parenthetical, KPI, lede, scan strip, transcript), the home
page (`coverage`, and `narrow`/`zero`/share of emission now counted from its own
rows — 75 of 130, 45, 41.8%, all three untrue as typed), the roadmap
(`coverage`, plus `logoCount` from `lib/data/subnet-logos.json` — 119 repos and
119 logos are different facts that happened to share a number, and an unused
`totalTao` is gone), the subnet detail and stake widget (`rankTotal`, passed in
with the rank), and the nav, palette, footer, docs shell and layout metadata,
which stopped printing a network size at all. "Supply 130 Research" is "Supply
Research" everywhere. The next pass moves all of it without an edit.

Two transcripts were typed and both had drifted: the supply page said "6
observations · 127 paid miners" over an export holding 9 reads and 134, the
studio said 10 where the export holds 9. `lib/history-sample.ts` derives the
`assay history --netuid N` block from the committed CSV — block range, read
labels, and the paid/top-1/Gini* pair — and the two Δ columns are left out on
purpose: the CLI computes them from unrounded readings, so a Δ recomputed here
would print `-4.5 pts` beside the command's `-4.6`, and "supply base widening"
is a classification with its own two bands. `lib/studio-samples.ts` is the
server half of the studio's two samples (three pages render it; one function
feeds all three), and `CMDS` became `buildCmds(samples)` so the scan sample is
the newest payload's own first four lines piped through `head -4` rather than a
header someone typed before the pass that produced it existed.

`app/tools/cli/cli-catalog.tsx` is deleted — 377 lines, nine typed transcripts,
exported and never imported by any page. The 04:55 header claimed the file "no
longer exists"; it did, and nothing rendered it.

The site counted **474** chain reads where `docs/STATUS.md` counted **634**, from
the same CSV. `lib/subnet-series.ts` de-duplicated on `netuid + block`, and the
recorder sometimes reads a block the chain had already produced: two passes, one
key, one read lost. The key is `netuid + observed_at` — the read is identified by
when it was taken, the block is what it saw — and both surfaces now say 634, with
`130 with 3+ reads to trend` matching the status page's 130. Netuid 28's
transcript ends at `12/04 02:48Z` rather than `12/03 22:16Z` as a result.

Found on the way: `/reports/structure-<date>` was wider than a phone because the
citation note carries the export's 64-character sha256 as one unbreakable token
— 538px of content in a 354px column, 556px of document at a 390px viewport, on
every structure page since the hash was added. The table had its scroll wrapper
all along, which is why three rounds of probing blamed nothing. `.note` now has
`overflow-wrap: anywhere` (0.9.48, with a test), and `make daily` republished
today's pair: same CSV, same `sha256 9fe1918…`, 634 rows. The 12-02 and 12-03
pages still scroll — they are dated artifacts computed from the store as it stood
then, and re-rendering one now would put today's window under yesterday's date.

692 → 693 tests, all passing; `make status-check` clean. Synced this round:
`docs/STATUS.md` and the README via `make status`, `CHANGELOG.md` for 0.9.48,
`site/lib/facts.json` via `node scripts/sync-facts.mjs` (0.9.48 · 693 · 13),
`site/reports/` via `make daily`, the site through `npm run lint` and `npm run
build` with dark/light screenshots at 1440 and `check-mobile.mjs` at 390 on ten
routes — all 390 of 390 except the two frozen report pages above.

Known, not fixed:

- `app/page.tsx` defaults `network_total_tao` to `200.65` when the field is
  missing — an invented number in the one place nobody looks. A missing total
  should render `—`, which needs a nullable prop and two call sites.
- The studio's `fidelity`, `conformance`, `init` and `report` samples are still
  typed. `run --suggest`, `list`, `scan`, `health` and `history` now come from a
  file; the other four have no recorded run in the repo to come from.
- `--diff` still has no committed before/after pair, and `assay check` has no
  recorded transcript anywhere.
- The HackQuest page is now two releases stale (it says v0.9.44 and 0.9.47 in
  different places, and its scan paragraph still contradicts itself: "of the 130,
  67 have a usable sample" against "65 with a usable sample"). No logged-in
  browser session on this machine, so it is still text ready to paste, not a
  published edit. This round's milestone, both true on `main` and counted:

  1. **title** — "The site now reads its coverage from a file" (45) ·
     **description** — "Every page derives its subnet count from the newest
     committed scan: 132 of 132. Two typed command transcripts (127 paid miners,
     6 observations) are replaced by the export's own numbers." (180)

Previous header (2026-12-04 12:50 — **"130 subnets" was a panel size standing in
the network.** Track A's first obligation is coverage as a first-class number, and
this project has been printing the numerator alone since the panel was set. The
chain listed 131 on 2026-12-03 — `site/lib/data/scan-2026-12-03.json` counts 131 —
so the store was one subnet short (SN86, OnSale, 8 neurons) and no surface could
say so; today it is two short (SN86 and SN131 Unidroid), because `--top 130` is a
number and the network is not. The previous iteration wrote this change and did
not commit it; this one verified it, carried it into the two renderers that were
still printing a bare count, and shipped it as 0.9.47.)

`--record` now takes the registry in the same `subnets.all()` read that ranks the
panel, and stamps its size on every observation of the pass (`network_subnets`,
the 14th CSV column). Coverage is printed as a ratio or not at all: `132 of 132`,
`130 of 131 — 1 subnet not read in it`, or `130 subnets recorded` beside a
sentence that says the panel is **not** claimed to be the network. A denominator
the tool did not measure is a number it does not print — 0 means "not recorded",
never "zero subnets". `assay history --record --full-network` records every
registered subnet, so the panel grows with the network instead of falling behind
it; `--top N` still takes the N largest and the two are refused together. The
same flag on `scan`, whose payload now carries `registered`: the daily fleet scan
ran `--top 131` with a `--min-neurons 8` floor and printed "131 of 131" over a
chain that listed 132, which is this defect one filter further in.

The first full-network pass, 2026-12-04, read 132 subnets where the previous rule
had read 130: SN86 had never been recorded, and SN131 (Unidroid) had registered
without being noticed. `data/scan-2026-12-04.json` is now `count 132, registered
132, unread null`. That is the round's evidence and it is in the repo.

Two sentences went with it, both instances of the same defect — a page guessing
the command that produced it. The report explained the panel as "`assay history
--record --top {panel_size}`", derived from the panel's own size, so any change of
flag left the sentence describing a schedule nobody ran; `gen_status` had already
been fixed for this and then inferred `--top {size}` from the CSV, so both now
state the rule and the two counts. The "panel window" line called itself what the
table below was computed from, which stopped being true as soon as a pass read a
wider panel than the one before; it now says what it is, and both pages stop
saying "1 full passes". The panel-window collapse that a growing panel causes
(one full pass after every registration) is real and is *deliberately* left
alone: the alternative rule — a pass that was the widest of its time — reads
better and claims more than the store knows, since those 130-read passes ran on a
chain that already listed 131. A page may say "one pass of the 132 the chain
lists today"; it may not say five passes of the network.

26 tests in `tests/test_coverage.py` — 29 now, the round added the two scan
renderers and the CLI wiring between them — from the registry to the JSONL line,
the CSV column, the coverage sentence on both report renderers, the header of
both `assay scan` exports, and the status page. Both refusals are pinned
(`--full-network` with `--top`, and an unrecorded denominator: a scan handed its
own netuids says "132 subnets" and never "132 of 0"). The scan renderers were
the last surface printing a numerator alone — `coverage_phrase` in `scan.py` is
the one function the table, the markdown and the count fallback all use, so the
ratio and its refusal cannot drift apart.

Publishing the 12-04 report then exposed two defects inside the page a judge
would read first, both fixed on the same commit. The Coverage bullet said the
panel was "the whole network as the chain reported it" and the paragraph under
it said the same thing again in other words — one fact, one home: the bullet is
the ratio, the paragraph concludes. And the HTML page printed "**1** full
recording **passes** of 132 subnets": the markdown renderer had a `_passes()`
helper for exactly this and the HTML renderer had its own sentence without one.
Both now say "1 full pass</b> of 132 subnets" and a test renders a one-pass panel
through both, because the two renderers are two spellings of one number.

Found and not fixed: `/reports/<slug>` overflows a phone viewport — 556px of
document on a 390px screen, 543 on the 12-03 page, so it predates this round.
The wide table does sit in an `overflow-x: auto` wrapper, so the table scrolls;
something else is 166px wider than the screen and the probe did not name it.
That is a site round, not a tail of this one.

This round's synced surfaces: `docs/STATUS.md` and the README via `make status`,
`site/lib/findings.json` via `make findings`, the report pair and the site's
`reports/` via `make daily`, the README's network preview rebuilt from today's
scan (132 of 132, median 28.5), `CHANGELOG.md` for 0.9.47, `docs/subnets.md`
whose recorder sentence still said `--top 30`, and the site's CLI catalogue whose
`history` flags listed `--top 30` and a `--export` that does not exist. The two
recorder scripts outside the repo (`~/.local/bin/assay-record-history`,
`assay-record-fleet`) now run `--full-network` — a change outside this repository,
noted here because the schedule is what makes the asset.

Known, not fixed, and each wants a round of its own:

- **The site still says 130 in about twenty places**, on pages that cite scans
  which said 130 at the time and are re-read by a judge today:
  `app/subnets/supply/page.tsx` (metadata title "State of Bittensor Miner Supply
  (130/130)", a transcript "130 / 130 subnets read" beside its own "96/130/131
  read" line), `components/home-interactive.tsx` ("130 / 130 live", "75 of 130
  subnets pay ≤ 5 miners"), `app/subnets/board.tsx`, the detail canvas's
  "Rank #N of 130", `command-palette`, `layout.tsx` metadata. The docs/reports
  now say 132 of 132, so the site and its own reports disagree. The fix is one
  derived number (`site/lib/scan-coverage.ts`: newest scan's `registered` and
  `count`) consumed everywhere, not twenty edits — and it is a site round, not
  a tail of this one.
- The HackQuest description still contradicts itself about the scan ("of the 130,
  67 have a usable sample" vs "65 with a usable sample") and says v0.9.44; the
  0.9.47 text below is now one release stale as well. No browser tooling on this
  machine (`ego`, `herdr` absent), so there is still no logged-in session. This
  round's milestone is written to be pasted, both true on `main` and counted:

  1. **title** — "Every coverage claim now carries its denominator" (48) ·
     **description** — "The report prints \"132 of 132 subnets the chain listed\"
     instead of \"130 subnets\". The registry size is stamped on every pass, and
     a pass that measured no denominator says so." (174)
- `/reports/structure-2026-12-04` scrolls horizontally at 390px (556px of
  document). Pre-existing on 12-03 (543px), so not this round's; the table's own
  wrapper scrolls, so the wide element is elsewhere and unnamed.
- `--diff` has no committed before/after pair; the CLI playground's chain
  transcripts are still typed into the component rather than derived from
  `site/lib/data/`; `assay check` still has no recorded transcript anywhere.
- The `scan` markdown export is still produced by hand nowhere: the site's scan
  pages read the JSON payload, and the markdown header now has a denominator no
  committed artifact exercises. Not a defect — a transcript that nobody cites —
  but the first `assay scan -f markdown` worth publishing should be recorded
  beside its JSON.

Previous header (2026-12-04 07:55 — **the studio drew numbers no run had
produced.** `site/components/audit-studio.tsx` — the first panel on /tools/check,
/cli and /ci — carried five mechanisms × seven scenarios × two states of
hand-typed measurements, and only the handful moved last round were true: SN44's
`stale_replay` read 1.208 against the 6.040 its own finding recorded,
`collusion_ring` 0.41 against 0.000, `sybil_farm` 0.29 against 0.003,
`noise_flood` 0.012 against 0.000, SN22's four rows invented outright, and a
green "Apply Hardened Fix" column of 35 numbers that no mechanism in this
repository has ever printed. Behind it sat a diff pane with a `-`/`+` patch and
a file path (`scorevision/validator/reward.py`) nobody had checked, and a
reference mechanism invoked as `examples/hardened_harmonic.py`, which does not
exist. The panel is now the runs: `tools/gen_findings.py` gained `label`,
`netuid`, and per verdict `value`, `threshold` and `suggestion`, and the sandbox
draws its rail labels, exit pills, bar widths, PASS/FAIL tone, the failing
sentence and the "smallest edit each failure implies" block from
`site/lib/findings.json`. The patch pane, the two 35-number columns, the toggle
that applied them and the `.fix-switch`/`.diff-*`/`.ide-code-pane` CSS are
deleted rather than filled in — a demonstration that cannot be applied is a
picture, and pictures do not audit. The CI tab's PR-comment preview and the CLI
tab's `assay run --suggest` transcript come from the same file, so a number that
moves in a run moves in all three places at once. Six tests in
`tests/test_findings.py` hold the second surface to the first: the committed JSON
is the payload the runs produce, `measured` reformats `value`, `threshold` is the
limit the criterion names, every FAIL carries an edit and every other verdict
carries none, and the rail's `SN44` label matches its netuid and its source.
Two defects were fixed on the way and both were visible in a screenshot: the
studio headline rendered `#111318` on `#0b0d11` in dark mode, because the
`@astryxdesign` base sheet colours `h1` from a token that does not follow
`html[data-theme]`, and the narrative paragraphs showed literal backticks and
asterisks because the generator had written them for a markdown page. The prose
is now one spelling that survives both surfaces.

Known, not fixed, and each wants a round of its own:

- The HackQuest description still contradicts itself about the scan: one
  paragraph says "of the 130, 67 have a usable sample — median 20 earning
  miners", a later one says "65 with a usable sample; median 24 paid miners per
  subnet". Two snapshots typed a day apart, disagreeing on a public page, and it
  also still says v0.9.44 in two places while the repo is 0.9.46. One edit should
  do all three, computed from the newest `site/lib/data/` scan and stated once.
  Not attempted this round either: no browser tooling on this machine (`ego`,
  `ego-lite`, `herdr` all absent), so there is still no logged-in session to
  edit the page with — the text below is ready for whoever has one.

  进展, newest first, both true on `main` and both citing only committed
  artifacts; title ≤ 50 characters, description ≤ 200 (counted, not estimated):

  1. **title** — "`--diff`: what the edit changed, measured" (39) ·
     **description** — "`assay run --diff before.json` re-runs the mechanism and
     shows each verdict before and after. A baseline from another seed, sigma or
     snapshot is refused, not subtracted." (167)
  2. **title** — "Audit Studio: every number is now a recorded run" (48) ·
     **description** — "The sandbox's hand-typed columns and patch toggle are
     deleted. Bars, limits and suggested edits now come from findings.json;
     SN44's replay reads 6.040, as the run does." (168)

  > 0.9.45 changes one published number: SN44's `weight_copying` reads **0.820**,
  > not 0.635 (the criterion was always per copy; the verdict averaged the two
  > copiers). Ranked harmonic reads 0.837, not 0.750. Everything else on
  > [the findings page](https://assay-bittensor.vercel.app/docs/evidence/findings)
  > is unchanged.

- `--diff` has no committed before/after pair, so nothing in `docs/` or on the
  site can show one that a stranger can hash. The test proves the arithmetic on
  a mechanism it edits itself; a recorded pair — one real adapter, one guard
  added, both reports plus the diff transcript — is what would let the site show
  the command instead of describing it. That is the next cheap step, and it also
  gives the CLI catalogue's `run` entry a `--diff` transcript to draw from
  instead of a flags list.
- The CLI playground's chain transcripts are still typed into the component,
  though each one is an exact transcription of a dated artifact: `health` and
  `scan` of the 2026-12-02 files, `fidelity` of the 2026-11-28 run recorded in
  `docs/STATUS.md` (its old "max TVD 0.008" is gone — no file carried that max),
  `conformance`/`init`/`list`/`report` of runs of the shipped binary. They will
  drift exactly as the sandbox did. Two of them already had: `report` claimed
  1,142 bytes where the template's markdown table is 1,331, and `scan` claimed
  "119 repos · 72 Discord" that no committed scan file contains. Next round:
  derive the two chain transcripts from `site/lib/data/` (a server component can
  pass them down; the JSON is too big to import into a `"use client"` module) and
  delete the rest, or record each command's output as an artifact beside it.
- `assay check` has no recorded transcript anywhere in the repo, so the studio no
  longer prints one: the flagship entry in the CLI playground is `assay run …
  --suggest`, which the site can prove. A `check` entry comes back when there is
  a run of it to cite — ideally `assay check --netuid 44` on a clone, which would
  also test the discovery path the docs promise.
- `docs/LOOP-STATE.md`'s previous header claimed `check-workbench.tsx`,
  `ci-builder.tsx` and `cli-catalog.tsx` still typed their numbers by hand. Those
  three files no longer exist; the note was two rounds stale and is deleted here
  rather than carried forward.

Previous header (2026-12-04 04:55 — **a FAIL answered "did it break" and stopped
there, which is the half of the answer a subnet owner cannot use.** Track B1:
`run --suggest` and `check --suggest` print one line under each failure — the
smallest edit that scenario's own criterion implies, in the quantities the
verdict was already measured in. The arithmetic lives in `scenarios.py` beside
the measurement, not in the renderer, and every number in a suggestion is either
the threshold printed next to the verdict or a quantity the run produced: no
constant of its own, which is the rule that keeps this from being the SN22
false-positive in a friendlier voice. The share-based ceiling is solved rather
than multiplied (`held <= limit * total` is the tempting wrong answer, because
cutting a role's weight also cuts the total it divides into); where a value is a
max over several checks — `honest_baseline` — the suggestion addresses the check
that was binding, via a `binding` field, so it cannot advise the wrong repair.
PASS gets no edit and INVALID gets none either: an INVALID criterion held, and
the suppliers it is missing are already on that line. Off by default, so `-f
json` and `docs/FINDINGS.md` keep the shape they had; 11 tests in
`tests/test_suggest.py`, one of which re-derives the sybil denominator from the
verdict's own detail line. Found while syncing the site: `site/lib/facts.json`
and `lib/facts.ts` existed but nothing imported them, so the panels typed
`v0.9.41` by hand three releases later, and the home page advertised
`assay btauth verify`, a command that does not exist — `assay conformance` does
that job. Both fixed, `sync-facts` now feeds the version.

Known, not fixed, and both want a round of their own:

- `weight_copying` judges the *mean* of its copier/target pairs while its detail
  line prints the worst one, so a mechanism that pays one copier in full and
  starves the other averages under the 0.25 limit. Moving it to the worst pair
  changes committed numbers in `examples/real/README.md` (hand-typed transcripts)
  and `FINDINGS`, so the transcripts have to be regenerated in the same commit.
- The HackQuest description contradicts itself about the scan: one paragraph says
  "of the 130, 67 have a usable sample — median 20 earning miners", a later one
  says "65 with a usable sample; median 24 paid miners per subnet". Two
  snapshots, typed by hand a day apart, disagreeing on a public page. The next
  round should compute both from the newest `site/lib/data/` scan and state it
  once — the version and test counts on that page were corrected this round.

Previous header (2026-12-04 02:45 — **the defects were the best evidence this project
had and they lived in three documents in three formats.** Four real findings — the
RaoFoundation template losing 3 of 7, SN34 paying a Sybil farm 0.545 against a
0.40 limit, SN22 refusing one scenario rather than passing it, SN44 paying a stale
replay 6× honest — were recorded in `LOOP-STATE.md` prose, in the table in
`examples/real/README.md`, and in the hackathon description, with every number
typed by hand into whichever document it landed in. `tools/gen_findings.py` runs
the four adapters, reads the verdicts out of `assay run -f json`, hashes each
adapter, and writes both `docs/FINDINGS.md` and `site/lib/findings.json` — one
generator, two surfaces, so the repo page and the docs page cannot disagree. An
INVALID verdict is a row with its reason, never a pass. `make status-check` now
compares both files against a fresh run. Found while linking it: the README's
"Recorded series" row still said 31 subnets / 152 reads / 2.8 days, two releases
after the export grew to 130 / 372 / 4.9 — it is generated now, from the same CSV
as every other series number. On the site the findings sit under Evidence beside
the reward-model check, because those are the two pages a sceptical reader asks
for first. 5 tests in `tests/test_findings.py`, suite green, status-check green,
deployed, 390px clean, and the milestone is on the HackQuest page.

Previous header (2026-12-03 22:55, 0.9.42 — **the recorder could lose an entire
pass to one stalled read, and the panel covered a quarter of the network.** Two
facts, one round. First: `--record --top 130` read 106 subnets, stopped at netuid
123 on a websocket the proxy had reset, and never returned — and because the pass
was written after the loop, all 106 good reads died with the one bad one. The
recorder now reads under a 75 s deadline in a daemon thread, writes each success
the moment it lands, retries the failures on `scan`'s ladder (2/6/15 s), names
what is still unread, and exits 3 for "measured something, not all of it". Re-run:
**130 of 130, nothing unread.** Second: the panel was 32 subnets because the
launchd script said `--top 30`; it said so because a 30-subnet pass was what
could be read reliably. With the ladder working, the whole network is one pass —
the panel is now every registered subnet, 372 reads, 31 of them with three or more
points today and the other 99 starting their series now. The report's coverage
section had grown a 1,500-character list of those 99 names in the sentence that
introduces the table; a gap of eight or fewer is still named, a bigger one states
its shape and leaves the names to the export. Also: `tests/test_citation.py`
pinned `series-2026-12-02.csv` and expired overnight — the date now comes from the
CLI's own source. 606 tests, status-check clean, and the site's supply page says
"130 subnets recorded · 31 with 3+ reads to trend" rather than implying a
twelve-hour series for all of them. Loop resumed under the rewritten
`LOOP-PROMPT.md` (tracks A/B/C, sync obligations, clarity constraint). Next:
automate the daily export→publish step in launchd (A3), because a manual step in a
daily pipeline is the step that silently stops.

Previous header (2026-12-02 08:25, 0.9.38 — **the evidence file did not contain the
fact the page cited it for.** The report prints "182 chain reads … 180 in the 6
full passes, 2 in the earlier record", and `series-<date>.csv` is described on
the page and in its own legend as the rows that number came from. It was not
enough: a pass is a run of reads within twenty minutes (`PASS_GAP_SECONDS` in
`history.py`) and `observed_at_utc` is minute-rounded, so a reader holding only
the file had to guess a threshold before the split would come back out. The
export now carries a `pass` column, absolute to the store so a `--netuid`
narrowing keeps its numbers, written by `pass_numbers()` from the same
`_grouped()` walk `passes()` uses — one rule, so the page and the file cannot
disagree about where a pass ends. Second rule removed with it:
`tools/gen_status.py` had been recomputing the same pass count from the CSV's
timestamps with its own `PASS_GAP_MINUTES = 120`, forty times the module's
twenty minutes, and the page printed whichever one you asked. It reads the
column now and refuses to print if the rows with a pass number do not add up to
the rows; the timestamp rule survives only as a fallback for pre-0.9.38
exports. `tests/test_csv_pass.py` (6) pins the column against the module's
grouping, the narrowed export, the legend, and — the one that matters — the
committed export reproducing its own report's split with no store and no
internals. 588 tests. `make status-check` clean.

This header also catches up with 0.9.37, released 07:26 into this same tree and
never written down here: a paid set that emptied (netuid 2, 3·3·2·2·10·0 with
249 still registered) gets its own reading, "stopped paying miners", guarded on
the registered count so a failed fetch cannot wear it, and the reversal section
now renders on both pages. Two workers have been in this tree all night; the
lock has the scopes.

Previous header (2026-12-02 07:30, 0.9.36 — **the test for the 3.10 bug carried the
3.10 bug.** 0.9.35's `test_enum_backport` probe did `del enum.StrEnum` to
reproduce 3.10; on 3.10 that attribute was never there and `del` raises
`AttributeError`, so the test failed on its own subject version and `compat
(3.10)` stayed red through the 0.9.35 release. One `hasattr` guard; 0.9.36. The
method lesson is the one that keeps repeating tonight: the 0.9.35 claim "passes on a real 3.10" came from a venv
installed against the *working tree*. The reading that counts is a clean clone of
the committed sha in its own interpreter — `git clone . /tmp/x && git checkout
<sha>`, `uv venv --python 3.10`, `uv pip install -e ".[chain,dev]"`, pytest —
which is now the only 3.10 check I trust. Both fixes verified that way.

Previous header (2026-12-02 07:10, 0.9.35 — **`assay health` did not exist on Python
3.10**, which is the oldest version `requires-python` claims. 0.9.34's
`health.py` opens `from enum import StrEnum`; `StrEnum` is 3.11+, so on 3.10 the
module raised `ImportError` at load and the command was absent rather than wrong.
Every machine here is 3.12, so nothing local could see it — CI's `compat (3.10)`
job was the only witness, and it was red. Reproduced on a real 3.10.22 with
`uv run --no-project --python 3.10` before touching the file, and the whole suite
(566 tests, `bittensor` installed as CI installs it) is green on 3.10 after the
fix. The fallback is four lines and keeps the two properties the code needs: a
member is a `str`, and `str()`/`format()` is its value. The test deletes
`enum.StrEnum` before importing — reproducing the condition rather than the
version — so it runs everywhere and fails everywhere the fallback is removed
(verified). **Do not treat a red `compat` job as noise:** it was the only signal,
and it had been red for two commits while the release shipped anyway, because I
read `assay` "success" off the run for *my* sha and never looked at the run for
the tree that actually went out.

Previous header (2026-12-02 06:35, 0.9.33 — **the store gained three rows the chain
never produced.** Netuids 1, 2 and 3 were recorded at `block 1` with 0 neurons,
0 registered miners and an empty earning set; finney was at block 9,628,933 on
the pass two hours before. The row was a metagraph call that returned nothing,
and the path from call to file had no question it could fail: at 05:23
`fetch_metagraph` wrote the empty result to the snapshot cache as a successful
read; at 06:10 the recorder found those files inside the six-hour TTL, served
them back, and appended three observations whose `ts` agreed to half a
millisecond — not what a 90-second network loop looks like. The recorder then
printed `1 Apex 0 paid -2 fewer paid miners` beside a subnet that paid three
miners the pass before, and the report, the CSV and the site all read that
store. The guard is at the read now: zero neurons raises `ChainUnavailable`,
which `--record` already handles by skipping the subnet and printing why. The
cached copy is guarded too (an empty snapshot on disk is deleted and the chain
re-read — the 05:23 files would otherwise have kept poisoning readers inside
their TTL), and two tests exist to stop the fix becoming the next defect: a real
read still caches, a good cache is still served. 5 tests in
`tests/test_empty_read.py`, two of which fail against the old code; suite 537 →
542. The three false rows went to `~/.cache/assay/history/.rejected/`, not
deleted, and 1/2/3 were re-read at block 9,629,944 so the panel stays whole at
6 passes. **The store is now 182 reads over 3.3 days** and the report says so.

Lesson: the read that failed was the loud one. The defect was that nothing
downstream could tell a failed read from a subnet that pays nobody — `0 paid`
is a legal, publishable value, and that is exactly why it needed a guard at the
place where "no answer" and "the answer is zero" are still distinguishable.

**And a live collision, worth recording.** At 06:21 another writer (`health`
subcommand, `src/assay/health.py`, `registry.py`, `tests/test_health.py`) was
editing `src/assay/cli.py` in the same tree, after this loop took `HOLDER: loop`
at 06:20. Nothing was lost: the version bump, the report regeneration and every
generated number were produced in a throwaway `git worktree` at HEAD, so the
commit carries only this round's files and the docs describe the tree that the
commit actually creates (12 commands, 542 tests) rather than a `health` parser
entry with no dispatch behind it. `make status` in a shared tree is not a
read-only operation — it bakes whoever else's half-built feature into
`docs/STATUS.md`. Use `git worktree add /tmp/... HEAD`, `PYTHONPATH=<wt>/src`,
copy the changed files in, generate there.

Previous header (2026-12-02 05:25, 0.9.32 — the verb on the report page was decided
by two numbers the page never printed. `_reading_of` calls "more concentrated"
above a ten-point rise and "less concentrated" below a two-point fall; both were
literals, no document stated them, and the 0.9.12 entry in `CHANGELOG.md` says
this project refuses to choose such a tolerance at all. Netuid 24 was the row
that showed it: 978 → 867 paid miners, top-1 0.69% → 3.17%, printed as
`+2.5%` beside "fewer paid miners", with nothing to tell a reader that 2.5
points is under the band. They are `TOP1_RISE_BAND` / `TOP1_FALL_BAND` now and
`direction_band_sentence()` prints them in "How to read this" on both pages —
one sentence in `history.py`, because the two renderers have drifted on wording
before. It says what they are: a reporting convention, not a measurement and not
a subnet threshold, asymmetric (ten up, two down) because that is the current
convention rather than a principle, with the CSV cited for a reader who would
draw the line elsewhere. No label changes — the constants hold the literals'
values. 10 tests in `tests/test_reading_band.py`, suite 527 → 537, one of them
retunes the constants and asserts the prose follows. Site facts synced by
`node scripts/sync-facts.mjs` (0.9.30 → 0.9.32, 527 → 537); the instruction that
said to do that by hand was itself stale, corrected under Next up. **0.9.30 and
0.9.31 were never recorded here** — the scan now reads 130 of 130 subnets, and
`examples/real/` gained a fifth adapter, SN44, whose `** 12` exponent turns a
1.5× quality gap into 129.7× of emission and lets a copier keep 63.5%.)

Previous header (2026-12-02 04:30, 0.9.29 — the report and the data under it were
never joined. `structure-<date>.html` has said since 0.9.19 that "the whole
series exports as one CSV" and then printed a command to regenerate it; the site
serves page and CSV from one directory and the page carried no link to it, so a
reader who followed the index got an essay with no rows under it. One invocation
of `assay history --report/--html` now writes all three — page,
`series-<date>.csv`, `series-<date>.columns.md` — and the HTML links both by
relative href (a copied directory keeps working; an absolute path only works on
the machine that wrote it). The export follows the query, the rule `--csv`
already had: `--netuid 28 --html` is not backed by every subnet's rows, and the
no-rankable-subnet branch names the export too. `make publish-reports` moves the
set into `site/reports/` and then asserts in the destination that each structure
page has the three files it names, exiting 1 and listing what is missing — the
copy was hand-done and the site deploys `site/` alone, so a page could reach
production without its CSV. Same class on the front door: `/reports` and `/data`
both linked `network-2026-12-01` while `network-2026-12-02.html` sat on disk and
was listed a screen below; both derive their links from the directory now
(`site/lib/reports.ts`), verified live on both pages. 6 tests in
`tests/test_report_export.py`, suite 527, status-check clean, 0.9.29 published
and verified from PyPI in a 3.12 venv.

**And a CI failure this round, worth the lesson.** 0.9.28's new tests typed
`2026-12-02` into the filenames; the runner's UTC day was still the 1st at
20:19, the command wrote `series-2026-12-01.csv`, and three tests failed on the
push that added them — package fine, tests not. Reproduced by running the 0.9.28
test file under `TZ=UTC` before touching anything, so the diagnosis was measured
rather than guessed. Tests take the date from the clock now. The failure also
surfaced a real one: the export is dated by the run, not by the page's filename
— correct, since the run's date is what the page prints and links — so
`--out structure-<other date>.html` leaves a page whose name and evidence
disagree; the command says so on stderr. **Check the CI run after every push**
(`gh` is not installed; `api.github.com/.../actions/runs` answers in one call),
and read the annotations — the step-line numbers there are wrong, so reproduce
locally by changing the clock, not by trusting them.

Previous header (2026-12-02 02:58, 0.9.25 — `docs/checkpoint-1.md` is the document a
judge reads before running anything, and two of its evidence blocks were
transcriptions of a run rather than the run. The three-tier table said
`sybil_farm 0.551 … 0.067`; the mechanisms produce 0.556 and 0.113. Worse, the
pasted terminal block printed `PASS noise_flood … <= 0.05 … 0.121` — a pass beside
a value that fails the criterion printed next to it — under "4 of 7 scenarios
broke", where five break and all five are named in the table directly below. Both
blocks are spliced by `tools/gen_status.py` between `gen:cp-run` and
`gen:cp-tiers`; the run block is captured stdout, the table is the same
`build_tiers()` that fills `docs/STATUS.md`, and status-check now compares four
files. 5 tests hold the property rather than the numbers: every printed PASS must
satisfy its printed bound, and the summary count must equal the FAIL rows above it
and the `✗` lines below — internal consistency, which is what the hand-typed copy
lacked. Same class found on the site the same hour: `lib/docs.ts` recapped SN22 as
"6 of 7, one unanswered" and "fails none of them" while `/check` on the same site
said 5 held / one failure and the tool prints 5 passed / 1 failed (sybil 0.422) /
1 INVALID — fixed, with the table carrying all seven rows. `docs/LOOP-PROMPT.md`'s
one-word "SN22 (defends)" fixed too. 506 tests, status-check clean, 0.9.25
published and verified from PyPI in a 3.12 venv.)

Previous header (2026-12-02 01:50, 0.9.24 — the status page listed five
sections of evidence, two of them lettered D, and not one of them mentioned the
panel. `docs/STATUS.md` is the page a reader opens to find out where the project
stands; it described the harness five ways and never said that 30 subnets have
been read twice a day since 2026-11-28. The panel is **Evidence G** now, spliced
between `gen:series` markers from `reports/series-<date>.csv` — never from
`~/.cache`, the mistake 0.9.21 already made once — with reads, subnets, passes,
window, days and block range counted from the rows, and the report credited to
the version in its own footer rather than to `__init__.py`. Also one row in the
stats table at the top, so it is met before any heading. Two counting errors were
made building it and both are pinned by tests: passes counted over distinct
timestamps turn one 30-subnet pass into four (the CSV records to the minute), and
a store-wide pass count of 6 contradicts the report's "5 full passes" unless the
2 earlier reads are counted apart. Renumbered D→E→F; the letters are now a test
(unique and in order). Evidence F's escaped backticks and stray quotes fixed —
the section about `assay check` had been rendering as escaped text. 500 tests,
status-check clean.)

Previous header (2026-12-02 00:45, 0.9.23 — the entry documents described the same
project three different ways, and the worst of them is the block a reader uses to
decide whether to trust the page. README's `Status, stated plainly` read
`v0.7.8, published on PyPI` and `267 passing` while PyPI served 0.9.22 and pytest
collected 488 — with the badge two screens above carrying the right count and the
Develop block carrying a third (`make test # 174 tests`). The table is spliced
now, between `gen:readme-status` markers, from the package version, pytest's own
collection, the argument parser, the CI matrix and the version pin (the old one
told a reader to `pip install assay-bittensor==0.7.8`), and `make status-check`
compares the whole README. Outside the package: the Checkpoint #1 draft scored
itself on 58 tests, and the local STATUS page still said `v0.4 / 129 tests` with
PyPI `blocked on a human` — both corrected against the generated page, each
carrying the date its count was read. 493 tests, status-check clean, released and
verified from PyPI.)

Previous header (2026-12-01 23:44, 0.9.21–0.9.22 — `docs/LOOP-STATE.md` itself
carried a fourteen-release-old standing table and is now generated; then the two
renderers rounded the same flat delta differently. Both in `CHANGELOG.md`; this
header had not been brought forward for either, which is the same defect one
level up.)

Previous header (2026-12-01 22:52, 0.9.19 — the Moving table's Δ is two reads and the
page printed it under a two-day window, which composes into a claim neither line
makes. The store's rows say otherwise: netuid 5 read 242 · 239 · 241 · 243 · 240,
a count that never repeated, and netuid 24 read 978 · 867 with an uptick between
— both rows showed a small negative Δ and a direction-shaped label. The table now
carries `paid count, read by read` in both renderers (`Trend.paid_series`), and
the closing sentence counts the rows whose final count appears in no earlier read
(7 of 13 here), where the Δ rests on one observation. Deliberately not a trend
flag: "trend or noise" needs a tolerance this project would be choosing. A
hand-built `Trend` prints `—` instead of a line between its ends. 467 tests,
status-check clean, released and verified from PyPI; site deployed, live page
shows the column and the count.)

Previous header (2026-12-01 21:55, 0.9.18 — the same page said both things one
paragraph apart: "6 more paid no miner at all … stability is the wrong word for
them", then "Of the 30 subnets with a direction here, 17 held their structure" —
same six rows. `reading` answers "did the endpoints move", and 0 → 0 moves
nothing, so a subnet that pays nobody wore the same label as one that held and
every consumer inherited it. `STABLE_READING` is named once,
`stable_breakdown()` splits held / grew / nobody, and the summary reads that one
partition; `STABLE_SUMMARY` holds the stable case so `READING_SUMMARY` keeps only
the moving readings.)

Previous header (2026-12-01 20:35, 0.9.17 — Coverage printed one window and there
were two. "observation window: 2026-11-28T16:04Z → … (2.8 days)" is the store's;
every table is computed from full passes, which start 2026-11-29T09:42Z — 2.0
days. The extra day is one record taken before the panel was set, and it read a
panel member (netuid 8) as well as the stray 64, which is why the page's "not a
member of it" was false about the record. `Panel.window` (`PassWindow`) and
`Panel.partial` now exist, `pass_window()` matches reads to passes by timestamp,
and Coverage prints `panel window: …` whenever the two differ. Same block: "5
passes of 30 subnets each, plus 1 smaller ad-hoc record" sat above "152 chain
reads" and summed to 151 — the line now reconciles out loud, and
`reads_derivation()` prints nothing rather than arithmetic that does not add up.
Two smaller ones: "the longest series is 6 reads over 2.8 days" named no netuid,
and that series lives in Unchanged where the page prints no figures — it names
netuid 8 now; and the "over 2.8 days this is not a finding" sentence sat under a
Moving table of 2.0-day rows, so that qualifier is computed from the table's own
rows (`table_window()`). Site: /data and the docs page still showed netuid 2 as
4 observations / 1.5 days / 3 → 2 / 50.3% / narrowing — five passes later the
store says 5 / 2.0 days / 3 → 10 / 12.4% / widening. Both now show the current
block and say the direction flipped, which is the argument for the caveat.
456 tests, status-check clean.)

Previous header (2026-12-01 19:35, 0.9.16 — the report told a reader to cite "the
block it was read at" while printing one block range for the whole page and none
for any row: `Trend.block_then`/`block_now` had a docstring about being the
checkable identifier and a single consumer that computed the page-wide range. The
Moving table now carries a per-row `blocks` pair beside the values read at those
heights, `—` when a side was never recorded. Same round: `--report` with no
`--out` wrote `reports/<date>.md`, which in this repo was the 2026-12-01 report as
0.9.2 printed it, kept unedited — the plain command replaced the record. Default
is now `reports/structure-<date>.md`; the 0.9.2 files moved to
`reports/superseded/` with the version in the name; the series' first report is
`structure-2026-11-30.md` so every date has one name. 450 tests, status-check
clean.)

Previous header (2026-12-01 18:50, 0.9.15 — the README is the PyPI long description,
so a README fix after the tag never reached the page readers land on: 0.9.14
shipped with the netuid 2 block still saying 4 observations / 1.5 days / 3 → 2 /
narrowing, and "122 chain reads … 2.3 days", while the store held 5 reads / 2.0
days / 3 → 10 / widening and 152 reads / 2.8 days. No code changed; the release
exists so PyPI and `main` state what the store says. 442 tests, verified from
PyPI in a clean 3.12 venv.)

Previous header (2026-12-01 18:35, 0.9.14 — the report stated its own window four
times as prose, in four different sentences, with four different answers, all of
them stale: "four reads over two days", "a little over a day", "over a day and a
half", while Coverage printed 2.8 days a few lines above. `window_reach()` is the
one source now. Same round: the closing summary counted only narrowed/widened and
printed "0 narrowed" over six "fewer paid miners" rows — it is a partition of the
table now; "Unchanged" said *moved by nothing measurable* while listing 42
(5→6) and 31 (245→250), so the stable set is split three ways and each case gets
its own sentence; and the markdown Moving table still carried rows whose own
reading said "stable over this window", the predicate the HTML page stopped using
yesterday.)

Previous header (2026-12-01 17:30, 0.9.13 — the report's window was two
timestamps, un-checkable by anyone else, while every observation carried a block
height. Block window added, `network` recorded per observation.)

Previous header (2026-12-01 14:35, 0.9.11 — the CSV is the published evidence and
had no legend. Twelve columns, and `earning_gini` vs `incentive_gini_all` are
one field apart and mean different populations; neither the site, the docs, nor
the file itself said so. `CSV_COLUMN_DOCS` now sits beside `CSV_COLUMNS` and
renders in the markdown report, the HTML page, and `assay history --csv-docs`
(works with no store). The site's reports index links each CSV to its legend.
410 tests, `make status-check` clean.)

Previous header (2026-12-01 13:30, 0.9.9 — the report now states which subnets it
records and why those, and separates a panel member from a one-off record. Same
round, second fix: the site stated three different test counts and rendered its
own version as "unknown" in production; it now reads both from one generated
file. Detail in the iteration log.)

Superseded header (2026-11-30, iteration 16 — the first table a user sees was cutting
its own contract in half, and the value column was never a column. Walked the
on-ramp as a stranger — `assay init` in an empty dir, then `assay run` — instead
of reading code, and the output was wrong twice in the first ten lines. Fixed,
tested (284), shipped as 0.8.2. Detail in the iteration log.)

Iteration 15 (2026-11-30): `docs/STATUS.md` is generated
now). The shipped status page was advertising **v0.4 / 129 tests / 89 tests /
"publish to PyPI: blocked on a human"** while PyPI served 0.8.0 with 279 tests.
Every number in it was typed by hand, so `tools/gen_status.py` derives them
instead: version from `__init__.py`, test count from `pytest --collect-only`
(269 `def test_*` vs 279 collected — parametrisation), commands from
`cli.py`'s `add_parser` calls, docs page count from the directory, and the
three-tier table by *running* the three reference mechanisms and reading
`--format json` back. `make status` rewrites, `make status-check` exits 1 on
drift; PUBLISHING.md now requires it before a release. Verified: `--check` is
clean after a rewrite, the table came back hardening 0 of 7 / quality_only 5 of
7, and its old hand-typed sybil 0.067 was in fact 0.113. 279 tests, committed
4aa1e44. **Not published** (docs + tools only, no package change).

Iteration 11 (2026-11-29 23:35, commit 033639b, shipped but not logged): 0.7.8
made the scaffold's import lazy and routed it through `assay.stubs`, and moved
the stub machinery out of the generated wrapper template into the package so one
implementation serves both. `silence_logging()` was needed because bittensor v11
raises `AttributeError` on `bt.logging`, which is not a `ModuleNotFoundError` and
escaped the retry loop. `assay run` now prints `N import(s) stubbed (...)`.

Iteration 10 — exit 3 stopped being a dead end. It now
writes `assay_adapter.py` with the rule's real signature, `responses`/`uids`
filled from assay's own batch, and `_need()` on exactly the arguments that belong
to the subnet's data model. Verified end to end: filling those three TODOs on the
SN60x fixture makes `assay run` produce all 7 verdicts (6 broken). 0.7.7 built and
installed from a wheel in a clean 3.13 venv, then published as 0.7.7 through the
trusted publisher (run 46277974741, 200 OK) and re-verified *from PyPI* in a clean
3.13 venv: `assay --version` = 0.7.7, `check` on the 5-arg fixture writes the
scaffold, three edits later `assay run` prints all seven verdicts.)

**Note for the next iteration: two loop instances ran concurrently on
2026-11-29 19:31–19:50 and interleaved commits in the same files.** Check
`git log` timestamps against this file before assuming a clean hand-off.

---

## What this project is

`assay` tests Bittensor subnet incentive mechanisms. You write your reward rules
as a Python adapter; assay runs six scripted adversaries and an honest baseline against them and exits
non-zero when one breaks. Plus a validator-side suite, live subnet scanning, and
observation history.

- PyPI: `assay-bittensor` — the version that is live is the one in the generated
  block below, not a number typed here. The report stamps the version that wrote
  it (added in 0.9.8) and names the rule that chose the subnets.
- Repo: github.com/yu7dan/assay
- Site: assay-bittensor.vercel.app
- Track: Bittensor Developer Tools & Infrastructure ($3,000 pool, $1,500 first)

## Where it actually stands

The counts are derived, not typed — `make status` rewrites the block below from
`__init__.py`, the collected tests, and the committed CSV; `make status-check`
fails when it drifts. This table said 0.9.9 / 403 tests / "122 chain reads, 4 full
passes" for fourteen releases, which is the exact failure the paragraph above
this file opens with.

<!-- gen:live -->
| | |
|---|---|
| Version | v0.9.52 |
| Tests | 1140 passing |
| Commands | 20 |
| Docs pages | `docs/STATUS.md` — generated, not typed |
| Evidence | `reports/series-2026-12-04.csv` — 766 chain reads, 132 subnets |
<!-- /gen:live -->

The rows below are judgement and status, not counts:

| | |
|---|---|
| demo film | 3:30, rendered from real stdout |
| recorder | `io.as2ay.history`, 06:10 and 18:10 daily; fleet snapshot 07:20 |
| real users | **zero** |
| revenue | none |

**The release gap is closed.** 0.6.0 went out at 10:44 UTC through the trusted
publisher (run 46253773281, two uploads, 200 OK), after the user configured the
publisher entry. 0.6.1 followed, same path. Anyone who `pip install
assay-bittensor` now gets a working `assay init`. What is *not* closed is that
nobody has done so.

## Known weaknesses, stated plainly

1. **No evidence anyone needs this.** The product thesis — that a subnet owner
   who runs it finds a defect before an attacker does — is untested. Nobody has
   been asked. This is now the top problem, because the installable artifact
   finally works and is still uninstalled.
2. **History is 4 points deep and that is still thin.** Four full passes across
   2.3 days is enough to read a direction and not enough to call anything a
   trend — a supply base can narrow for a day and recover. The gate is
   wall-clock, not effort: the recorder runs twice a day and nothing shortens
   that. What *was* fixable is now done — the report states its pass count, its
   window and its selection rule, so a reader can weigh the thinness instead of
   having to discover it.
3. **The live path needs `bittensor` installed**, which is a heavy dependency
   with proxy requirements that break on flaky networks. Untested end to end
   since the last machine change.
4. **Real-subnet evidence is four adapters, three named.** `examples/real/`
   holds the official template pattern, harmonic rank decay, SN22 (DEsearch,
   6 of 7) and SN34 (BitMind, 7 of 7). Three named is a habit; five is a
   category.
   **Iteration 13 closed this.** `sybil_farm` now runs four clones *and* four
   independently-working hotkeys under one coldkey; the verdict is the worse of
   the two. What it revealed: three of four real adapters were passing this
   check on dedupe alone. SN34 0.020 -> 0.545, SN22 0.000 -> 0.422, both now
   failing for the right reason. The lesson generalises — a PASS is only worth
   what the scenario can distinguish.
5. **`assay check` has still never produced a verdict on a *named* real subnet.**
   The shape wall is now *handled* rather than hit: SN60x's
   `get_rewards(label, responses, uids, axons, trackers)` and ORO's
   `compute_hotkey_weights(qualifiers, t_burn, top_hotkey)` end at exit 3 *with a
   scaffold to fill*, and filling SN60x's three TODOs runs the full suite
   (6 of 7 broken — it ignores `label` and pays every submission equally, which is
   the true finding for that simplification). What is still missing is the last
   mile: nobody has filled a scaffold for a real subnet on a machine that has that
   subnet's data and reported the verdict. That is now a 10-minute manual job, not
   a feature gap.
6. **No GitHub Action on the marketplace.** `action.yml` exists but is unreleased
   and unlisted.
7. ~~**Nothing is dated.**~~ **Closed 2026-12-01.** `reports/structure-<date>.html`
   and `.md` are dated, versioned, citeable, and served at a permanent
   `/reports/<slug>` URL. What is still missing is anyone to cite them.
8. ~~**The site's deployment is unverified from here.**~~ **Checked
   2026-12-01, through a proxy.** The root, `/reports`, every report slug and
   the CSV all returned 200, and a pushed commit reached the live page in about
   two minutes. The earlier "DNS is intercepted, do not read a failed fetch as
   a signal" note was right: a direct fetch returns 000 and means nothing.
   **Then 2026-12-02 00:45: the recipe stopped working** — every request
   returned `403` `x-vercel-mitigated: challenge`, a [Vercel Security
   Checkpoint](https://vercel.com/docs/security/vercel-firewall) that a shell
   fetch cannot pass. **Rechecked 01:35 and it had lifted:** `/`, `/reports`,
   `/data` and `/docs` all 200 through `-x http://127.0.0.1:7897` with a plain
   curl, no user agent, no `Sec-Fetch` header; `/` alone still needs the proxy
   (direct is 000, which means nothing). So the checkpoint is intermittent, a
   403 was never evidence the deploy broke, and the correct read of a 403 is
   "ask a browser", not "the site is down". The live pages read **0.9.30** on
   2026-12-02 05:15 — the deploy carrying 0.9.31 had not run yet — while the
   report they serve was written by 0.9.32: correct, not stale, since a page is
   credited to the release that generated it. `node scripts/sync-facts.mjs` in
   `site/` is what moves the site's numbers; the sentence this replaced said
   0.9.23 and had been overtaken by six releases.

## Next up (ordered, replace when done)

Item 0 here used to say `assay history` had never produced a trend, and told the
next iteration to lower the gate to two points. That was true on 2026-11-30 and
wrong by 2026-12-01: the store now holds 5 full passes over 2.0 days and the
report renders every subnet. A to-do list is an instruction sheet, so a closed
item left standing is a wasted iteration — same defect as a stale number.

1. **Fill one real scaffold, on a named subnet — still the missing last mile.**
   The scaffold carries the real signature and a payload decoder; what nobody has
   done is fill it for a subnet by name and report the verdict. Get the rule from
   `raw.githubusercontent.com` (SN1 `macrocosm-os/apex`, SN8
   `taoshidev/vanta-network`), run `check <file>`, fill the TODOs from its own
   source — **thresholds from that source, never from the harness** — and put the
   verdict in `examples/real/` with the block it was read at.
2. ~~Add a fifth real adapter~~ — **done in 0.9.31**: SN44
   (`sn44_score_vision.py`), five files in `examples/real/`. It was written as a
   pending item here while the release that closed it was one commit away, which
   is how a to-do list teaches the next iteration to redo finished work.
3. **Look at the site on a phone.** Never checked at 390px. The report page grew
   two tables and a paragraph in the last two rounds.
4. **Verify a clean-machine install including the `[chain]` extra.** Every
   verification so far installs the wheel and exercises the offline commands; the
   recorder path needs `bittensor` and has not been run from a published version
   on a machine without it.
5. **Get `action.yml` onto the GitHub Marketplace** — needs a release with it in
   the root plus ticking the listing; check whether that needs the user.
6. **Watch for hand-typed numbers.** `make status-check` covers
   `docs/STATUS.md`, the README badge *and* the README status table (whole file
   compared, so any edit there fails until regenerated), and this file's live
   block. The site's `lib/facts.json` is **generated**, not typed —
   `node scripts/sync-facts.mjs` in `site/`, which parses STATUS.md and exits
   non-zero rather than guessing. This item said to sync it by hand and gave the
   wrong reason ("does not cover it"); 0.9.32 synced it that way and the file
   had sat at 0.9.30 / 527 since 0.9.30. Run the script after every release.
   Prose elsewhere in `README.md` is still the open case.

**Network notes for the next iteration** (learned the hard way): `api.github.com`
and `raw.githubusercontent.com` both work but are flaky — a fetch timed out once
at 25 s and succeeded on retry, so always pass `--max-time 20` and retry once
before concluding a file does not exist. `git clone` still times out entirely.

## Needs the user

1. **Yank 0.7.5 on PyPI** (`https://pypi.org/manage/project/assay-bittensor/release/0.7.5/`
   → Options → Yank). Same code as 0.7.6, but its `--version` says 0.7.4, and a
   yank is the only way to stop picky resolvers preferring it.

2. **Five people to ask, and a channel to ask them in.** The product's untested
   claim is that a subnet owner finds a defect before an attacker does. That
   needs one sentence sent to real subnet owners (Discord `#subnet-owners`, or
   the Bittensor forum). I will not send anything without approval — say how you
   want it addressed and where, and I will draft it for you to send.
3. **A yes/no on whether the demo film should ship at all.** It is 8.9 MB, now
   excluded from the sdist, still in the repo. Fine either way — recording it
   here so the decision is not made twice.

## Iteration log

Newest first. One entry per loop, three lines max.

### 17 — the loudest number in the table was a claim about intent (2026-12-01)
`docs/subnets.md` called netuid 15 "one operator taking almost the entire paid
set", and the site put a red badge on it. Nobody had measured who that operator
is. ORO's own `subnet/validator/weight_distribution.py` says the shape is built:
the top slot is pinned at `U16_MAX` for an admin-designated top, uid 0 is the
burn slot, and the rest is an `M…1` ladder over survivors, kept positive so they
are not pruned between races. The chain read agrees on all three (94.85% / 5.15%
/ uid 0 = 0.0, block 9623724). §2.2.1 rewritten to separate what the vector shows
from what it cannot (deployed burn rate, exact integers after consensus, who
operates the uid); the read is committed as `tests/data/sn15-9623724.json` with
`tests/test_sn15_evidence.py` re-deriving every figure and failing if the doc
stops quoting them. Same pass fixed §2.3, which still said the trend feature had
no real data and would not until 2026-12-06 — it has 122 reads over 2.3 days.
Docs + tests only, 420 tests, `make status-check` clean, no version bump. Site
homepage and `lib/docs.ts` carry the same correction.

### 16 — the first table a user sees was cutting its own contract (0.8.2)
Walked the on-ramp as a stranger in an empty dir (`assay init` → `assay run`) and
the output was wrong twice in ten lines. (a) The criterion column has a ceiling
enforced with an ellipsis; 0.7.9's sybil contract is 92 chars, so it printed
`...for identical *and* distinct pa...` — the table cut off the clause saying a
PASS needs *both*, i.e. every user graded that row against half its contract.
Long criteria now wrap, balanced over as few lines as fit. (b) `INVALID` is 3
chars wider than `PASS` and the badge was padded *after* painting, so INVALID
rows pushed their number 3 columns right and the header lined up with those rows
only — the status meaning "measured, do not trust" was the one that would not
line up with its threshold. Pad before paint. 5 new tests (every shipped
criterion appears in full; value column identical across four statuses and with
colour on/off). 284 tests, shipped as 0.8.2. Third defect this project has found
by *using* the tool rather than reading it.
**Also noticed:** `docs/PLAN.md` appeared in the tree at 05:50 written by another
run (it says "before the loop resumes") and got swept into this commit. Its main
claim — `assay history` has never once produced a trend, because it refuses below
three observations and there is one — is worth acting on. See next up #3.

### 15 — the status page stops being able to lie
`docs/STATUS.md` was a shipped page claiming v0.4, 129 tests, a nine-command CLI
and "PyPI blocked on a human" — two releases and 150 tests behind. Hand-typed
numbers rot silently, so `tools/gen_status.py` derives them (version, pytest
collection count, parser command list, docs pages) and rebuilds the three-tier
table by running the mechanisms. It immediately disagreed with the page: hardened
sybil was 0.113, not the 0.067 written there. `make status` / `status-check`;
PUBLISHING.md gates releases on it. 279 tests, 4aa1e44.

### 14 — `check` takes the file you were going to name anyway (0.8.0)
0.7.9 published and verified from PyPI. Verifying it, `assay check
sn34_generator_pay.py` said "is not a directory" — so a single `.py` file is now
accepted everywhere a repo is. Two things had silently assumed a directory: the
scaffold rendered `REPO = Path(<file>)` (file on sys.path → `_find_def` fails →
"takes 0 arguments" about a 5-arg rule), and the native path joined root to an
already-parent-relative candidate. Both via `Discovery.paths_root`. Filling that
scaffold then hit `TypeError: bytes-like object is required` — payloads are
bytes; the scaffold now ships `_payload_text()`. 279 tests; 0.8.0 published and
verified from PyPI.

### 13 — a sybil PASS now means sybil resistance (0.7.9)
`sybil_farm`'s eight payloads were identical, so dedupe answered it for free and
SN34 0.020 / SN22 0.000 were reported as resistance. Half the farm now submits
its own cheap work; verdict = worse of the two elasticities, both printed.
`Batch.coldkeys` + `by_coldkey()` expose the metagraph map, `hardened.py` gained
an operator cap (pay a coldkey the *mean* of its hotkeys, not the sum: 0.113
PASS), `examples/per_coldkey.py` is the minimal pattern (0.072). Re-measured
SN34 0.545, SN22 0.422, template 0.590, ranked 0.209. 274 tests; committed, not
published.

### 12 — SN34, and a false positive caught before it shipped
Added `examples/real/sn34_generator_pay.py` from `BitMind-AI/bitmind-subnet`
(`gas/evaluation/rewards.py`, `gas/koth_weights.py`). First draft modelled the
arithmetic but not `media_ids_to_mark`: weight_copying 1.000, stale_replay 1.00.
With a paid-digest set, all 7 hold — so the finding is the harness, not the
subnet: `sybil_farm`'s identical payloads make content dedupe look like sybil
resistance (0.020). 269 tests (two new pins on the volume curve and the dedupe),
docs updated, `check examples/real` now says "Already 4".

### 11 — 0.7.8: the scaffold opens where bittensor is not installed
(scaffold import made lazy + routed through `assay.stubs`, stub machinery moved
out of the wrapper template into the package, `bt.logging` AttributeError
covered, `assay run` prints how many imports were stubbed). Logged late — the
commit shipped at 23:35 on 2026-11-29 without a loop-state entry.

### 10 — exit 3 now leaves a file to edit (0.7.7)
Iteration 9 ended at the honest conclusion "a fourth guessed shape will not fix
this", and the refusal ended at "write an adapter by hand" — after which the user
had to retype a signature the scanner had already parsed. Now exit 3 writes
`assay_adapter.py`: real signature, `responses`/`uids` filled from assay's Batch,
`_need("label")` / `_need("axons")` / `_need("trackers")` on the rest with the
reason each is unfillable, plus `_as_weights()` and a `_self_check()` that says
what the file is. Shape detection has a fourth answer, `scaffold`, for ≥3
positional args and for nested `{pool: {hotkey: share}}` mappings (which used to
be handed to the mapping wrapper and repaid with a bogus constant-zero verdict).
Verified: the scaffold imports in a venv with no bittensor, raises at the first
TODO, and after three edits `assay run` yields all 7 verdicts (6 broken).
`--no-scaffold` opts out; an existing `assay_adapter.py` is never overwritten.
264 tests; 0.7.7 published and re-verified from PyPI (v0.7.7 → ad9e416). Known
limit found while verifying: the scaffold imports the rule's module for real, so
a machine without the subnet's dependencies gets `ModuleNotFoundError` (see
next-up #1).

### 9 — `check` refused a call shape real subnets actually use (0.7.5)
`compute_weights(hotkeys, scores)` — identifiers and values as two parallel
arguments — matched neither wrapper (one quality, or one mapping), so it went in
as one argument and came out as a `TypeError`. The pair form is now read off the
signature (annotation → parameter name → body iterating `.items()`) and called
with uids as short unique strings mapped back by position, so nothing is
invented; nested pool-keyed mappings are still refused. Also: the emit tuple
`(uids, weights)` is read as aligned columns, and a refusal now separates
*loading* the module from *calling* the rule. Prototyped on a fixture: 7
verdicts, 5 broken — same profile as the mapping rule. Then read eight real
weight functions to try to land a named verdict and found the shape wall above.
Then 0.7.5 shipped with `__version__` still 0.7.4 — own test caught it, CI red,
but the tag build had already uploaded before the cancel landed, so 0.7.6 exists
for the number alone and 0.7.5 needs yanking.

### 8 — the published `check` crashed on the case stubbing exists for (0.7.3, 0.7.4)
Installed 0.7.2 from PyPI into a clean 3.12 venv (not editable) and pointed it at
a repo whose `weights.py` imports `bittensor`: `AttributeError: module
'assay.check' has no attribute 'paint'` — the stub footer called a helper defined
inside one render function. Every test on this machine runs where bittensor is
installed, so nothing was ever stubbed and the branch had never executed; two CLI
subprocess tests now walk it. Then the refusal *text* was wrong: 0.7.3 told SN22
"this is the module, not the rule" when the module imported fine and the wrapper
passed one argument to a two-argument rule — decided by `"_Any" in guard`, which
matches any stubbed type used as a *return annotation*. Guard now states its own
failure mode. 254 tests, 0.7.3 + 0.7.4 both published and verified from PyPI.

### 7 — the wrapper only knew one way to call a rule (0.7.2)
Pulled the whole SN22 checkout (8 MB tarball via codeload — GitHub cloning is
dead here). `check` now imports its real module and *ranks* `weights_from_shares`
first, then failed on `TypeError: float has no len()`: the wrapper handed one
scalar to a rule that iterates a mapping. The wrapper is now chosen by signature
(dict annotation, or `.items()` in the body) and accepts a mapping or a weight
vector back. Two refusals got honest: a shape mismatch prints the rule's real
signature, and a module that constructs a stubbed dependency at import is named
as *the module* rather than blamed on arguments. 251 tests. Also learned: SN22's
`validator.py` cannot be imported at all here (builds a `Validator` at module
level, needs aiohttp/wandb/pyarrow), so "rule imports cleanly" must mean "the
file has no side effects", not "the repo is importable".

### 6 — `check` now aims at the mechanism, measured on two real subnets
Fixed the ranking: `-> str`/`-> None` penalised like `-> bool`, a `dict[...]`
return or a body building `{uid: weight}` is the strongest positive, payout
vocabulary (`reward`/`weight`/`incentive`) outranks `score`, transformation
names (`normalize*`, `format*`) lose points, print-only functions are not rules.
Re-measured on raw files pulled with `curl` (GitHub is 100+ s slow here; clone
timed out, `raw.githubusercontent.com` is instant): SN22 `format_score()` (rank
4 before) → `weights_from_shares()` rank 1; SN8 `normalize_scores()` → 
`combine_scores()`. Also `examples/real` now reports "Already 3 assay mechanisms"
and runs the leader directly instead of wrapping `Mechanism.score` in a wrapper
that would call it with a float; `--function Owner.method` disambiguates.
240 tests; shipped as **0.7.1** (tag 11:25 UTC, publish run success) and verified
from PyPI in a clean 3.13 venv: `pip install` → `assay init` → `assay run` (7
verdicts) → `assay check` on a small repo (all 7 verdicts, no self-check
refusal). That last one is the first time `check` has produced a verdict from an
installed build. The site's "Real subnet rules" page
was stale at two adapters — it now has SN22, the `check` measurement table, and
"three shapes, three verdicts"; `next build` green.
**Network note: `git push` over the default HTTP/2 hangs past 120 s from this
host and HTTP/1.1 finishes in 3 (`git -c http.version=HTTP/1.1 push`).
`git clone` times out entirely — fetch single files from
`raw.githubusercontent.com` instead, which is instant.**

**Refined 2026-12-02: most of those hangs are a credential prompt, not the
network.** A push with `-c http.version=HTTP/1.1 -c http.proxy=…7897` hung past
180 s while `curl` reached `api.github.com` on both routes in under a second.
The one thing that changed was `GIT_TERMINAL_PROMPT=0 GIT_ASKPASS=/bin/true` —
same proxy, same HTTP version — and it completed in 2 s. A background run has no
tty, so git waits forever on a prompt nobody can answer and the hang reads as a
dead network. Use the env vars first: it either pushes or prints the real error.

### 5 — SN22 reproduced, and it mostly holds
`examples/real/sn22_paid_volume.py` models `desearch-ai/subnet-22`: weight is
`perc * share_i / sum(shares)` over *verified rows* per pool, behind a binary
pass/fail verdict, with 30% to an emission-control hotkey. 6 of 7 held; the
seventh is INVALID, not PASS, because SN22 rejects copies via per-task URL
assignment and assay's opaque payloads cannot express that. Two modelling
mistakes were made and fixed in-file: assigning the burn bucket to
`max(registered_uids)` made a lazy miner "earn" 0.300, and treating contested
payloads as payable gave a copier 2.07× its target. Also fixed a report that
printed "1 scenario(s) could not be trusted" and "all scenarios held." in the
same breath (`tests/test_report_summary.py`). 234 tests pass.

### 3 — release out; output stopped contradicting itself
Verified 0.6.0 from PyPI in a clean 3.13 venv: `pip install` → `assay init` →
`assay run` works, exit 1 on 5/7 failures. Then found the one row the harness
uses to prove it is not stuck: `PASS honest_baseline … honest share >= 0.95
… 0.000`. The value is the shortfall, so the number and the sentence read as
opposites. Criterion renamed to `all-honest shortfall <= 0.05`, shipped as
0.6.1 (run 46254225937, verified again from PyPI), site + hero terminal updated
to the real numbers. Also learned: PyPI's simple page caches for 600 s, so
`pip install --upgrade` served 0.6.0 for a minute after 0.6.1 was live.

### 2 — `assay init` was broken in every published release
Walked the on-ramp as a stranger on a clean venv: `assay init my_subnet.py`
raised `KeyError: 'uid'` before writing anything. The template docstring holds
`{uid: ...}` and `cmd_init` passes it through `str.format`. Shipped in 0.4.0 and
0.4.1. Same crash confirmed inside the published 0.4.1 wheel.

Fixed the braces, then fixed the reason it shipped: there was no CLI test at
all. `tests/test_cli.py` now walks scaffold → load → run → JSON → re-render →
exit code, plus every error path and `--help` on all 11 commands (26 tests,
216 total). Also sized the verdict table's criterion column to its content — it
was truncating at 46 chars and cutting the thresholds themselves — added
`[project.urls]` (the PyPI page had zero links to the repo), and cut the sdist
from 8.9 MB to 120 KB by excluding the demo film and caches. Built 0.6.0
offline, installed it into a clean venv, re-walked the whole path.

Pushed (aa1fc0f…2ae0b11); CI green, 7/7 jobs, 3.10–3.13. Chased the release
blocker to its root in the CI logs: `invalid-publisher`, so the workflow and
the OIDC token are fine and only the PyPI-side publisher is missing. Corrected
two false statements found on the way — the changelog implied 0.6.0 had
shipped, and README's status table said "v0.6.0, published on PyPI" when the
installable version is 0.4.1. **Still blocked on the user for the upload.**

### 1 — real subnet adapters
Added `examples/real/` with two scoring rules reproduced from published subnet
code. Official template fails 3/7, ranked harmonic 4/7. Committed b00ecd0.

### 0 — bootstrap
Created this file and the cron loop. Recorded history for 30 subnets (now 2
points each). No code changes.
