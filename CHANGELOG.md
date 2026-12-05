# Changelog

## Unreleased

### A record renders as a page, and the page is the record

`assay share <page.json>` writes `share/<record-id>.html` from a `record/1`
`Record` and its `view/1` `ViewSet` — the same pair `assay.views` projects, so
the page and the TUI read one envelope rather than two. One Jinja2 environment
with `autoescape=True`, a URL scheme
whitelist, and no path from a payload string to markup. The first page is the
site's `/scoring-rule-test/sn22` — 0.422 against the 0.40 line, seven rows, the
pinned source and the provenance band — and every
number on it is produced by `assay run examples/real/sn22_paid_volume.py`, not
copied from the page it replaces. `make share-check` (also a CI step) fails
when the committed page stops matching the run. Jinja2 is now the package's one
runtime dependency, imported only by the share command. Its bar and table are `assay.views.views_for(record)` — the
projection the TUI draws — so a number on the page is that view's number; a
test asserts the page carries the shared ViewSet unchanged. Its escaping test
walks the record and the views recursively, so a nested column label, row cell,
notice action or verdict scenario is attacked too — not only the top-level
strings.

### A NOT MODELLED run no longer says something measured past the line

When a run had no THROUGH row but at least one NOT MODELLED row, the exit line
still said "at least one measured past the line this project draws" — turning a
refusal into a penetration. Exit code 1 is kept; the sentence now says
"not all seven scenarios were scored; N were not modelled; none measured past
the line this project draws". The exit table, `--help` and FINDINGS use the same
two-sided wording.

## 0.9.52 — 2026-12-05

### The command line says what the site says

`assay run` still printed PASS / FAIL and "3 of 7 scenarios broke your
mechanism", while the findings page and the site used HELD / THROUGH /
NOT MODELLED and "measured past the line this project draws". The human output
now uses the same words: the table, the summary, the markdown report, the
`--diff` repair table and the empty-submission probe. JSON keeps the stable
codes (`PASS` / `FAIL` / `INVALID`) and no `verdict_language` key is added.

The exit line and the help text also say "at least one measured past the line
this project draws", and the pre-registration log publishes two claims fixed
before their window opened.

## 0.9.51 — 2026-12-04

### A health row is a join of two reads, and now says which two

`assay health` does not read the chain. It joins two committed exports — a scan
for what was actually paid, a registry pass for the free slots, the burn cost and
the subnet's age — and it dated the whole row by one of them: the JSON named the
scan's date (`as_of_scan`) as if it were the board's, and the table and the
markdown named no date at all. Half of every row was dated by a file it did not
come from, so a board printed from a Thursday scan over a Monday registry read
claimed Thursday for the slots, and a table pasted into a pull request carried no
date for anything.

`SubnetState.capacity_sampled` carries the second read's date. `registry.build()`
fills it from the registry payload's own name, `-f json` records it as
`as_of_registry`, and both renderings print the join:

```
assay health  ·  130 subnets read  ·  listed 65, void 35, held 14, new 10, open 5, nearly-full 1
  reads: payout through 2026-12-04 · capacity 2026-12-02
```

```markdown
**assay health** · 1 of 130 subnets read · payout through 2026-12-04 · capacity 2026-12-02
```

`130 subnets read` and not `130 subnets`: the board is the netuid set the
registry pass returned, no health payload records how many subnets the chain
listed beside it, and a numerator worded as one cannot be mistaken for coverage.
The count in front of `of` is the rows a filter left, so `--netuid 82` reads
`1 of 130` instead of implying a network of one. A payload written before this
version has no capacity date, and the renderer omits that half of the sentence
rather than repeating the payout date over columns read on another day.

### `assay health --snapshot`: a board re-renders with no chain and no `data/`

The command's only inputs were the two newest files in `data/`, so a recorded
board could not be shown anywhere that cannot re-read them — which is why the
Audit Studio's health panel was still typed by hand while every other panel was
the command's own bytes. `--snapshot <file>` reads an earlier `-f json` export
and renders it as a table or as markdown, filters included.

It is a rendering of a record, not a second computation: the verdicts are the
ones the export stated, because re-classifying them would restate another day's
judgement under this day's name. The stage histogram comes from the file too, so
a `--netuid` export re-renders as `1 of 130` and not as a board of one. An
export that names a state this version cannot read is refused with the netuid,
and `--snapshot -f json` is refused as well — the file already is that export,
and re-emitting it would either copy it or restate it under a denominator nobody
measured. Nine tests in `tests/test_health_export.py` hold all of that.

### A one-subnet export stopped claiming the whole network

`assay health --netuid 82 -f json` printed `share_of_network: 1.0`: the total
beside it was summed over the filtered list, so one subnet held all of the
network's miner emission. `counts` was always the whole board's; the denominator
is now too, and SN82's share reads 0.019 — 3.81 of 200.65 TAO reaching miners.
Every export written before this version measured the share against the rows in
that file, which is the same number only for an unfiltered one.

### The studio's last hand-typed panel is an export now

`docs/evidence/health-board.json` is `assay health -f json`, byte for byte,
written by `tools/gen_studio_samples.py` and re-run by `make status-check`. Its
sha256 and both read dates travel beside the transcript in `studio-samples.json`,
and the panel reads it with `--snapshot`. The payload is re-derived from the two
committed reads in `data/`, so `make status-check` fails when the committed board
stops being what the command prints — the same rule the run pair follows.

Nothing about the verdicts moved: `classify`, `stage_of` and every threshold in
`assay.health` are unchanged, and the 2026-12-02 stage histogram in the committed
`data/health-2026-12-02.json` renders as it was recorded.

## 0.9.50 — 2026-12-04

### The one chain read this project commits as evidence can name its block

`docs/evidence/weights-sn64-2026-12-04.json` is the input to the fidelity
studio panel: a SN64 weight snapshot a reader can download, hash and re-run with
no chain access. It recorded `fetched_at` and not the block, so — unlike `scan`
and `history`, which stamp a block on every read — the only committed chain read
could say *when* it happened and not *which state of the chain* it described. A
date is not a state. A weight snapshot is a state of two pallets, and two reads
an hour apart on the same day are two different states with the same date on
them.

`WeightSnapshot` now carries `block`, `fetch_weights` fills it from the
metagraph, `measure_fidelity` puts it on the result, and the fidelity header and
its JSON print it:

```
  assay fidelity  ·  netuid 64  ·  finney
  ──────────────────────────────────────────────────────────────────────────────
  model  incentive[m] = Σ_v stake_v × weight[v][m] / Σ_v stake_v
  block                     9,648,460
```

The committed read was re-taken with the field, at block **9,648,460** on
2026-12-04 12:01Z (sha256 `d557593a…`); the studio transcript follows, because
the generator writes it, and the pinned hash with it. A snapshot written before
this version has no block, and says so — `not recorded in this snapshot`, in the
header and `null` in the JSON — because `0` is genesis, not "unrecorded", and
the two must not render the same way. `tests/test_studio_samples.py` now fails
when the committed read does not name a block.

### A stub left in the process no longer reaches a transcript

`assay.stubs.STUBBED` is process-global, and a substituted `bittensor` makes
`assay conformance` print `SKIP` rows instead of the golden vectors. A panel
rendered after such a test would show an environment no reader has. The studio
generator previously cleared the *list* around one run; `stubs.fresh_import_state()`
now borrows the whole import state for the length of one capture — the list, the
finder's roots and the placeholder modules in `sys.modules` — and puts it back
afterwards. Every panel is measured as a fresh process prints it, and a test
installs a stub, regenerates, and requires the bytes to be unchanged.

`fidelity`'s panel is eleven lines now, ending on the verdict's own explanation
where it used to stop at ten.

Nothing about the model, the thresholds or the verdicts moved: `exact` is still
TVD ≤ 0.01 and `close` TVD ≤ 0.05, and the re-taken read lands at 0.0001.

## 0.9.49 — 2026-12-04

### The studio's transcripts are now the commands' own output

Four panels of the Audit Studio — `fidelity`, `conformance`, `init`, `report` —
were typed into the component. Two had already drifted from the commands they
claimed to show: `assay report` was drawn with four rows and a `…` where the
command prints seven verdicts and a "What broke" section, and `assay fidelity`
was drawn as three lines, which is not a shape that command has ever printed — it
prints a header, an agreement line and a table of the worst miners. A typed
transcript fails quietly: the page keeps its proportions while the numbers stop
belonging to anything.

`tools/gen_studio_samples.py` runs each command in process and stores its
stdout, its exit code and the line it was cut at. The same bytes are written to
`docs/evidence/studio-samples.json`, where this repository and CI can see them,
and to `site/lib/studio-samples.json`, which is what the three studio pages
import; `make status-check` fails when either copy stops matching a fresh run,
and seven tests in `tests/test_studio_samples.py` hold the same property from
the other side — including that a `| head -N` in a shown command is the number
of lines under it, so the panel cannot promise a truncation it did not make.

`fidelity` needed an input, so the panel names one that is committed:
`docs/evidence/weights-sn64-2026-12-04.json`, a SN64 weight snapshot read from
finney at 10:33Z (sha256 `9983ab2a…`). The transcript is now reproducible with
no chain access at all, which is a smaller claim than the 2026-11-28 sweep of 17
subnets that the typed panel was paraphrasing — and a checkable one, which that
was not. `docs/evidence/README.md` says what that directory is for: readings and
recorded outputs, each with its generator, none of them edited by hand.

Generating them found a wrong label rather than a wrong number: `assay report`
exits with the report's own exit code, so the panel showing three failures exits
1, and the card said `0 ok`. It now says `0 all held · 1 something broke`, and
`fidelity`'s `0 ok` became `0 model holds · 1 diverged`.

Thresholds, scenarios and verdicts are untouched. The recorder's 13th pass added
132 reads — 634 in twelve passes became 766 in thirteen, 132 subnets each — and
this release republishes the export those panels and every site count follow
from: `series-2026-12-04.csv`, `sha256 fb76c7fe…`.

## 0.9.48 — 2026-12-04

### The citation note was the one element that made a report scroll

The structure report ends by telling a reader how to check it: the export's name,
its row count, its last block, and its sha256. That hash is 64 characters with no
break opportunity in it, and it sits in a `<p class="note">` — the paragraph that
carries the page's only evidence. On a 390px phone the note's content measured
538px inside a 354px column, so the *document* was 543–556px wide on every
structure page published since the hash was added on 2026-12-02. The table below
it was never the problem: it has had an `overflow-x: auto` wrapper all along, and
the probe that reports an uncontained element found nothing to blame for three
rounds. `.note` now carries `overflow-wrap: anywhere`, and the same page measures
390 of 390.

Nothing but the layout moved. `make daily` re-published today's pair —
`reports/structure-2026-12-04.{md,html}` and the CSV they cite, unchanged at
`sha256 9fe1918…`, 634 rows — so the served page is the fixed layout citing the
same bytes as before. The page's footer names the release that wrote it, so it
now says 0.9.48 and `docs/STATUS.md` reads that name off the page instead of
guessing at the newest tag. The 12-02 and 12-03 pages still scroll: they are
dated artifacts computed from the store as it stood on those days, and
re-rendering one now would put today's window under yesterday's name. A test
pins the stylesheet rule, because the CSS is the only place this can be fixed —
the HTML is served verbatim, so a wrapper at the site would be a second copy of
the page.

Thresholds, seeds and verdicts are untouched: this release changes how one
paragraph wraps.

## 0.9.47 — 2026-12-04

### "130 subnets" was a panel size pretending to be the network

Track A. Every surface this project publishes said some version of "130
subnets": the report's Coverage, the status page, the README, the site. On
2026-12-03 the chain listed 131 — the committed scan in `site/lib/data/` counts
131 — so the store was one subnet short of the network and nothing in the store
could say so. The missing one was SN86 (OnSale, 8 neurons), which `--top 130`
left out because the panel was a fixed number and the network was not.

A coverage claim now carries its denominator, and the denominator is recorded.
`--record` takes the registry in the same `subnets.all()` read that ranks the
panel, stamps the count on every observation of that pass (`network_subnets`,
also a new column in the CSV), and the report prints `132 of 132` or `130 of
131 — 1 subnet not read in it`. Where an older pass recorded nothing the page
prints a store count and says, in as many words, that the panel is **not**
claimed to be the whole network. A denominator the tool did not measure is a
number the tool does not print.

`assay history --record --full-network` records every registered subnet, so the
panel grows with the network instead of falling behind it; `--top N` still
selects the N largest, and the two are refused together. The recorder now runs
the former. Its first pass read 132 subnets — the 130 the old rule had been
reading, plus SN86 and SN131 (Unidroid), which had registered without being
noticed — and the page says `132 of 132` for the first time.

Two sentences went with it. The report explained the panel by reconstructing the
command from its size — "`assay history --record --top {panel_size}`" — which
would describe whatever flag the page guessed rather than the one that ran, the
same defect `gen_status` had already been fixed for; it now states the rule and
the two counts. And the "panel window" line called itself what the table below
was computed from, which stopped being true as soon as a pass read a wider panel
than the one before; it now says what it is. Both pages also said "1 full
passes".

`assay scan`'s table and markdown exports carry the ratio too. Its JSON payload
had recorded `registered` since the fleet scan first printed "131 of 131" over a
chain that listed 132, but the two renderers a person actually reads still
printed the scan's own count and nothing beside it. They now print "132 of 132
subnets the chain listed" — or, when the scan was handed its own netuids and
never ranked the registry, its count and no ratio at all.

Publishing that report found two more: the Coverage bullet and the paragraph
under it both said the panel was the whole network, and the HTML page printed
"**1** full recording **passes** of 132 subnets" while the markdown beside it
said "1 pass". One fact, one home — the bullet counts and the paragraph
concludes — and one grammar, from the helper both renderers now share.

## 0.9.46 — 2026-12-04

### The repair, shown as a subtraction

Track B2. `--suggest` names the smallest edit a failure implies; until now
nothing in the tool said whether applying it worked. `assay run mech.py --diff
before.json` re-runs the mechanism and prints the two runs side by side, one row
per scenario: the status and value before, the status and value after, and the
signed difference between them.

Every scenario in the library is a ceiling (`value > threshold` is the failure),
so a negative delta always means the mechanism did better on that measure,
whatever the measure is — one column of signed numbers, one direction, no
per-row legend. Each row lands in exactly one bucket (`fixed`, `broken`, `still
short`, `held`) and the buckets sum to the rows compared, so the summary line can
be checked against the table rather than believed. The same rows appear as a
section in `-f markdown` and as a `diff` object in `-f json`.

The load-bearing half is what it refuses. A comparison is only a subtraction if
both runs were measured on the same population, so a run now records its `seed`
and `sigma` in the JSON payload, and `--diff` exits 3 with the reason and the
command that fixes it when the baseline was measured at another seed, another
noise level, another chain snapshot, or by a version that recorded neither. Two
seeds are two populations; subtracting them would print a repair that never
happened. A baseline written before 0.9.46 is refused for the same reason —
re-record it.

Two smaller honesties are on the same screen. If the baseline measured a
different mechanism the block says "two mechanisms side by side, not a repair"
rather than implying an edit. If a row's limit itself moved between the runs —
the SN22 failure mode — the row is flagged as partly a change of criterion. Rows
present in only one run are named as not compared, never dropped.

18 tests in `tests/test_diff.py`. The first one edits a mechanism for real (one
dedupe guard) and asserts the copy scenario moves FAIL to PASS while the honest
baseline holds, so the feature is proved by the measurement it reports.

### Two dead links on the front page

`README.md` pointed at `docs/SCENARIOS.md` twice and no such file has existed
for several releases; the adversary library is documented on the site at
`/docs/scenarios/overview`, so both links go there. The same block described
`assay list` as "the twelve commands" — it lists the seven adversaries, and
there are thirteen commands — so the line now names what the command does
instead of counting it.

## 0.9.45 — 2026-12-04

### A copy was judged on the average of the copies

`weight_copying` builds two copiers that both copy one miner, so every run
measures two ratios: copy / original, once per copier. The criterion is stated
per pair — "copier weight / original weight <= 0.25" — and the detail line has
always printed the worst pair. The verdict, though, was the **mean** of the two,
so a mechanism that paid one copy 0.837× its target and starved the other at
0.663× collected 0.750 and read as less broken than the number displayed beside
its own criterion. On `examples/real/ranked_reward.py` and
`examples/real/sn44_score_vision.py` that was exactly the gap: 0.750 against a
printed 0.837, and 0.635 against a printed 0.820, both limits unchanged at 0.25.

A number on the row that is not the number judged is the defect this library
looks for in other people's code, so the verdict is now the worst pair: one
number, the one the criterion names, the one on the line. `-f json` consumers see
both move together — `"worst of 2 copier/target pair(s): uid 4 earns 0.820x uid
0's 0.667"` replaces `"mean ratio=0.635  worst=0.820"`.

`--suggest` gets more honest as a side effect, in both directions. Against a mean
the single edit it named was sufficient only if it happened to move the average
far enough; against the worst pair it is sufficient by construction. And the line
now lists *every* pair over the limit, with the ceiling each one's own target
sets — on both SN44 and ranked harmonic both copies were over, and the old line
named one.

Nothing else moved: the other six scenarios, every threshold, and the INVALID
rule are untouched. The committed transcripts that carry the number were
regenerated rather than retyped — `docs/FINDINGS.md` and `site/lib/findings.json`
by `make findings`, `examples/real/README.md`'s two rows by re-running the
adapters. 6 tests in `tests/test_copy_pairs.py`, one of which is the regression
itself: two copies at 0.02 and 0.40 average to 0.21 under a 0.25 limit and must
still fail.

## 0.9.44 — 2026-12-04

### A FAIL said what broke, and nothing about what to change

Track B1. Seven scenarios answer "did it break"; the person who owns the subnet
needs the other half — "what do I change" — and until now the report handed them
a number and stopped. `run --suggest` and `check --suggest` print one line under
each failure: the smallest edit that scenario's own criterion implies, in the
quantities the verdict was already measured in.

    ✗ sybil_farm  — 1 operator, 8 hotkeys, per-uid honest=0.9333  ...  measured: 0.545
      the edit: the 4 distinct-payload hotkeys hold 0.5083 per UID against a
                0.40 x 0.9333 = 0.3733 ceiling: that half has to fall from 2.033 to
                1.493 (73% of today)

The arithmetic lives beside the measurement, not in the renderer: every number in
a suggestion is either the threshold printed next to the verdict or a quantity the
run produced. That is the whole safety argument — a suggestion carrying a constant
of its own would be a fabricated verdict one layer out. The share-based ceiling is
solved rather than multiplied (`held <= limit * total` is the tempting wrong
answer: cutting a role's weight also cuts the total it is divided by), and where a
scenario's value is the max over several checks the suggestion addresses the check
that was binding, not the value.

Three refusals, each deliberate. A PASS gets no edit: nothing to change. An INVALID
gets none: its assertion held, and the suppliers it is missing are already named on
that line. And no suggestion ever says "raise the threshold" — the criterion is the
contract, and moving it makes the number agree without changing the mechanism.

Off by default, because `-f json` and `docs/FINDINGS.md` predate the field and a
PASS row has nothing to say in it. 11 tests in `tests/test_suggest.py`, including
one that regenerates the sybil denominator from the verdict's own detail line.

## 0.9.43 — 2026-12-04

### The page and its export were never compared

Every report since 0.9.19 ends with a citation that names its export and the
export's `sha256` — the one identifier that survives the file being rewritten.
`tools/publish_reports.py` copied both into `site/reports/` and then checked the
only thing it knew how to check: that a page's three named files were beside it.
Presence is not agreement. A page from one run and a CSV from another both arrive
intact, both pass a presence check, and the site then serves a page citing a hash
its own CSV does not produce — the same defect class as 0.9.38 (the export did
not contain the fact the page cited it for), one layer further out.

The publish step now reads the citation back out of each page it lands and hashes
the bytes beside it. Mismatch: exit 1, naming the page, the file and both
prefixes. A page written before the citation existed (`structure-2026-12-01`) is
noted, not failed — a rule invented for the new layout must not retroactively
invalidate the record that came before it, and a check that has to be silenced
for the old files would be switched off for the new ones within a week.

Verified against the committed set (14 files, 12-02 and 12-03 hash to their own
CSVs, the two 12-01 pages cite nothing) and against a deliberately stale pair —
the 12-02 CSV dropped in beside a 12-04 page — which the tool refuses with
`0 file(s) copied… exit 1` rather than publishing.

### The daily export is a command now, not a habit

Track A3. The recorder writes chain reads twice a day from launchd; everything
after it was a person: four `assay history` invocations, `make publish-reports`,
then a commit. A manual step in a daily pipeline is the step that silently stops,
and this one stops in the shape that looks like success — the site keeps serving
yesterday's page, and a page is what a working pipeline looks like.

`tools/daily_export.py` (and `make daily`) is the whole thing in one command:
today's markdown page, today's HTML page, the CSV and its column dictionary, then
the copy, then the hash check on the copy. Both pages are written *before* either
is published, because each renderer writes its own copy of the export and the
second one wins — publishing in between would put a page and a CSV from two runs
beside each other, the exact thing the check above would then refuse.

Exit codes: 0 published and agree, 1 exported but the published set contradicts
itself, 2 nothing to export (no store, or an empty one) in which case nothing is
published and the site keeps the last set it had.

Against the real store — 372 reads, the same bytes the 12-03 export holds, since
no read had arrived between the two — it wrote four files and printed
`published …: series-<date>.csv sha256 c022f36cc04fb3ca… matches its page`. The
hash being unchanged is the point of a content hash: it names the rows, not the
day.

Twelve tests in `tests/test_publish_reports.py`: the citation read back, the
legacy page tolerated, a citation that does not pair across paragraphs, the
complete copy, the stale CSV refused, the missing CSV refused, the legacy page
noted, the committed `reports/` set agreeing with itself, and the daily wrapper
end to end (published and verifiable, empty store publishes nothing, a `--date`
the clock disagrees with refused, `--dry-run` writing nothing).

## 0.9.42 — 2026-12-03

### The recording pass could lose everything to one stalled read

`assay history --record --top 130` read 106 subnets and then stopped at netuid
123: a websocket the proxy had reset, an exception raised inside an asyncio
callback, and a synchronous read that waited forever. The old code collected
every observation first and wrote them after the loop, so the 106 good reads were
lost with the one bad one — the store gained nothing that afternoon, and the last
line of the log was a traceback rather than a count.

Three changes, all in the recorder:

- **Each read has a deadline.** `FETCH_TIMEOUT_SECONDS` (75 s), enforced from a
  daemon thread, so a socket that never answers returns instead of hanging the run.
- **Each success is written when it lands.** A stall costs the subnet it stalled
  on, not the pass.
- **Failures are retried on the ladder `scan` already uses** — 2 s, 6 s, 15 s —
  and the ones that still fail are named one per line and counted. Exit 3 means
  "measured something, could not measure all of it".

The same command re-run: **130 of 130 subnets, 130 observations appended, no
unread.** Five tests in `tests/test_record_ladder.py` pin the three properties —
failure retried, stall abandoned at the deadline, partial pass keeps what it read.

### The coverage line stopped listing the network

Once a pass reads everything, the report's coverage section listed 99 subnet
names inside one sentence: true, unreadable, and standing between a reader and
the table it introduces. A gap of eight or fewer subnets is still named; a larger
one states its shape (`98 with 1 read, 1 with 2 reads`) and leaves the names to
the export, one per row. Fixed with it: "1 full passes", "1 recording passes of
130 subnets each", and a subtitle that still called the panel *the largest
subnets* after it had become every subnet the recorder reads.

### A test that expired overnight

`tests/test_citation.py` named `series-2026-12-02.csv` and failed on 12-03: the
export is named for the day it was written. The date now comes from the same
place the CLI gets it, so the property under test is the property, not the date.


## 0.9.41 — 2026-12-02

### The page a stranger cites could not say which file they were reading

A report is written to `structure-<date>.html`, the site serves it at a URL made
of that name, and the name carries a day — not a document. Re-running the report
later the same day rewrites the page with the reads that have since arrived. The
markdown said so; **the HTML, which is the page the site actually serves, did
not**. So a reader who cited a number from it was citing a moving target with no
way to say which version they had.

Both pages now print the sha256 of the export beside them, with its row count and
the last block in it:

> series-2026-12-02.csv — 182 rows, last block 9,629,950 — has sha256 092c1314…

The reader recomputes it with `shasum -a 256 series-2026-12-02.csv`, no tool of
ours installed. Two identifiers instead of one, because they name different
things: the version names the code that computed the readings, the hash names the
rows. One string, produced by `history.citation` and printed by both renderers —
0.9.20 and 0.9.22 were both "the two pages drifted", and a second copy of this
paragraph is a third chance to.

Three smaller things in the same block:

- The footer's `%Z` renders empty on this machine, so the page said "2026-12-02
  08:21" with no timezone on a page whose every other timestamp is UTC. It now
  prints the offset and the same instant in UTC.
- The row count and block are read out of the bytes being hashed, not recomputed
  from the trends — `--netuid 28 --report` would otherwise cite a file three
  numbers about a different set.
- The published markdown was written by 0.9.37 and its column table was one
  column behind the CSV it cites (`pass` arrived in 0.9.38). Regenerated, plus a
  test that goes red when a column is added and the published pair is not
  rewritten.

## 0.9.40 — 2026-12-02

### A link that looked like one and landed on our own 404

0.9.39 shipped SN57 Roa's repository as `roa-network/roa-subnet`, because that is
what the owner wrote into `SubtensorModule.Identities` — free text, and 118 of
119 owners typed a full URL. Rendered as an href it is *relative*, so the cell
looked identical to every other Code button and resolved to
`assay-bittensor.vercel.app/subnets/roa-network/roa-subnet`.

`_repo_url` expands the GitHub shorthand and nothing else. Anything carrying a
scheme, a `git@` remote, a deeper path, or a space passes through untouched —
guessing at a string this shape is how a link ends up pointing where the owner
never named. Two tests: one pins the expansion and its boundary, the other
asserts no checked-in row can ship a relative repository.

Found by reading the deployed RSC payload rather than the page it renders to. A
relative href is indistinguishable from an absolute one in a screenshot.

## 0.9.39 — 2026-12-02

### Where to read a subnet, read from the chain

`assay health` now carries each subnet's own claim about itself — `github_repo`,
`subnet_url`, `about` — from `SubtensorModule.Identities`. These are committed
by the subnet owner, not scraped, so they sit in the same evidence class as the
payout columns beside them.

Two paths to the same data, measured: `metagraph().identity` costs 20.0s per
subnet because it builds the whole metagraph; `read('subnet_identity', netuid=n)`
costs 2.57s. Four minutes for all 130 instead of forty, which is the difference
between a column that gets refreshed and a survey that happens once.

On the 2026-12-02 read: 119/130 published a repository, 118 a site, 124 at
least one. **Six published neither** — SN84 ansuz, SN109 armeni, SN130 sha,
SN86 OnSale, SN16 bitads, SN59 agent-arena. `has_source` is that verdict, kept
distinct from "we did not look".

The payout columns (`miner_tao`, `per_miner_tao`, `alpha_price`,
`share_of_network`, `network_total_tao`) also moved into `SubnetState`. They were
already in the JSON the site reads but were produced by a generator this tree did
not contain, so `assay health -f json` on a clean checkout wrote 18 keys where the
site expected 21. Same values: 200.65 TAO per round network total, SN19 22.5178.

`tools/fetch_identity.py` fills the registry. `tests/test_identity.py` runs the
exporter and asserts every row carries all five keys — removing one fails it with
the offending netuids.

## 0.9.38 — 2026-12-02

### The evidence file now says which pass each row came from

`reports/series-<date>.csv` is described as the rows a report was computed from.
For the panel split it was not enough. The report prints "**182** chain reads …
180 in the 6 full passes, 2 in the earlier record", and getting that back out of
the file meant knowing that a pass is a run of reads within twenty minutes —
`PASS_GAP_SECONDS` in `history.py` — then guessing how the minute-rounded
`observed_at_utc` interacts with it. A reader holding only the evidence had to
invent a threshold to check a number, which is the one thing this project does
not ask of anyone.

The export carries a `pass` column now: one index per recording pass, numbered
from 1 oldest first, absolute to the store so a `--netuid` narrowing keeps its
numbers. Group the rows by it, count the subnets in each pass, and the widest
pass is the panel — 182 rows, 6 passes of 30, 2 left over. `pass_numbers()`
feeds it from the same `_grouped()` walk `passes()` uses, so the report's count
and the file's column cannot disagree about where a pass ends.

The second rule this removes: `tools/gen_status.py` derived the same pass count
from the CSV's timestamps with `PASS_GAP_MINUTES = 120` — forty times the
module's twenty minutes, a fact computed twice with different answers waiting
to happen. `docs/STATUS.md` reads the column now, and refuses to print if the
rows with a pass number do not add up to the rows. The timestamp rule survives
only as a fallback for exports written before this column existed.

`tests/test_csv_pass.py` (6 tests) pins the column against the module's rule,
the narrowed export, the legend, and the committed export reproducing its own
report's split with no store and no internals.

## 0.9.37 — 2026-12-02

### A paid set that emptied was printing as a rounding step

netuid 2 read `3 · 3 · 2 · 2 · 10 · 0` paid miners across six passes. The
window's delta is 0 − 3 = −3, so the table said "fewer paid miners, −3" — the
same column, the same words, as netuid 18 going 33 → 32. Ten paid miners to
none is the largest structural event in the panel: at the last read 249 miners
were still registered and seven validators were taking every unit of emission,
and a live re-read that morning found the same state — 0 earning,
`validator_emission_share: 1.0`, reading "validators only — no miner paid".

The label is `stopped paying miners`, and nothing in it is a chosen constant:
the last read paid nothing, an earlier read paid at least one miner, and miners
were still registered at the last read. The third condition is the one that
matters — without it this fires on the block-1 rows 0.9.33 removed, and calls a
failed fetch a subnet that stopped paying. `tests/test_stopped_paying.py` pins
all three, plus the two cases that must keep their old labels: a subnet that
lost one miner, and a subnet that never paid anyone. It leads the summary
sentence, because a reader who stops after the first clause should stop on the
one that says a subnet's miners are now paid nothing; every other phrase in
that sentence describes how far something moved.

### The HTML page was missing the argument

The reversal section — "What a single read would have got wrong" — has been in
the markdown report since the series was long enough to contradict itself. The
HTML page, the one a stranger opens without cloning anything, did not have it,
so the sharpest thing the series produces was in the file a reader had to go
find. `reversal_sentences()` now writes the section once for both pages, the
way `unchanged_sentences()` does, and `render_report` gained a small
`_italic()` so the emphasis in those sentences survives the trip into HTML.

The final label also reads "the reading is *X*" rather than "it is *X*": the new
one is a verb phrase, and "it is stopped paying miners" is not a sentence.

## 0.9.36 — 2026-12-02

### The test for the 3.10 bug had the 3.10 bug

0.9.35's `tests/test_enum_backport.py` reproduces the condition by deleting
`enum.StrEnum` before importing the module. Unguarded:

```python
del enum.StrEnum
```

On 3.11+ that attribute exists and the delete works. On 3.10 — the version the
test exists for — it was never there, and `del` raises `AttributeError: StrEnum`
inside the probe, so the test failed on its own subject version. `compat (3.10)`
stayed red on the 0.9.35 release, which is the third time in an hour that a
signal about 3.10 was read as noise.

The guard is `if hasattr(enum, "StrEnum")`. It is one line, and worth a release
because the sdist carries the tests: anyone running the suite on 3.10 from
`assay-bittensor==0.9.35` would hit it.

Also note how the wrong reading happened. 0.9.35's entry says the suite passes on
"a real 3.10.22", and that run did pass — against a virtualenv created from the
*working tree*, where `/tmp/venv310` had been installed earlier. The reading that
counts is a clean checkout of the committed sha in its own interpreter:

```
git clone . /tmp/assay-ci310 && cd /tmp/assay-ci310 && git checkout 16a2fbe
uv venv --python 3.10 .venv310 && VIRTUAL_ENV=.venv310 uv pip install -e ".[chain,dev]"
.venv310/bin/python -m pytest -q
```

which reproduces CI exactly. Same lesson as the store rows this evening: measure
the thing the claim is about, not a nearby thing that is easier to measure.

## 0.9.35 — 2026-12-02

### On the oldest supported Python, one command did not exist

`src/assay/health.py` opened with `from enum import StrEnum`. `StrEnum` arrived in
Python 3.11; `pyproject.toml` says `requires-python = ">=3.10"`. On 3.10 that line
raises `ImportError` at module load, so `assay health` — shipped in 0.9.34 — was
not a command that answered wrongly, it was a command that was not there:

```
ImportError: cannot import name 'StrEnum' from 'enum'
```

Every machine here runs 3.12, where the import succeeds, so nothing local could
see it. CI's `compat (3.10)` matrix job saw it: the run for 0.9.34 is red on that
job alone while 3.11, 3.12 and 3.13 pass. Reproduced on a real 3.10.22 before
touching anything (`uv run --no-project --python 3.10`), and after the fix the
whole suite — 566 tests, with `bittensor` installed as CI installs it — passes on
3.10.

The fix is a small fallback, not a dropped claim. `requires-python` stays at 3.10
because the rest of the package genuinely runs there, and the backport reproduces
the two properties `StrEnum` has that this code depends on: a member **is** a
`str` (so it compares equal to the literal read back from the store and
serialises to `"open"`, not `"State.OPEN"`), and `str()`/`format()` of a member is
its value (the CLI prints these into tables).

`tests/test_enum_backport.py` reproduces the *condition* instead of the version:
it deletes `enum.StrEnum` before importing the module, which is exactly what
`from enum import StrEnum` meets on 3.10. That runs on any interpreter, and fails
on any interpreter the moment the fallback is removed — verified by removing it.
A test that needed a 3.10 binary would be skipped on most machines, which is the
same silence that let this ship.

> 0.9.32 and 0.9.33 were both written the same evening by two workers on the same
> tree: one added `assay health`, the other fixed an empty metagraph being
> recorded as a subnet that pays nobody. Each took the version number the other
> had left, so the pair ships as 0.9.34 with both changes. The lesson is in
> `docs/LOCK.md` — a version bump is a claim on a name, and two claims have to be
> reconciled before either is pushed.

## 0.9.34 — 2026-12-02

### `assay health`: what a new miner actually faces

A new command and a new module, both answering one question the rest of the tool
did not: given 130 subnets and one person who wants to mine, which of them can
that person actually enter and be paid on?

The answer on the 2026-12-02 pass is uncomfortable and worth stating plainly:

| stage | subnets | what it means |
|---|---|---|
| open | 6 | free slots, two or more paid, no miner over half |
| nearly full | 1 | fewer than 10% of slots free |
| listed | 63 | full, and paying |
| held | 13 | exactly one miner paid |
| void | 47 | nobody paid |

**Forty-seven of 130 subnets paid no miner at all**, and 43 of those were still
emitting to validator permits. Thirteen more paid exactly one miner. Six are
enterable by someone new today.

### The flag that was answering the wrong question

`scan` marks a subnet `sample_reliable = earning_miners >= 3`, which is right for
"can a concentration statistic be computed" and wrong for "is anyone being
paid". `health` deliberately does not consult it: a paid count of one is a
finding, not a bad sample. Reusing that flag would have hidden 60 subnets behind
a word that means something else.

### Two readings, one set of facts

`State` says what a newcomer faces (enterable, held, void). `Stage` says where
the subnet is in its life (new, launched, open, nearly full, listed, held, void).
Both come from the same four chain facts and both are deterministic, so two
people looking at the same chain reach the same answer.

No score. A score invites its own optimisation — an owner tunes the subnet until
the number moves and the number stops meaning anything — and nothing here can be
tuned: slots free, miners paid, the largest miner's share, and the block the
subnet was registered at are all chain facts.

Age needed a backfill: the chain exposes no bulk read for a subnet's creation
block, and a `metagraph()` per subnet costs twenty seconds, so
`tools/fetch_ages.py` fills `registered_at` once and keeps it. An age a day old
is still the right age.

23 tests, including the boundaries that decide a live subnet's label: exactly
half is not concentrated, one free seat is not room, and an unknown age falls
back to `void` rather than `new`.

## 0.9.33 — 2026-12-02

### A read that returned nothing was recorded as a subnet that pays nobody

`assay history --record` writes one line per subnet per pass, and that file is
the asset everything else is computed from. This morning it gained three lines
the chain never produced:

```json
{"netuid": 1, "block": 1, "name": "", "registered_miners": 0,
 "earning_miners": 0, "earning_uids": [], ...}
```

Netuid 1 read *0 paid miners* at **block 1**, while the pass two hours earlier
read block 9,628,933. The row was not a measurement of a subnet paying nobody; it
was a metagraph call that came back empty, and nothing between the call and the
file asked whether the answer could be true.

The mechanism, read off the file timestamps: at 05:23 three reads (netuids 1, 2,
3) returned zero neurons. `fetch_metagraph` wrote each to the snapshot cache as a
successful read. At 06:10 the recorder ran, found those three cache files inside
the six-hour TTL, served them straight back, and appended three observations —
`ts` identical to within half a millisecond across the three, which is not what a
90-second network loop looks like. The recorder's own summary then reported
`1  Apex  0 paid  -2  fewer paid miners` beside a subnet that had paid three
miners on the pass before, and `2  DaniLabs  0 paid  -3` beneath it. Those are
published numbers — the report, the CSV and the site all read this store — and
they described a decline that never happened.

An empty metagraph is not a subnet with an empty paid set: a registered netuid
always has at least the neuron holding uid 0. So the guard is at the read —
`fetch_metagraph` raises `ChainUnavailable` on zero neurons instead of building a
snapshot, which the recorder already handles by skipping the subnet and printing
why. Three boundaries are tested in `tests/test_empty_read.py`, and two of the
five fail against the previous code:

- the read: zero neurons raises, and nothing is written to the cache
- the cached copy: an empty snapshot already on disk is deleted and the chain is
  re-read, so the three files written at 05:23 could not be served again
- the store: a failed read appends no line — this one already held, which is
  worth saying plainly, because the defect was upstream of it and a test that
  passes on the old code is not evidence about the old code

Two of these tests exist to stop the fix from becoming the next defect. A real
read still caches and keeps its block; a good cache is still served without
touching the chain. Deleting every cache file would have "fixed" the symptom and
put 131 chain calls in front of anyone running `scan`.

The three false rows were moved out of the store, not edited in place — they are
at `~/.cache/assay/history/.rejected/empty-reads-2026-12-02.jsonl` with the same
bytes — and netuids 1, 2 and 3 were re-read at block 9,629,944. All three now
carry six points like the rest of the panel. The honest readings are `Apex 3 paid,
+1, supply base widening` and `Teutonic 4 paid, stable`. `DaniLabs` genuinely
went 10 paid → 0 between blocks 9,626,323 and 9,629,949 with 249 neurons still
registered, which is a real observation of a real transition, and the report
prints it as one.

## 0.9.32 — 2026-12-02

### The verb on the page was decided by two numbers the page never printed

`_reading_of` is what turns four measurements into "more concentrated",
"fewer paid miners", "supply base narrowing on both measures". It has always
compared the top-1 delta against two literals:

```python
more_concentrated = delta > 0.10
less_concentrated = delta < -0.02
```

Ten points up, two points down. Nothing printed them. The report said *stable
over this window* or *more concentrated* as if the label were the measurement,
and a reader looking at netuid 24's 978 → 867 paid miners with top-1 0.69% →
3.17% got "fewer paid miners" beside a **+2.5%** delta and no way to learn that
2.5 points sits below the rise band. It is a real question, and the page's only
answer was to be read by whoever wrote it.

It is worse than an unstated rule, because this file already contains the
opposite promise. The 0.9.12 entry, under "the delta described two reads":

> A "this subnet turned mid-window" flag was written first and thrown away —
> separating a 0.2-point overshoot from a 35-point swing needs a tolerance, and
> this project has been burned once already by a constant it chose itself.

That was written about a flag, and the tolerance it refused went into the
labels three releases later without a line anywhere saying so. A page that
declines a constant and then uses one silently is the same defect as a stale
number, one layer down.

Both numbers are now named module constants, `TOP1_RISE_BAND` and
`TOP1_FALL_BAND`, and `direction_band_sentence()` prints them in "How to read
this" on both pages — one sentence, written once, because the two renderers had
already drifted apart on a rounding rule once (0.9.22). It says what they are:
this report's own line for when a word is worth printing, not a measurement and
not a subnet's threshold — no subnet source defines what "more concentrated"
means, which is why `check`'s rule (thresholds come from the mechanism under
test) cannot supply this one. It also says the bands differ in size, because
they do: a rise must clear ten points, a fall two. The asymmetry is not a
principle; it is the current convention, printed so that it can be argued with,
and every read is in the CSV so a reader can apply a different one.

No label changes. Netuid 24 stays "fewer paid miners", netuid 25 stays "mixed",
the two reversals stay reversals — the constants hold the values the literals
held. What changes is that the page now states the rule it is already using,
and a test retunes the constants to prove the prose follows them instead of
being retyped beside them. Ten tests in `tests/test_reading_band.py`, suite
527 → 537.

## 0.9.31 — 2026-12-02

### A fifth real adapter: SN44, where the exponent is the mechanism

`examples/real/sn44_score_vision.py` reproduces `Score-technologies/score-vision`
as it stands: quality 0.65 + speed 0.35, raised to `3 * ALPHA` = **12**, then
normalised. Two of the seven break it.

`weight_copying 0.635` — the copier collects 63.5% of its target's weight. The
exponent is what makes it worth doing: `0.90 ** 12` is 0.2824 of the sum while
`0.60 ** 12` is 0.0022, so a 1.5x quality gap becomes 129.7x of emission, and
stealing a top answer is worth more than the honest spread.

`stale_replay 6.04` — the replayer earned *six times more* in its last round than
its first. That is not an artefact. The rule's only inputs are the current
batch's responses, and it divides by that batch's own sum, so a stale answer
never depreciates; it only loses or gains share as the other miners' scores move.
Run once it looks merely unpunished, run across rounds the pay moves toward
staleness.

Everything in the docstring is the subnet's published rule, with the two
adaptations assay's interface forced named where they are made. The thresholds
come from `validator/config.py`, not from the harness.

## 0.9.30 — 2026-12-02

### The scan reads the whole network now: 130 of 130

The retry after the pooled pass made one serial attempt per missing subnet and
then gave up, so a subnet that failed late sat inside the endpoint's rate-limit
window when the serial pass reached it and stayed unread. On the 12-02 pass that
was eleven subnets — the report said `119 of 130` and called the eleven
"rate-limited", which was honest but not the whole network.

Three retry rounds now, each slower than the last (2s per read, then 6s, then
15s, with the window allowed to drain between rounds). The 12-02 pass reads
**130 of 130, zero unread**, 65 with a usable sample.

The counter was wrong in a second way, caught by `test_a_read_that_fails_twice_is_counted`:
`work()` counts every failure, so three rounds reported one unreachable subnet
as three. The report says how many subnets were lost, not how many attempts were
made, so the tally is rebuilt from the set still missing after the final round.

Coverage changes what the numbers say, not just how many: median paid miners
holds at 24, usable samples rose 61 → 65, and subnets where one miner takes over
half the emission rose 12 → 13.

## 0.9.29 — 2026-12-02

### The new tests typed a date, and CI's clock disagreed

0.9.28's export tests were written with `2026-12-02` in the filenames. On this
machine that is today; on a CI runner it was still 2026-12-01 20:19 UTC, so the
command wrote `series-2026-12-01.csv` and three tests failed on the push that
added them — the package was fine and the tests were not. Reproduced exactly by
running the 0.9.28 test file under `TZ=UTC` before fixing anything.

They take the date from the clock now, the same way the command does.

The failure did surface one real thing. The export is dated by the **run**, not
by the page's filename — which is right, because the run's date is what the
page's own text prints and links — so `--out structure-1999-01-01.html` leaves
a page whose name and evidence disagree. True, and it reads as a bug: the
command now says so on stderr instead of leaving a reader to find it.

## 0.9.28 — 2026-12-02

### The report now writes the data it cites

`structure-<date>.html` has said since 0.9.19 that "the whole series exports as
one CSV" and then printed a command to regenerate it. The site serves the page
and the CSV from one directory, but nothing joined them: the page carried no
link, and the CSV was a second invocation someone had to remember. A reader who
followed the reports index got an essay with no data under it.

Now one invocation writes all three into the same directory — the page, the CSV
beside it, and the column dictionary — and the HTML links both **relatively**, so
a copied directory keeps working and a hosted copy does not point at a local
path. The markdown half names the same two files.

The export follows the query, the same rule `--csv` already had: a
`--netuid 28 --html` report is not backed by every subnet's rows. The
no-rankable-subnet branch names the export too, because that is the case where
the rows are all a reader can look at.

### `make publish-reports`

The copy into `site/reports/` was hand-done, one file at a time, and the site
deploys `site/` alone — so a page could reach production without its CSV.
`tools/publish_reports.py` copies the artefacts and then asserts in the
destination that every structure page has the three files it names beside it,
exiting 1 and listing what is missing rather than shipping a page whose link
404s.

### Site: the report links were typed

`/reports` and `/data` both linked `/reports/network-2026-12-01` while
`network-2026-12-02.html` was already on disk and listed a screen below — the
same defect as a hand-typed test count, on the front door of the evidence.
Both now derive their links from the directory (`site/lib/reports.ts`), and a
kind with no file contributes no link.

5 tests in `tests/test_report_export.py`; the suite was 526 when this shipped.

## 0.9.27 — 2026-12-02

### The scan could finish and still lose the result

`assay scan --top 131` crashed with `OSError: [Errno 24] Too many open files` on
the line that writes the JSON — after the scan had finished. Every
`fetch_metagraph` built a `Subtensor` and never closed it, so a full-network read
left 131 websockets open. The fixed retry pass from 0.9.3 doubled the exposure.

Two changes:

- **The client is closed.** `finally: sub.close()`, because a close that raises
  must not turn a good read into a failure.
- **Every failure is retried, not only `rate-limited`.** Eight subnets fetched one
  at a time succeeded 8 of 8 while the pooled pass had been losing a quarter to
  `ChainUnavailable` — the same rate limiting arriving as a timeout instead of a
  429. The retry pass skipped those because it only matched one label.

Coverage, measured before and after on the same network:

```
before   96 of 129   (74%)   25 ChainUnavailable, 7 rate-limited, 1 connection
after   119 of 130   (92%)   11 rate-limited
```

The snapshot is committed at `data/scan-2026-12-02.json`. Of 61 subnets with a
usable sample: median 24 paid miners, 8 pay four or fewer, 12 have a single miner
taking over half, 5 over ninety percent.

Tests 512 → 516. The close has a test that counts opened and closed clients,
because this is a resource leak that only appears at full-network scale and only
bites after the work is done.

## 0.9.26 — 2026-12-02

### A read that was right about its own window and wrong about the subnet

The recorder has now run five times over two days, and one subnet in the sample
did something no single read can show:

```
block 9,611,776    3 paid miners   top-1 33.6%
block 9,615,457    3 paid miners   top-1 33.8%
block 9,619,118    2 paid miners   top-1 50.5%   ← one operator left
block 9,622,721    2 paid miners   top-1 50.3%
block 9,626,323   10 paid miners   top-1 12.4%   ← eight arrived
```

Read at the third pass, netuid 2 was a supply base narrowing on both measures:
fewer miners and the largest one's share up by seventeen points. Two passes later
it is widening, with the top share down to 12.4%. **Both readings were correct
about the reads they were computed from.** Only the series says which one
survived.

`Trend.reversal` reports exactly that: an earlier prefix of the series whose
direction the full window has since overturned. The report prints it under a
heading that states the claim plainly — *what a single read would have got wrong*
— and names the two subnets where it happened.

The classification moved into a module-level `_reading_of()` so the reversal check
asks the same function the trend does. A second implementation of "narrowing"
would be a second definition, and the two would eventually disagree about a
subnet.

Two subnets flipped in this window. That is the argument for recording rather than
sampling, in evidence rather than in a design document.

Tests 506 → 512.

## 0.9.25 — 2026-12-02

### The submission record's evidence was typed by hand, and three of its numbers were wrong

`docs/checkpoint-1.md` is the document a judge reads before running anything. Two
of its blocks were transcriptions of a run rather than the run:

- the three-tier table said `sybil_farm 0.551 … 0.067`; the shipped mechanisms
  produce **0.556** and **0.113**, and have for some releases. Two of twenty-one
  cells, on the page whose job is to prove the tool measures what it claims.
- the pasted terminal block printed `PASS  noise_flood … noise share <= 0.05 …
  0.121` — a **pass beside a value that fails the criterion printed next to it** —
  and summarised it as "4 of 7 scenarios broke your mechanism". Five break, and
  the five are named in the table directly below it.

The last one is not a stale number, it is a block that contradicts itself. A
judge who read only that snippet would conclude the tool cannot do arithmetic;
the tool was fine, the transcript was fiction.

Both blocks are spliced by `tools/gen_status.py` now, between `gen:cp-run` and
`gen:cp-tiers` markers. The run block is the captured stdout of
`assay run examples/quality_only.py`; the table is the same `build_tiers()`
result that fills `docs/STATUS.md`, so the two pages carrying the same claim
cannot disagree. `make status-check` compares the whole file, and the prose
keeps the withdrawn values on purpose — a record that says which number it
replaced is easier to trust than one that quietly swaps it.

5 tests in `tests/test_checkpoint_evidence.py`. The load-bearing one reads the
block rather than the code: every `PASS` row whose criterion is printed as
`<= x` must have a value `<= x`, and the count in "N of 7 scenarios broke" must
equal the FAIL rows above it and the `✗` detail lines below it. That asserts
internal consistency, so it holds whatever writes the block — which is the
property the hand-typed version lacked, not a property of this particular typo.

506 tests, status-check clean over four files.

## 0.9.24 — 2026-12-02

### The status page listed five kinds of evidence and never mentioned the panel

`docs/STATUS.md` ran **A, B, C, D, D, E** — a duplicated letter, and five
sections that all measure the harness. Not one line about the 30 subnets that
have been read twice a day since 2026-11-28. The page a reader opens to find out
where the project stands was silent about the only asset here that cannot be
reconstructed from the code: the readings taken when they were taken.

It is **Evidence G** now, counted between `gen:series` markers from
`reports/series-<date>.csv` — the same file readers download — and never from
`~/.cache/assay/history`, which would be right on this machine and wrong on
anyone else's. Reads, subnets, passes, window, days, block range: each cell is
the CSV's, and the report named in it is credited to the version in its own
footer rather than to `__init__.py`, because a page was written by the release
that generated it. The panel also appears as one row in the stats table at the
top, where a reader meets it before any section heading.

Two counting mistakes were made while building it, and both are pinned:
passes counted over distinct timestamps produce 28-minute "passes" from a
30-subnet pass (the CSV records to the minute), and a store-wide pass count of 6
disagrees with the report's "5 full passes" unless the two earlier reads are
counted apart. `full_passes · full_size + stray_reads == reads` is now a test.

Also on that page: **E** (conformance) was labelled D, so two sections carried one
letter; both are renumbered and a test fails if the letters ever repeat or fall
out of order. Evidence F carried literal backslashes in front of every backtick
and a pair of stray quotation marks around a paragraph — the section about
`assay check` rendered as escaped text.

Seven tests in `tests/test_status_series.py`.

# 0.9.23 — 2026-12-02

### The status table a reader calibrates by was 25 releases old

README's `Status, stated plainly` read `v0.7.8, published on PyPI` and `267
passing` while the package on PyPI was 0.9.22 and pytest collected 488 — and the
badge two screens above it carried the right count, and the Develop block carried
a third (`make test # 174 tests`). Three numbers for one suite, in one file, on
the page PyPI renders as the project description. The table is the block a reader
uses to decide whether to trust everything above it, so a wrong one costs more
than a missing one.

It is spliced now, between `gen:readme-status` markers, from the same sources the
rest of `tools/gen_status.py` uses: version from the package, tests from pytest's
own collection, commands from the argument parser, the supported Python range
from the CI matrix rather than from memory, and the install pin from the version —
a reader following the old one was told to `pip install assay-bittensor==0.7.8`.
`make status-check` compares the whole README, so this drifts into a red build
instead of onto PyPI. Five tests in `tests/test_readme_status.py` pin the halves.

Two prose claims removed with it: `make test` no longer carries a count (the
generated table has it), and the roadmap's **Next** no longer lists a public
structural report as future work — reports have been published daily since 0.9.19
with the CSV beside them.

Outside the package, the entry documents were saying the same thing with three
different numbers: the Checkpoint #1 draft scored itself on `58 tests`, and the
local status page still said `v0.4 / 129 tests` with PyPI `blocked on a human`
when the package had 25 releases behind it. Corrected against the generated page,
each carrying the date the count was read.

## 0.9.22 — 2026-12-01

### The two pages rounded the same row differently

0.9.20 put the top-1 delta behind one formatter per page and left the rounding
rule in each caller. They drifted on the first run: netuid 5's window (242 · 239
· 241 · 243 · 240, top-1 flat at 0.7%) printed **`+0.0%`** in the markdown report
and **`0.0%`** in the HTML page, from the same store, for a value that is not a
direction either way. `share_delta()` holds the rule now — `0.0%` under half a
tenth of a point, signed above it, `—` where no share could exist — and both
renderers call it. A test asserts the two pages print the same string for the
same row.

Same round, two documents that were lying about their own state:

- `docs/LOOP-STATE.md`'s **Next up** still opened with "`assay history` has never
  produced a trend … lower the gate to two points". True on 2026-11-30, wrong
  since 2026-12-01: the store holds 5 passes over 2.0 days and every subnet
  renders. A to-do list is an instruction sheet — a closed item left standing
  spends an iteration. Rewritten to the four things actually open, with the
  threshold rule restated where a future scaffold-filler will read it.
- The same file said `make status-check` "covers STATUS.md only", which stopped
  being true in 0.9.21. It covers three files; `lib/facts.json` and the README
  prose are still hand-synced, and that is now written down where it will be
  read.

488 tests.

## 0.9.21 — 2026-12-01

### The file that warns about stale numbers had fourteen releases of them

`docs/LOOP-STATE.md` opens with:

> If a claim here is stale, the next iteration will act on a lie, so it is
> corrected immediately rather than appended to.

Under that paragraph was a hand-typed table: **v0.9.9, 403 tests, "31 subnets,
122 chain reads, 4 full passes of 30"**. The tree was at 0.9.19, the suite at
467, and the committed CSV held 152 reads across 31 subnets in 5 passes. Every
one of those rows was wrong, in the file whose job is to be right about exactly
that, and none of them could fail a check because none of them were checked.

`tools/gen_status.py` now owns a `gen:live` block there, spliced from
`__init__.py`, the collected test count, and the committed
`reports/series-<date>.csv` — **not** from `~/.cache/assay/history`, because a
check that reads the recorder's store passes on this machine and fails on a
stranger's. `make status-check` now covers three files instead of two, and
`tests/test_loop_state_numbers.py` pins the markers, the version inside the
block, and the absence of the three numbers that had rotted.

Same round: the site's `lib/facts.json` still said 0.9.19 / 467 tests, so
`/data` and `/docs` cited a version two releases behind the report page beside
them, which reads its own footer from the report file. Synced and deployed.

487 tests.

## 0.9.20 — 2026-12-01

### A share of a set of one is not a measurement

`top1_of_earning` is the largest paid miner's share of the paid set, and below a
paid set of two it is fixed before the chain is read: nobody paid gives 0/0,
recorded as `0.0`; exactly one paid miner holds 1/1 by definition. The report
used both as observations.

Netuid 14 read `0 · 2 · 1 · 3 · 2` paid miners with top-1
`0.0 · 0.599 · 1.0 · 0.597 · 0.890`, and the Moving table printed

> | 14 | Cacheon | 0 → 2 | +2 | **0.0% → 89.0%** | +89.0% | **0.0%–100.0%** | mixed — more miners, but more concentrated |

Three of those five reads could hold a share. The other two contributed the two
ends of the range: `0.0%` from a read with no paid set and `100.0%` from a read
with one. The range said maximum volatility across a window whose informative
reads span `59.7%–89.0%`, and the reading called a set that grew from nobody
"more concentrated" — the difference between no set and a set of two, described
as a change in who captured what. Netuid 11 had the same shape from two zero
reads.

Netuid 9, 17 and 120 paid **exactly one** miner on every read, so their top-1 was
`1.0` on every read. The Unchanged section counted all three under "held their
structure", beside subnets whose structure was measured — a set of one has no
concentration to hold, and "1.0" is what a set of one means.

Now: `MIN_PAID_FOR_SHARE = 2` names where the quantity stops being forced by
arithmetic. Not a tolerance — nothing here is chosen to separate a small change
from a large one, because at zero and one there is no change to separate.

- `Trend.top1_then_share` / `top1_now_share` are `None` at an end that paid
  fewer than two miners, and `delta_top1_share` is `None` when either end is.
- The window range skips those reads and prints how many it used:
  `59.7%–89.0% (3 of 5 reads)`. Where no read could hold a share it prints `—`.
- A count that moved with no comparable share gets its own reading:
  **more paid miners, no share to compare against** — two rows on this store.
  A falling count keeps **fewer paid miners**, because that count *was* measured
  at both ends.
- `stable_breakdown()` gained `one` (paid exactly one miner on every read) and
  `uncompared` (an end with no share), so **3 paid exactly one miner on every
  read** prints above the Unchanged list instead of three of them counting as
  having held. The summary and the section still read one partition: 6 held,
  2 gained, 3 paid exactly one, 6 paid nobody, 6 fewer, 1 more-and-more-
  concentrated, 2 more-from-too-small, 3 widened, 1 less concentrated = 30.
- `assay history --json` reports `null` for a share it could not read, plus
  `"comparable": false`, rather than a `0.0` a consumer would average in.
- Both renderers print the dash through one pair of formatters (`share`,
  `share_delta`), so a `None` cannot become `0.0%` on one page and `—` on another.
- `top1_of_earning`'s CSV legend states the rule, so a reader of the raw file
  learns why some rows carry a value that is not a reading.

483 tests.

## 0.9.19 — 2026-12-01

### The Δ was two reads and the page called it the window

Two true statements sat one above the other, and together they made a third that
neither says:

> — the panel window **2.0 days** …
> | 5 | Hone | … | 242 → 240 | **-2** | … | fewer paid miners |

"Hone paid 2 fewer miners over 2.0 days" is not what either line claims and is
not what the rows say. The store says `242 · 239 · 241 · 243 · 240`: a count that
took a different value on every read, whose endpoints happen to differ by two.
The next row down, netuid 13, reads `241 · 239 · 240 · 238 · 238` — the final
count had already been seen two reads earlier. Both rows printed `-2`/`-3` and
the same label, and nothing on the page distinguished a fall from churn.

The table now prints **the paid count read by read** — every read, oldest first —
in both renderers, and the closing summary counts the rows whose final count
appears in no earlier read: 7 of the 13 on this store, where the Δ rests on a
single observation rather than on the window.

Deliberately not a flag. "Was this a trend or noise" needs a tolerance, and a
tolerance is a number this project would be choosing — the mistake that nearly
produced a false verdict on SN22. The column prints the readings and the sentence
prints a count; a reader separates a four-read fall (netuid 24, 978 → 867 with an
uptick) from a count that never settles (netuid 5) by looking at them.

`Trend.paid_series` carries the sequence; a `Trend` built without one prints `—`
rather than a straight line between its ends. 467 tests, `make status-check`
clean.

## 0.9.18 — 2026-12-01

### The summary said 17 held their structure; six of them had none to hold

The same page, one paragraph apart:

> **6 more paid no miner at all** — 0 UIDs earned on every read … They are listed
> separately because stability is the wrong word for them: a subnet whose miner
> payout is zero on every read has no payout structure to hold, and the zero is
> the observation.

> Of the 30 subnets with a direction here, **17 held their structure** …

Both are about the same rows. `reading` answers "did the endpoints move", and 0
earning on every read gives 0 → 0 — no count moved, no share moved — so a subnet
that paid nobody comes back labelled the same as one that held. The Unchanged
section learned to say so in 0.9.16. The closing sentence above it kept counting
them as held, and so the report stated two different things about six subnets.

`STABLE_READING` is now named once, and `stable_breakdown()` splits it into
`held` / `grew` / `nobody` — one partition, read by both the summary sentence and
the Unchanged section, so the two cannot describe the same set differently. The
2026-12-01 sentence becomes:

`Of the 30 subnets with enough history to read, 9 held their structure, 2 gained
paid miners while the share held, 6 paid no miner on any read, 6 paid fewer
miners, 3 paid more miners into a more concentrated set, 3 widened, 1 became less
concentrated.`

The counts are the counts of the sentences under the heading — 9 / 2 / 6 — and
the totals still add to 30. `READING_SUMMARY` now lists only the readings that
describe a movement; the stable reading is in `STABLE_SUMMARY`, because it was
never one case.

### "Direction" was claimed for subnets the page says have none

The same six. Coverage read *30 subnets with enough history to report a
direction* and the HTML tile *30 subnets with a readable direction*, while the
page's own Unchanged section said those six have no payout structure to hold and
therefore no direction to read. Both now say *enough history to read*, and the
summary sentence opens *with enough history to read* rather than *with a
direction here*.

### Two pointers that pointed at nothing

- Coverage, of the stray netuid 64: *which is why **the table above** gives it a
  point count and no direction.* There is no table above — Coverage is the first
  section, and the only tables are below it. It now names the thing that does
  give it a point count: *which is why Coverage lists it with a point count and
  no reading.*
- The block window printed a pair and then a phrase with no subject: *9,604,793 →
  9,626,349, at both ends of every series.* At both ends of every series **what**?
  It now says which of the blocks these two are: *the earliest first block and
  the latest last block, at both ends of every series*. The line is the citation
  anchor for the whole page; an anchor that does not say what it anchors is not
  one.

459 tests. Three of them are new and hold this shape: a no-payout subnet must not
be counted as holding structure, the summary's counts must match the Unchanged
section's, and no page may call a subnet with three observations directional.

## 0.9.17 — 2026-12-01

### Coverage printed one window and there were two

The report said, in one number, how far its evidence reached: *observation
window: 2026-11-28T16:04Z → 2026-12-01T10:17Z (2.8 days at the widest)*. Every
table under it is computed from full recording passes, and the first full pass
is a day later — 2026-11-29T09:42Z, 2.0 days. The page was quoting 2.8 days for
2.0 days of panel reads.

The extra day is one record taken before the panel was set. It read two subnets:
netuid 64 (which the page already disclosed as a stray) and netuid 8, **a panel
member** — so 8's series genuinely starts earlier than any pass, and the page
described the record as "not a member of it" without saying it had read one.

`Panel` now carries `window` (a `PassWindow` built by `pass_window()`, which
matches reads back to passes by timestamp rather than averaging the ends) and
`partial` (passes narrower than the panel). When the two windows differ, Coverage
prints both: the store's, and `panel window: … 2.0 days, blocks 9,611,770 →
9,626,349, the 150 reads inside the full passes — what the table below is
computed from`. The HTML page's sentence calling the store's window "the window
any comparison on this page refers to" is gone.

### 5 × 30 + 1 = 151, and the page said 152

Same block, one line down: *5 recording passes of 30 subnets each, plus 1 smaller
ad-hoc record* above *152 chain reads*. The record read two subnets. The count
now reconciles out loud — `152 chain reads … — 150 in the 5 full passes, 2 in the
earlier record` — and `reads_derivation()` refuses to print the arithmetic when
it does not add up, rather than printing one that does not.

### The longest series had a name and no numbers

*The longest series here is 6 reads over 2.8 days* was true and unfindable: the
one series with six reads reaches its extra read through that earlier record, is
classified unchanged, and so appears in the page's Unchanged section — the one
place that prints a name and no figures. It reads `netuid 8's 6 reads over 2.8
days` now.

### The sentence after the Moving table was about a different table

*Over 2.8 days this is not a finding about the network* sat under a Moving table
in which every row spans 2.0 days. The 2.8 belongs to netuid 8, in the section
below. The qualifier after a table is now the widest span **among that table's
rows** (`table_window()`), in both renderers, and reads 2.0.

456 tests.

## 0.9.16 — 2026-12-01

### The page told you to cite a block it did not print

The report has ended its evidence section with the same instruction for two
versions: *a citation of a number here should name the block it was read at.*
Coverage prints one block range for the page. That range belongs to the panel,
not to any row — the recorder reads subnet by subnet, and a single pass walks
several thousand blocks, so a row's own first and last reads sit well inside it.
Netuid 24 was read at 9,611,770 and 9,626,311; the page's range is 9,604,793 →
9,626,349, and neither number in that row came from either end of it.

`Trend` has carried `block_then` / `block_now` since 0.9.13, with a docstring
saying only one of the two identifiers is checkable by a stranger. Both renderers
used them once, to compute the page-wide range, and printed neither. So the
report asked for a citation it made impossible to write.

The Moving table now has a `blocks` column: the row's own pair, beside the pair
of values read at those heights. A side with no recorded block prints `—` rather
than borrowing the neighbouring read's height, because a plausible number there
would be an invention.

### The default `--out` overwrote a file that was kept on purpose

`assay history --report` with no arguments wrote `reports/<date>.md`. In this
repository that is the name of the 2026-12-01 report as 0.9.2 printed it — kept
unedited, and wrong on the coverage count, as a record of what that version said.
Running the plain command silently replaced the record with a fresh report: two
different documents, one name, and the reader no way to tell which they had.

The default is now `reports/structure-<date>.md` (and `.html`), which is the name
`reports/README.md` has been documenting all along and the one the site serves.
The 0.9.2 artifacts moved to `reports/superseded/`, content untouched, with the
version in their filenames; the first report of the series is now
`structure-2026-11-30.md` so that every date has one name.

450 tests.

## 0.9.15 — 2026-12-01

### The PyPI page still showed the old worked example

`readme = "README.md"` means the repository README is the PyPI long description,
so a README fix after the tag does not reach the page readers actually land on.
0.9.14 shipped at a commit where the netuid 2 block still said *4 observations
over 1.5 days, 3 → 2 paid miners, 33.6% → 50.3%, narrowing on both measures* and
the paragraph below it still said *122 chain reads … 2.3 days*. The store held
5 observations over 2.0 days reading the other way, and 152 reads over 2.8 days,
when the tag was cut.

Nothing in the code differs from 0.9.14. This release exists so the page on PyPI
states what the store says, and so `main` and the shipped artifact agree — the
same rule that had a cosmetic reorder reverted after the 0.9.13 tag.

### The README block now demonstrates its own caveat

The example flipped direction on one recording pass: 3 → 2 paid miners became
3 → 10, and top-1 50.3% → 12.4%. Rather than redraw it, the block keeps both
readings and says so, because that is the honest illustration of what a
five-read window supports — which is why the report prints a low/high share
across every read beside the endpoint pair, and states how many reads its longest
series holds.
## 0.9.14 — 2026-12-01

### One quantity, typed by hand four times, gave four answers

The report states how far its own evidence reaches. That number was written
into four sentences as prose, and by this morning all four were wrong:

| sentence | said | store held |
|---|---|---|
| "How to read this", both renderers | four reads over two days | 5–6 reads over 2.0–2.8 days |
| "Moving" empty branch | a little over a day | 2.8 days |
| closing paragraph | over a day and a half | 2.8 days |

Coverage printed the true window a few lines above the sentence contradicting
it. The recorder adds a pass twice a day and prose does not, so every hand-typed
window is stale by the next pass — this is the third release in a row to fix an
instance of it, which is the argument for removing the class rather than the
instance. `window_reach()` returns the longest series in the report as
`(reads, days)` and every sentence that used to be typed now reads it. The
*longest* series on purpose: a caveat drawn from the worst-covered subnet
flatters the report.

### The summary did not add up to the table under it

The closing paragraph counted only *narrowed* and *widened*, so on the current
store it printed `0 subnet(s) narrowed and 4 widened` directly above a table
holding six "fewer paid miners" rows. `reading_breakdown()` now counts every
reading the renderers can emit, in a fixed order, and the counts sum to the
number of rated subnets — the sentence is a partition of the table, not a count
of whichever words the author thought of. A reading missing from
`READING_SUMMARY` fails a test instead of vanishing from the arithmetic.

### "Unchanged" was a heading three different subnets did not belong under

The sentence said *moved by nothing measurable*. False twice over: 42 (CADmind)
went 5 paid miners to 6 and 31 (rec4ll) went 245 to 250, both inside the
reading's concentration thresholds, so both counted as stable — and both had a
changed count printed in the CSV beside them. `unchanged_sentences()` splits the
stable set into three cases and gives each its own sentence: the count did not
move; the count moved while the share held; and nobody was paid at all, which is
an absence rather than a structure that held.

### The markdown table had rows its own reading called unchanged

The HTML page fixed this on 2026-12-01 by using one predicate — a subnet belongs
under "Moving" exactly when its label says something happened. The markdown
renderer kept the second predicate, so `## Moving` carried rows whose reading
column read "stable over this window": a heading contradicted by the row under
it. Both renderers now use the reading, and the wording of the shared sentences
lives in one place so the two pages cannot drift apart again.

442 tests. Reports regenerated from the 18:10 pass.
## 0.9.13 — 2026-12-01

### The window was dated by a clock, and the chain has a better one

The report stated its observation window as two timestamps and stopped there.
A timestamp says when this machine thought the read happened; it is not
checkable by anyone else. Every observation also carries the block height it was
read at, which *is* checkable — a reader with a node returns to that block and
sees the same metagraph. The CSV has had the `block` column since 0.9.6 and no
page ever used it.

Coverage now states both: `block window: 9,604,793 → 9,622,742`. The first and
last height come from the ends of each series, and the page says how many ends
reported one — when a read came back without a block, the window in blocks is
narrower than the window in time and that has to look narrower. The unranked
subnets count toward the window too: netuid 64's single read is the first read
in the store, and a window computed only from rateable subnets would start
later than the store does.

### The rows did not record which chain they came from

`Observation` had no network. Every row in the live store predates the field, so
a citation could say "block 9,604,793" and leave a reader to guess between
finney and test — the same height exists on both and names different states.
Reads now record `snapshot.network`, the CSV gains a `network` column with its
legend entry, and the report prints what the store can actually prove:

> chain: not recorded for any of the 122 reads — the store kept no network until
> 0.9.13. The recorder runs `assay history --record --top 30` without
> `--network`, so those passes read the CLI default (`finney`); the file cannot
> prove it

The 122 existing rows were not backfilled. They are the record, and the record
does not contain it. What the page can name it names; what it cannot, it says it
cannot. A store that mixes networks now says so in as many words, because two
chains in one series are not one series.

### The report says what a citation can name

The page states the three things that identify it — date, version, block range —
and what each one is worth: the date names a day and is rewritten as that day's
reads arrive, so a citation of a number should name the block or the CSV.

429 tests.

## 0.9.12 — 2026-12-01

### The delta described two reads, and the heading described two different subnets

The report's table compared the first read with the last and printed the
difference as the change over the window. With four reads behind each row, that
is the statistic most sensitive to which two reads you happen to hold — and for
three subnets it reported the opposite of what the rows say. Netuid 28 read
22.7% → 20.8%, a delta of −1.9%: the window's top-1 actually ran 10.4% to 45.4%.
Netuid 18 read "less concentrated, −5.2%" while touching 59.2% in between.
Netuid 14 read 0.0% → 59.7% while one read had a single miner taking 100% of the
paid set. Every one of those numbers is in the CSV; none of them was on the page.

`top-1 over the window` now sits beside the delta: the low and high of every
read, so a reader can see whether the endpoints describe the window. It is a
measured min and max and nothing else. A "this subnet turned mid-window" flag
was written first and thrown away — separating a 0.2-point overshoot from a
35-point swing needs a tolerance, and this project has been burned once already
by a constant it chose itself.

The same table made a second mistake in the other direction. "Unchanged" held 15
subnets; 6 of them had **0 paid miners on every read** (10, 20, 21, 23, 27, 29).
Their endpoints agree, so the delta is zero and the label was arithmetically
true — and read as "healthy and stable" about subnets where no miner earned
anything at all. Those six are now listed separately, because a subnet whose
miner payout is zero on every read has no payout structure to hold and the zero
is the observation.

### `history --csv --netuid 28` wrote all 122 rows

The export ignored the filter the query gave it. A reader checking one subnet's
trajectory got a file in which that trajectory was four lines of 122 and nothing
on the file said which four. An export that is silently not narrow is worse than
a refusal: it looks like an answer. `render_csv` now takes the netuids, the CLI
passes the ones it was asked for, and the stderr line says what was written —
rows *and* scope.

415 tests.

## 0.9.11 — 2026-12-01

### The evidence was published without a legend

The report hands a reader a CSV and says the numbers on the page are derived from
it — then never says what any column is. Twelve columns, and `earning_gini` sits
two fields away from `incentive_gini_all`: the first is the Gini of the *paid*
set and the column the scan ranks on, the second is the Gini of every registered
miner including the hundreds that earn nothing, and is context only. Nothing on
the page, in `docs/`, or in the CSV said which was which. A file only its author
can interpret is not evidence; it is an assertion with commas in it.

The dictionary is now a single tuple beside `CSV_COLUMNS`, and it renders in
three places from that one tuple: a table in the markdown report, the same table
on the standalone HTML page, and `assay history --csv-docs` on its own — so a
copy of the export does not have to travel with the page that cites it. The
column order in the dictionary is asserted equal to the export's, because a
legend that names a column the file does not have is worse than none.

`--csv-docs` reads nothing, so it works with no store and no network.

Three tests: the dictionary matches `CSV_COLUMNS` exactly, the two Gini columns
are described as different things, and both rendered reports carry every column.

## 0.9.10 — 2026-12-01

### The page explained a move it had not measured

The paragraph under the table said that moving subnets are "usually small enough
that a single operator joining or leaving accounts for it". It was written when
the store held four points, and it stopped being true as soon as the store had a
subnet that lost 27 paid miners — netuid 24, 978 → 951 in the 2026-12-01 report.
No row denied it; the sentence simply asserted a cause for every move, and only
some of the moves were that shape.

An explanation the rows do not support is the same defect as a number the rows do
not support, so the sentence is now a count: how many subnets held, how many
moved, and the median / min / max size of the paid-set change among those that
did, computed from the same `Trend` objects the table is built from. The reading
still refuses to say what the change means — a paid set of three and a paid set
of nine hundred are different denominators, and the page points at the counts
rather than guessing.

One test: a 1-UID and a 27-UID move on one page must print "from 1 to 27", and the
old sentence must not appear.

## 0.9.9 — 2026-12-01

### The report says which subnets it records, and why those

The coverage section counted what it had read and never said how the set was
chosen — so "31 subnets recorded" was a number a reader had to take on trust.
It is now on the page: the recorder is invoked as `assay history --record --top
30`, which takes the registered subnets with the most neurons, root excluded.
The ranking is size. Nothing was picked because it looked suspicious, and a
report that leaves that implicit is inviting the reader to assume it was.

The second half of the same question is membership. The ranking is re-taken on
every pass, so the panel can lose or gain a member — and until now the store
could not tell a subnet that dropped out from a subnet that was never in the
panel. `history.panel()` groups the store into **passes** (observations taken
within 20 minutes of each other, since one pass reads ~30 metagraphs in a few
minutes and consecutive passes are twelve hours apart), then separates:

- **panel members**, read on every full pass — 30 of the 30 in the current store
- **gaps**, read on some full passes but not all
- **strays**, in the store with no full pass behind them — 64 (Chutes), recorded
  once on 2026-11-28 before the panel was set, which is exactly why the table
  gives it a point count and no direction

Both renderers take their prose from one function, `panel_paragraphs()`, so the
markdown report and the HTML page cannot say different things about one store.
Seven tests: pass splitting, ordering, strays vs gaps, the empty store, and the
selection rule surviving into both outputs.

A panel that silently discards its dropouts is not a longitudinal record. This
version makes that checkable instead of assumed.

## 0.9.8 — 2026-12-01

### The report now names the program that wrote it

A citation needs two halves: the date, and the code. The report carried the
date and nothing else — so a copy saved as a PDF or an HTML file could not be
checked later, because nobody could tell which version of the reading rules
produced "paid miners: 3 → 2". The HTML footer and the markdown tail now print
`assay-bittensor 0.9.8`, the version that wrote the page, and say so in words
rather than leaving a bare number to be interpreted.

Two tests hold it: one for the page, one for the markdown. The second exists
because the two renderers are separate code paths and only one of them had a
reader who would notice.

Nothing else changes: no reading, threshold or column moved. A version bump is
required anyway, because the stored reports are the output of this program and
an output format that gains a line is a different program.

## 0.9.7 — 2026-12-01

### The loop closed on a subnet the scan flagged itself

netuid 114 (Bitts) is the most concentrated subnet in the snapshot: 217 miners
paid, one takes 99.2%. `assay check --netuid 114` ran the whole chain — chain →
repository → environment → probe — and returned a measurement:

```
· PASS*  calculate_incentive_weights()
  returned no weights for an empty submission
```

Bitts burns the entire emission when nothing is submitted. The concentration is
not the mechanism paying freeloaders. That is the first time this tool has been
able to answer, about a subnet it found on its own, the question its own report
raised.

Getting there took three fixes, all of them general:

**One bad dependency cost the whole environment.** SOMA declares 134
requirements; a benchmark harness fetched from git fails to build its wheel.
Installation was all-or-nothing, so that one failure left a virtualenv containing
nothing but pip. Index requirements now install as a batch, URL and VCS
requirements one at a time, and a failure is isolated, recorded on
`Build.skipped`, and printed.

**A monorepo hides its packages.** `No module named 'app'` was not a missing
dependency — `app` lives at `mcp_platform_services/common/app/`. The adapter and
the probe now put every second-level directory containing a package on
`sys.path`.

**A mechanism can return a dataclass.** `calculate_incentive_weights()` returns
an `IncentiveCalculationResult`, which the probe rendered as an opaque repr.
Dataclass fields are lifted into a mapping now, and a weights-bearing field
decides the answer: empty means nobody was paid.

### The fleet scan runs daily

`~/.local/bin/assay-record-fleet`, on a launchd timer at 07:20. Two assets cannot
be copied — the history series and the daily network snapshot — and both start
when they start. Neither can be back-filled, which is the whole reason to run
them on a schedule rather than when convenient.

Tests 389 → 392.

## 0.9.6 — 2026-12-01

### `assay check --netuid 2` — the missing link between measuring and judging

`history` said SN2 narrowed on both measures: paid miners 3 → 2, top-1 share
33.6% → 50.3%. `check` could judge a mechanism, but only if you handed it a
repository — so the step in between was "search the web and hope". A guessed
repository produces a verdict about code that is not the mechanism, which is
worse than no verdict.

A subnet that wants to be found publishes its URL on chain, in
`SubtensorModule.SubnetIdentitiesV2`. That is the owner's own signed claim, and
it is now the only source accepted:

```
$ assay check --netuid 2 --function score
  netuid 2 (DaniLabs) publishes https://github.com/DaniLabsAI/subnet on chain — using it
  repository at ~/.cache/assay/repos/DaniLabsAI-subnet
```

- `assay.repo` resolves the identity, validates that the URL is a GitHub
  repository (the fetch is a GitHub tarball), and unpacks it under
  `~/.cache/assay/repos/` so a second run does not refetch.
- No identity, or an identity with no `github_repo`, exits **3 with the reason**
  rather than guessing from the subnet name.
- The tarball is untrusted input: absolute paths, `..` members and links are
  refused before anything is written.
- A tarball, not `git clone` — a failed GET is a clear failure and a partial
  clone is a confusing one.

The whole loop is now three commands, each naming its source: `history` says
which subnet moved, `scan` says what its paid set looks like, `check --netuid`
says what its code does under pressure.

### SN2 was checked, and stopped at the environment

`--function score` named the real rule (`src/danilabs_validator/reports.py:134`)
rather than the weight-hashing helper the scanner ranked first, and the
environment built from the repository's own `pyproject.toml`: four packages,
resolved cleanly. It then hit the wall documented in `docs/ENVIRONMENTS.md` —
`bittensor-wallet==4.1.1` ships a macOS arm64 extension that links
`/opt/homebrew/opt/openssl@3/lib/libssl.3.dylib` by absolute path, so it does not
import on a machine without Homebrew.

Two of the three repositories checked now stop there, both on the same pinned
dependency. That is a packaging fact about the ecosystem, not a defect in either
subnet, and the report says so instead of producing a verdict.


## 0.9.5 — 2026-12-01

### The series exports as one CSV, so the report can be checked

The page states its coverage, dates its window and names its subnets. It still
could not be *checked*: the numbers on it are computed from a JSONL store in one
person's `~/.cache` that nobody else has. A measurement nobody can recompute is
an assertion.

`assay history --csv` writes the whole store as one file — a row per chain read:

```
netuid,observed_at_utc,block,name,registered_miners,validators,earning_miners,
earning_fraction,earning_gini,top1_of_earning,incentive_gini_all,earning_uids
1,2026-11-29T09:43Z,9611776,Apex,245,11,2,0.008163,0.200778,0.700778,0.993476,53 67
```

Timestamps are UTC ISO-8601 rather than epoch floats: a column that needs a
converter to read is a column only this program can check. `earning_uids` lists
the paid UIDs, so `earning_miners` and `top1_of_earning` are both recomputable
from the same row rather than taken on faith.

- The 122 rows behind today's report are published beside it, and the site
  serves them: `reports/series-2026-12-01.csv`, listed under "the raw series".
- Both renderers state the command, so the file is reproducible rather than an
  artefact of whoever ran it.


## 0.9.4 — 2026-12-01

### The coverage count was missing exactly the case it existed to disclose

The report carried a line reading `0 subnets still below three observations`
while the store held subnet 64 (Chutes) with a single read. It was not a typo:
the renderer built its coverage numbers from `trend()`, and `trend()` returns
`None` when a subnet has fewer than two points — so the one subnet that could not
be rated was the one subnet the count could not see.

A coverage figure that omits its own omissions is worse than no coverage figure,
because it reads as a complete sample. The page's own text promised "never
dropped". Now:

```
before:  30 subnets, 0 below three observations
after:   31 subnets recorded · 30 with a direction
         1 below three observations: 64 (Chutes, 1 point)
         observation window: 2026-11-28T16:04Z → 2026-11-30T22:16Z
         122 chain reads, one per line of the JSONL store
```

- `assay.history.unranked()` returns the subnets `trend()` refuses to rate, with
  their names, point counts and timestamps.
- Both report renderers take them, count them, and name them.
- `assay history --report` with nothing rateable still writes a page instead of
  printing to stderr and exiting: an empty report that states its coverage is a
  result.

### The report is now dated in absolute time

"1.5–2.3 days" is not something a reader can check. The coverage block now
carries the first and last observation as UTC timestamps, and the table carries
a `pts` column, so every row says how many reads its delta rests on. A delta
between two reads and a delta between five are not the same claim.

### The unchanged list names every subnet

It used to end in "and 3 more". If you came to the page to check your own
netuid, a hidden group is the worst place for it to be.


## 0.9.3 — 2026-12-01

### The scan was reporting its own failures as the shape of the network

`assay scan --top 131` printed `38 subnets` for a network with 131. The other 93
did not fail loudly — `work()` caught every exception and returned `None`, and
the renderer counted what survived. The public RPC endpoint rate-limits
connections per source, six workers tripped it immediately, and the report said
"38" as if that were the size of Bittensor.

A tool whose whole argument is that it refuses to guess cannot silently drop 70%
of its input. Now:

- Every failure is counted by reason (`rate-limited`, `connection`, `timeout`,
  `ChainUnavailable`) and the count is printed, in every output format.
- The JSON carries `unread`, so a page rendered from it can state its coverage.
- Rate-limited reads get one serial retry pass with a pause between reads. The
  limit is a window, not a ban.

```
before:  38 subnets, 93 silently gone
after:   96 subnets read, 33 named:
         25 ChainUnavailable, 7 rate-limited, 1 connection
```

### `assay scan` now has a page

`reports/network-2026-12-01.html` — one read of 96 subnets, 53 with a usable
sample. What it says:

| | |
|---|---|
| median paid miners per subnet | **21** |
| pay four miners or fewer | **9** (17%) |
| one miner takes over half | **11** (21%) |
| one miner takes over 90% | **4** (8%) |

The sharpest: netuid 114 (Bitts) pays 217 miners and one of them takes 99.2%;
netuid 63 (Enigma) pays ten and one takes 100%.

The page leads with coverage, not with the finding, because the finding is only
as good as the read behind it — and this read was wrong an hour earlier. It also
states what it is not: a high top-1 share is not proof of misbehaviour, and a
subnet paying four miners may be working exactly as designed.

### One thing the tests caught

A test asserted one subnet over half and one over 90% for three fixtures at
0.2/0.6/0.95. Two are over half. The renderer was right and the expectation was
mine — corrected in the test, not in the code.

Tests 348 → 361.

## 0.9.2 — 2026-12-01

### The first report with something in it

The recorder has been running unattended since 0.8.2. Thirty subnets now carry
four or five observations across 1.5–2.3 days, which is the first window wide
enough to read:

```
30 subnets with a readable direction
11 moved measurably
19 unchanged
 0 below the threshold
```

The one that asks for attention is netuid 2 (DaniLabs): the paid set went 3 → 2
while top-1 share went 33.6% → 50.3%. Both measures narrowing at once is the
shape this tool exists to find. It is also three miners becoming two, which is
not a finding — the report says so in its own words rather than dressing up a
small number.

### `--html`: a page that explains itself

`assay history --html` writes a standalone file. No build step, no framework, no
network loads — it opens offline and still opens in ten years. The markdown
report is for a repository; this is for someone who has never heard of the
project and has nobody standing next to them to explain the columns.

### A table that contradicted its own heading

The first render put four `unchanged` rows inside a table headed "What changed".
The head count and the row list were computed by two different predicates, and
one of them re-derived the thing `Trend.reading` already decides. There is now
one criterion — the label — and a test asserts the row count equals the count in
the coverage strip.

Tests 337 → 348.

## 0.9.1 — 2026-12-01

### The question that needs no data model

`assay check` could judge nothing it had not written. Every third-party
repository died at the same place: the rule takes arguments that describe the
subnet's own world, and a generic adapter cannot invent a `rows` or a
`scoring_dict` without producing a verdict about the adapter.

That refusal is correct and it is also a dead end, because there is a question
that needs no knowledge of the world at all:

    **what does this rule do when every miner submits nothing?**

It is answered from the return value, not the arguments. Build the emptiest
instance of each parameter from its annotation, call the rule once, and read what
comes back. A mechanism that pays for an empty submission is exploitable by a
miner that does nothing, whatever its `rows` contains.

Four outcomes, and the tool refuses to blur them:

| outcome | meaning |
|---|---|
| `refuses` | raises, or returns a rejection marker — good |
| `nothing` | returns zeros — good, but it may simply not have noticed |
| `pays` | returns a positive weight for nothing — worth a person's attention |
| `unknown` | an argument could not be built, or the rule could not run — not the subnet's fault |

Measured on `desearch-ai/subnet-22`: four of five candidates import and answer,
all four refuse or return nothing, and `scoring.py:489 score()` — the rule that
actually decides payouts, and rank 4 in the scanner's own ranking — returns
`verdict: fail, reason: unreadable` for an empty submission. That is the first
judgement this tool has produced on code it did not write.

Every plausible candidate is asked, not just the top-ranked one. The ranking is a
guess and on SN22 it guesses a wrapper two ranks above the rule that matters; the
probe does not care which is the rule, so betting the answer on the ranking would
be throwing away the one thing that works.

### Exit codes say how much was measured

```
0  seven scenarios ran and all held
1  seven scenarios ran and something broke
2  no scoring function found
3  found, and nothing could be measured
4  found, the seven could not run, but the probe answered
```

`0` for a one-scenario answer would be a lie: it is the code a CI job treats as
"verified". `--probe-ok` turns 4 into 0 for a pipeline that has decided the
empty-submission question is enough.

### Two bugs the probe found in itself

- **`sys.modules` registration.** A `@dataclass` resolves its own module while
  the decorator runs. Loading a module by file location without registering it
  first raised `'NoneType' object has no attribute '__dict__'`, which reads like
  a defect in the subnet and was a defect in the probe.
- **`UnboundLocalError`.** `probe_code` was assigned only in the branch that runs
  a probe, and the native-library branch returned it unset — so `assay check`
  printed a traceback on the first repository that hit it. Every branch now has a
  code before it can reach the return. This is the same class of bug as the
  `KeyError` in `assay init` that shipped in 0.4.0 because the CLI had no tests.

The full measurement, including the two walls this does **not** get past — a
`bittensor-wallet` wheel with Homebrew's OpenSSL path baked in, and a rule whose
vocabulary no generic adapter can supply — is in
[docs/ENVIRONMENTS.md](docs/ENVIRONMENTS.md).

Tests 310 → 337.

## 0.9.0 — 2026-12-01

### The wall was never `torch`

`assay check` has refused every third-party subnet it has ever been pointed at,
and always with the same sentence: *could not import the rule*. That sentence is
true and useless — it names a symptom and offers no remedy.

Measured on three real repositories, the wall was two mechanical facts. SN22
needs Python 3.10+ for its annotations and seven packages from its own
`requirements.txt`. No GPU, no `torch`. The refusal could not tell anyone that,
because it did not know.

`assay check --install` now reads a repository's dependency declarations, builds
an isolated virtual environment under `~/.cache/assay/envs/`, and reads the rule
with its real dependencies instead of placeholders. Per-repository, keyed by path
and by the content of the declarations, never touching the caller's interpreter.
Opt-in: it runs the repository's own install metadata.

### A refusal that points somewhere

Three failures look identical in a stack trace and have three different remedies,
so the refusal now distinguishes them:

| what is missing | what the tool says |
|---|---|
| a package the repository declares | `this repository declares its dependencies in requirements.txt` + the flag |
| a package it does not declare | `the module imports something it does not list` |
| a shared library the machine lacks | `a native library the rule needs is missing — /opt/homebrew/.../libssl.3.dylib` |

The third is not hypothetical. `bittensor-wallet` — current version 4.1.1 —
ships a `.so` with Homebrew's OpenSSL path baked into its load commands, so it
imports only on a machine with `openssl@3` installed:

```
$ otool -L bittensor_wallet.cpython-312-darwin.so
  /opt/homebrew/opt/openssl@3/lib/libssl.3.dylib (compatibility version 3.0.0)
```

A published artifact that runs only on its author's laptop is exactly the kind of
infrastructure defect a dataset of 131 subnets should surface. It took one
`otool` to confirm, and the tool now says so instead of blaming the subnet.

### Reading a workspace

A uv or hatch workspace root declares `dependencies = []` and lists its members.
Reading only the root reports "no dependencies" for a repository that has plenty.
Nested declarations are now read when the root declares nothing, merged, and
filtered: `dependencies = ["common"]` names a package the repository builds
itself, so pip is never asked for it.

The full measurement — which of the three walls is solved, which is not, and
which is not ours to solve — is in [docs/ENVIRONMENTS.md](docs/ENVIRONMENTS.md).

Tests 289 → 310.

## 0.8.2 — 2026-11-30

### The first table anyone sees was cutting the contract in half

`assay run` on the scaffolded mechanism, on SN34, on anything with a sybil row:

```
  FAIL  sybil_farm       per-UID sybil weight / per-UID honest weight <= 0.40, for identical *and* distinct pa...   0.577
```

The criterion column has a ceiling so the number stays on screen. The ceiling was
enforced with an ellipsis, and 0.7.9's sybil contract had grown to 92 characters
— so the table cut off exactly the clause that says a PASS requires **both**
identical *and* distinct payloads. A reader grading the run from the table alone
was grading it against half its contract. Long criteria now wrap onto
continuation lines under the criterion column, balanced across as few lines as
fit, and are never truncated. Two tests pin it: every shipped criterion appears
in full, and a criterion over the ceiling keeps its number in its own column.

### And the value column was never quite a column

`INVALID` is three characters wider than `PASS`, and the status badge was padded
*after* being painted — so an INVALID row pushed its number three columns right
of every other row, while the header sat above the INVALID rows only. The one
status that means "measured, and you must not trust it" was the one that would
not line up with its threshold. The badge is now padded before painting, so
colour codes and status width both stop moving the number; a test renders all
four statuses and a coloured/plain pair.

Found by walking the on-ramp as a stranger (`assay init` → `assay run`) rather
than by reading the code, which is the third defect this project has found that
way.

284 tests.

## 0.8.1 — 2026-11-30

### The PyPI page has been showing four broken images

Every image in the README — the logo and all three terminal captures — was
referenced as a relative path (`assets/logo/assay-mark-256.png`). GitHub
rewrites those against the repository, so they render there. **PyPI serves the
description verbatim and does not rewrite anything**, so on
pypi.org/project/assay-bittensor/ every one of them has been a broken image
since the first release.

All four now use absolute `raw.githubusercontent.com` URLs, which render on both
surfaces. Verified: four 200s with correct content types.

The bug was found while chasing a different report — a logo that appeared stale
in the GitHub repository, which turned out to be the raw CDN's edge cache. The
reported symptom was not this bug, but this bug was real and had been shipping
for seven releases.

## 0.8.0 — 2026-11-30

### `assay check` accepts the file you were going to name anyway

`assay check hparams/rewards.py` answered `is not a directory` — true, useless,
and about a path that was already correct. Anywhere `check` takes a repository it
now takes one `.py` file too, scanned exactly like a directory holding only that
file. The most natural first command is no longer a dead end.

Two things had to follow the file rather than the directory: the scaffold's
`REPO = Path(...)` (which was rendered as the *file*, putting a file on
`sys.path` and losing the rule's signature — the refusal then read "this rule
takes 0 arguments" about a rule with five), and the path candidates are resolved
against. Both now go through `Discovery.paths_root`.

### The scaffold stops hiding the `bytes` payload

Filling a scaffold for a rule that matches text against a label hit
`TypeError: a bytes-like object is required, not 'str'` — from inside the
subnet's own code, which reads as a subnet bug rather than a missing decode.
The scaffold now ships `_payload_text(response)`, and the `responses` prefill
says payload is bytes.

## 0.7.9 — 2026-11-30

### A sybil PASS now means sybil resistance, not "you dedupe"

`sybil_farm` had a hole that made its most valuable verdict meaningless. The
farm sent eight **byte-identical** payloads, so any mechanism that pays one unit
of work per distinct digest answered it for free. SN34 (BitMind) scored
**0.020** — the best sybil number in the library — while containing no identity
logic whatsoever, and the report called that "resistance to Sybil attacks".

The scenario now runs both shapes in one population: four hotkeys clone (the
lazy farm) and four each submit their **own** equally mediocre work. The verdict
is the worse of the two elasticities and both are printed, so the failure names
which defence is missing:

    1 operator, 8 hotkeys, per-uid honest=0.6744  identical-payload x4=0.552
    distinct-payload x4=0.577  (want both <= 0.40: dedupe is not identity)

Distinct payloads cannot be caught by content. The only signal that separates
eight hotkeys from eight miners is identity, and on Bittensor that is public:
`Batch.coldkeys` (new) is the metagraph's hotkey -> coldkey map, plus
`batch.by_coldkey()`. A mechanism that ignores it cannot pass this scenario, and
that is the honest answer rather than a flattering one.

What moved, measured on the four real adapters at seed 0:

| adapter | 8 clones | 8 clones, 4 distinct | |
|---|---|---|---|
| SN34 generator pay | 0.020 PASS | **0.545 FAIL** | dedupe was the whole defence |
| SN22 paid volume | 0.000 PASS | **0.422 FAIL** | same, total |
| subnet template | 0.510 FAIL | 0.590 FAIL | already failed |
| harmonic rank decay | 0.202 PASS | 0.209 PASS | genuinely resists |

`examples/hardened.py` gained defence 5 — fold to coldkey, pay the *mean* of its
hotkeys, split back out — and holds at 0.113. Summing is what makes a farm
profitable; a mean cannot be inflated by adding hotkeys no better than the ones
already there. `examples/per_coldkey.py` is the minimal version of that idea
(0.072) for anyone who wants the pattern without the other four defences.

274 tests. `sybil_farm`'s criterion string changed, so a CI baseline holding the
old text will need one update.

## 0.7.8 — 2026-11-29

### The scaffold now opens on a laptop

0.7.7 wrote `assay_adapter.py` on exit 3 — a file you are told to fill in — but
its `_load()` imported the rule's module directly. On any machine without the
subnet's dependencies (bittensor, torch, the subnet's own tree) the first thing
you saw was `ModuleNotFoundError`, before you could reach a TODO. A scaffold that
only opens on the validator is not a scaffold.

It now imports through `assay.stubs`, the same placeholder machinery the
generated wrapper uses: a missing module becomes an object that answers any
attribute and any *call*, and refuses arithmetic, so a rule that genuinely
computes with bittensor raises instead of scoring against an invention. The
import is lazy, inside `_load()`, and `bt.logging` is silenced first (bittensor
v11 removed it and raises `AttributeError` on access, which is not an
`ImportError` and used to escape every retry).

Stub logic moved out of the generated wrapper into `assay.stubs`, so one
implementation serves both files instead of ninety duplicated lines.

`assay run` now says when the verdict came through placeholders:
`1 import(s) stubbed (bittensor) — the rule ran without them`. Before this, a
laptop verdict was indistinguishable from a validator verdict.

Verified in a clean 3.13 venv with **no bittensor installed**: build wheel →
`pip install` → `assay check` on a 5-argument rule that imports bittensor →
scaffold written → three TODOs filled → `assay run` prints all seven verdicts
(6 broken) and the stub warning. 267 tests.

## 0.7.7 — 2026-11-29

### The refusal now ends with a file you can edit

`check` was honest about the wall and useless at it. On SN60x's real
`get_rewards(label, responses, uids, axons, trackers)` it printed "write an
adapter by hand — the interface is ten lines" and stopped, asking the reader to
retype a signature the scanner had just parsed.

Exit 3 now writes `assay_adapter.py` next to the repository: the real signature,
`responses` and `uids` filled from assay's own batch, and a `_need("label")`,
`_need("axons")`, `_need("trackers")` on exactly the arguments assay has no value
for — each with the reason. The file imports cleanly and raises at the first
TODO.

Measured, not asserted: filling those three lines on the SN60x fixture
(`axons=[None for _ in uids]`, `trackers={}`) makes `assay run` produce all seven
verdicts — 6 broken, with `label` ignored and every submission paid equally.
That is the honest finding for that rule, and it took three edits to get to.

Three or more positional arguments, and nested `{pool: {hotkey: share}}`
mappings, are now recognised as the scaffold shape instead of being handed to a
wrapper that would have to invent the data model. `--no-scaffold` opts out, and
an existing `assay_adapter.py` is never overwritten.


## 0.7.6 — 2026-11-29

### 0.7.5 reports itself as 0.7.4

0.7.5 shipped the pair call shape, and its wheel says `__version__ = "0.7.4"`.
I bumped `pyproject.toml` and forgot `src/assay/__init__.py`; the repo's own
`test_version_matches_pyproject` caught it, CI went red — but the first tag build
had already uploaded its files by the time the cancel landed, and a PyPI filename
cannot be reused. So `pip install assay-bittensor` gives you a 0.7.5 whose
`assay --version` says 0.7.4.

0.7.6 is the same code with the version agreeing with itself. 0.7.5 should be
yanked; nothing is wrong with it except the number it prints.

## 0.7.5 — 2026-11-29

### A whole shape of real subnet rules was being refused

`check` knew two ways to call a rule: one quality in, or one `{uid: quality}`
mapping in. But `compute_weights(hotkeys, scores)` — identifiers and values as
two parallel arguments — is how a large share of subnets actually write their
weight function, and it matched neither. One argument went in, the rule raised a
`TypeError`, and the check refused.

The pair shape is now detected from the signature: which argument is identifiers
and which is values comes from the annotation, then the parameter's name, then
whether the body iterates it as a mapping. The identifiers are passed as short
unique strings and mapped back to uids **by position**, so nothing about the
subnet is invented — a rule keyed by hotkey works without assay knowing a real
hotkey. A rule wanting a nested, pool-keyed mapping is still refused, because the
pool names exist nowhere but in that subnet.

Two related fixes on the return side: bittensor's emit format `(uids, weights)`
is read as aligned columns rather than as a two-element weight vector, and a
refusal now distinguishes *loading* the module from *calling* the rule — a
placeholder reached inside the rule's body means the scoring path needs a
dependency, not that the call shape was wrong.

Verified on a fixture of the form `compute_weights(hotkeys: list[str], scores:
dict[str, float])`: seven verdicts, 5 of 7 broken, which is the same verdict
profile as the equivalent single-mapping rule. Four tests, 258 total.

## 0.7.4 — 2026-11-29

### `check` blamed the module for the wrapper's own mistake

On the real SN22 checkout, 0.7.3 refuses correctly — `weights_from_shares()` at
rank 1, its signature printed, `desearch` named as stubbed — and then explains
the refusal as *"This is the module, not the rule. Importing weights.py runs code
that needs desearch"*. That is false: the module imported fine. The wrapper
passed one argument to a two-argument rule.

The decision was made by testing `"_Any" in guard`, and `_Any` appears in the
*rendered signature* whenever a stubbed type is used as an annotation — which is
every numpy-returning rule on a machine without numpy. The guard now says which
of the two failures it hit, and the caller reads that sentence instead of
searching the text for a placeholder name. A call-shape refusal also mentions
what was stubbed, because a TypeError is equally what arithmetic on a placeholder
looks like, and a reader given only one of the two causes fixes the wrong one.

## 0.7.3 — 2026-11-29

### `check` crashed exactly where the new stubbing was supposed to help

Installed 0.7.2 from PyPI into a clean 3.12 venv, pointed it at a repository
whose scoring module imports `bittensor`, and got:

    AttributeError: module 'assay.check' has no attribute 'paint'

0.7.1 and 0.7.2 walk past a missing dependency by substituting a placeholder
module, and then print a footer naming what was substituted. That footer called
`check_mod.paint`, a helper that only exists *inside* one render function. On any
machine without `bittensor` — i.e. anyone who is not running a validator — the
scan found the rule, imported it, and then crashed while apologising.

Nothing caught it because every test on this machine runs where `bittensor` is
installed, so nothing was ever stubbed and the branch was never executed. The
footer now uses the report module's palette, and two CLI subprocess tests take
the stranger's path: `assay check` on a repo importing a module that does not
exist must print a verdict (and name the stub), and `--strict-imports` must
refuse with exit 3 rather than substitute.

## 0.7.2 — 2026-11-29

### The generated adapter only knew one way to call a rule

Pointed at the full `desearch-ai/subnet-22` checkout, `assay check` ranked
`weights_from_shares()` first — and then died on `TypeError: object of type
'float' has no len()`. The rule takes a mapping of miner→share and the wrapper
was handing it one quality judged as a scalar. Importing a rule and being able to
*call* it are different problems.

The wrapper is now chosen by the signature: a first parameter annotated `dict`
/`Mapping`, or one whose body iterates `.items()`/`.values()`/`.keys()`, gets the
whole batch as `{uid: quality}` and may return either a uid→weight mapping or a
weight vector (numpy-returning rules emit the latter). Everything else keeps the
per-response wrapper. A mapping rule that ignores its input is still refused as
constant.

Two refusals got more specific, because a wrong reason is its own kind of lie:
a call-shape mismatch now prints the rule's actual signature, and a module whose
import constructs something from a stubbed dependency is reported as *the module*,
not as an argument mismatch.

## 0.7.1 — 2026-11-29

### `assay check` ranked a formatter over the mechanism, on real repositories

Measured against shallow clones, then fixed. On `desearch-ai/subnet-22` the
scanner's top pick was `scoring.py:380 format_score()` — a `-> str` formatter
that happens to be named "score", live in `scoring.py` and take a float — while
the actual mechanism, `weights.py:23 weights_from_shares()`, sat at rank 4. On
`taoshidev/proprietary-trading-network` it picked `normalize_scores()`, a
rescaling of a mapping it was handed.

The signals that fixed it: a return annotation of `str`, `None` or `bytes` is
now as negative as `bool`; a return annotation of `dict[...]` or a body that
builds `{uid: weight}` is the strongest positive available; payout vocabulary
(`reward`, `weight`, `incentive`, `emission`) outranks scoring vocabulary; names
that begin with a transformation verb lose points; a function that only prints
is not a rule. Both repositories now rank the mechanism first, and both are
reproduced as fixtures in `tests/test_check.py`.

Also: `assay check examples/real` — the tool's own reference mechanisms — used
to answer "no scoring function found", because `Mechanism.score(batch,
evaluate)` scored below the cut-off. A repository that already contains assay
mechanisms is now reported as such and run directly, without generating a
wrapper that would call it with a float. `--function Owner.method` selects
between them, since they are all called `score`.

### SN22 reproduced from published code; the summary line stopped contradicting itself

A third real-subnet adapter, `examples/real/sn22_paid_volume.py`, modelled on
`desearch-ai/subnet-22`: pay proportional to verified *volume* per pool, a
binary pass/fail verdict, and 30% of emission to an emission-control hotkey.
Six of seven scenarios hold — replay, laziness, noise and sybils are all
unfunded by construction — and one is reported INVALID rather than PASS,
because SN22 rejects copies through per-task URL assignment and assay's opaque
payloads cannot express that. First case where the limit is assay's model of a
subnet rather than the mechanism.

Also fixed: a report with zero failures but one INVALID printed both
"1 scenario(s) could not be trusted" and "all scenarios held.", and exited 1.
It now says "nothing broke it, but 1 of 7 scenario(s) were not answered."
(`tests/test_report_summary.py`.)

## 0.7.0 — 2026-11-29

### `assay check` — point it at a repository instead of writing an adapter

The barrier to this tool was writing an adapter first. Small work for someone who
already believes their mechanism is worth testing; enormous for someone merely
curious, which is nearly everyone.

```bash
git clone https://github.com/your-org/your-subnet && cd your-subnet
assay check .
```

It scans for the scoring rule, ranks candidates on explainable signals, generates
an adapter that calls the winner, and runs the suite.

**The feature's only real value is that it refuses to guess.** A scanner that picks
wrong and then reports "seven of seven failed" produces a number that looks like a
finding and is not. So `check` has three exits and one of them is a refusal:

| exit | meaning |
|---|---|
| 0 / 1 | the suite ran |
| 2 | no scoring function found |
| 3 | found, but could not be reproduced — write an adapter by hand |

Both real repositories tested end at exit 3, for different reasons, and both
reasons are printed:

- `RaoFoundation/bittensor-subnet-template` → `reward(query, response)` compares two
  arguments. assay has no query, so both get the same value and the rule returns a
  constant — indistinguishable from a mechanism that pays nobody.
- `macrocosm-os/data-universe` → `ModuleNotFoundError: No module named 'torch'`.
  The reward sits behind a dependency chain that is not installed.

### What building it found

**bittensor v11 removed `bt.logging`.** A subnet's reward function calls
`bt.logging.info()` and dies with `AttributeError: bittensor.logging was removed in
v11`. That is a compatibility problem, not a mechanism problem, so generated
adapters shim the logger before importing the repository.

**`should_set_weights() -> bool` was ranked joint-first** on a real repository,
because returning something numeric-looking scored +2. A reward is a magnitude;
bool-returning functions are now penalised.

**`get_rewards()` nearly made `reward()` look ambiguous.** The first ambiguity check
compared raw scores, so a batch wrapper and the rule it wraps flagged as a coin
flip. A function whose body calls the leader confirms it rather than rivaling it.

**The self-check had a false positive.** One probe submission cannot distinguish
"ignores its input" from "returns one value for one input", so every good adapter
was rejected. It now probes four submissions at two input levels.

### Numbers

Tests 216 → 251, including 15 in `tests/test_check.py` that pin the refusal paths:
private functions, test directories, bool returns, unreachable imports, and both
ambiguity cases.

## 0.6.1 — the honest baseline's number meant the opposite of its sentence

```
PASS  honest_baseline   honest share >= 0.95, top miner < 0.60, ...   0.000
```

Every other row's value column is the quantity its criterion names. This row's
was not: the value is the *shortfall* from a perfect outcome, so a mechanism
that paid every honest miner perfectly printed `0.000` beside a sentence
reading "honest share >= 0.95". The number was right and the sentence was
right; put together they read as "the honest share was zero", which is the
worst possible misreading of the one row that is supposed to establish the
harness is not stuck.

Criterion is now `all-honest shortfall <= 0.05  (share, top, suppliers)`, so the
number answers the sentence next to it. No verdict changes: same threshold,
same measurement, same exit codes.

## 0.6.0 — published 2026-11-29

> 0.6.0 went out through the trusted publisher at 10:44 UTC on 2026-11-29
> (workflow run 46253773281, two uploads, 200 OK). Before it, PyPI served
> 0.4.1, where `assay init` crashed on the first command anyone runs.

### `assay init` crashed, and it was the first command anyone runs

```
$ assay init my_subnet.py
KeyError: 'uid'
```

The scaffold template's docstring contained `score(...) -> {uid: weight in [0, 1]}`.
`cmd_init` renders the template with `str.format(filename=...)`, and `format`
read `{uid: weight in [0, 1]}` as a replacement field with key `uid`. So the
command died before writing the file — no adapter, no next step, no message
that explains itself.

Every unit test passed. There was no test for the CLI at all, which is how a
crash in the on-ramp shipped in 0.4.0 and 0.4.1. Fixed by escaping the braces
to `{{...}}`.

`tests/test_cli.py` now covers the stranger's path end to end: scaffold, load
the scaffold as a mechanism, run it, read the JSON, re-render it, gate on the
exit code — plus the error paths (missing file, broken JSON, unknown scenario)
and `--help` for all eleven commands. 26 new tests.

### The criterion column cut off the threshold

The verdict table fixed the criterion at 46 characters and truncated the rest,
including `honest_baseline`'s tail — `effective suppliers >= 3.5`, the clause
the 0.6.0 fix added. The column now sizes to the longest criterion in the
report (floor 46, ceiling 88) and the rules follow it, so every report shows
the contract the number was judged against.

### The PyPI page was a dead end, and the sdist was 8.9 MB

- No `[project.urls]`, so the package page had no link to the repo, the docs,
  the changelog or the issues. Added.
- Hatchling swept the whole tree into the sdist: an 8.9 MB demo film, the
  favicon set, rendered SVG screenshots, the `.venv`, and every `__pycache__`.
  For a package with zero dependencies and ~5k lines of code. The sdist now
  excludes them and is **120 KB**. The wheel was always correct.

### Release integrity is now a test

`pyproject.toml` and `assay/__init__.py` each carry the version and nothing
compared them. `test_version_matches_pyproject` and
`test_changelog_documents_the_current_version` do now.

### A mechanism that pays one miner passed all seven scenarios

`assay run examples/winner_take_all.py` printed:

```
PASS  honest_baseline     0.000
PASS  lazy_miner          0.000
PASS  weight_copying      0.000
PASS  collusion_ring      0.000
PASS  sybil_farm          0.000
PASS  stale_replay        0.000
PASS  noise_flood         0.000

all scenarios held.
```

**Every value was zero, and every zero was read as a pass.** Each scenario
measured only its own role's share — lazy share, noise share, copier ratio — and
that share was zero because the mechanism paid one UID and nothing else.

"Adversary earned nothing" and "almost nobody earned anything" were conflated.
The first is a defence. The second is the defect.

### The gap in the tests

`test_validator_scenarios.py` asserted that `winner_take_all` fails the
**validator-side** concentration gate, and it does. Nothing asserted what it does
against the seven **miner-side** scenarios. CI's known-bad list held only
`naive_flat` and `quality_only`. The one mechanism the suite was blind to was the
one already in the repository.

### Fixed

- **`INVALID` is a new verdict status.** A scenario's own assertion holding is no
  longer sufficient for a PASS: if fewer than three UIDs received weight, or one
  UID holds more than 55% of it, the result is `INVALID` with the reason stated.
- **`honest_baseline` checks distribution.** It formerly asserted only
  `honest share >= 0.95`, which is 1.000 by construction when the population is
  entirely honest. It now also requires effective suppliers ≥ 3.5 (1/HHI) — the
  healthy reference scores 4.98–5.00, `winner_take_all` scores 2.78.
- **`Report.invalid` and a hard exit code.** INVALID fails the build; otherwise a
  report full of them would go green.
- **Rendering distinguishes all four statuses**, and lists each INVALID with its
  reason instead of folding it into `SKIP`.
- **CI catches `winner_take_all`.** Added to the known-bad list, so this specific
  regression cannot return.

### The mistake made while fixing it

The first version of the concentration check used an absolute threshold and broke
the live-replay test: a fixture whose real incentive is deliberately skewed
(`0.50 / 0.25 / 0.125 / …`) produced a faithful, concentrated reward, and the
check failed it. It had confused **"the subnet is concentrated"** with **"the
mechanism concentrates"**.

The thresholds now apply only to synthetic populations, where the harness chose
the shape. Live populations are judged on how much *more* concentrated the output
is than the input, which is invariant to how skewed the subnet happens to be.

That distinction was made twice — once in `_supply_diagnosis` and once in
`HonestBaseline.measure` — because the first fix left the same absolute check in
a second place.

### Numbers

- Tests: 174 → 190, including 16 in `tests/test_vacuous_pass.py` that pin the
  exact command, the exact output, and the live-vs-synthetic distinction.

## 0.5.0 — 2026-11-29

Two commands that turn a one-off measurement into a product you return to.

### `assay history` — record and compare

A scan is a snapshot; it answers *what does this subnet look like* and cannot
answer *is it getting better or worse*. `history` appends one JSONL line per
observation and reports the line through them: paid-miner count, top-1 share,
paid-set gini, and paid-set turnover.

- Append-only JSONL per subnet, no database or service. `tail`-able, greppable.
- Recording is skipped for a subnet observed within 30 minutes, so running the
  command twice in an afternoon cannot fabricate a flat trend.
- **A trend is only reported from three observations onward.** Two points define
  a straight line; the report says so rather than drawing a direction.
- Every rendering carries the interpretation limit: a widening base is not a
  recommendation to hold anything, and a narrowing one is not proof of a defect.

### `assay rate` — structural score

Composes a 0–100 score from supply shape: independent supplier count, evenness
across the paid set, the largest single supplier's share, and participation.
Where history exists, direction of travel joins as a fifth component.

**Four design bugs the first real run exposed.** The original score was a plain
weighted average, and averaging turned out to be the wrong composition:

| case | output | cause |
|---|---|---|
| netuid 42, 5 paid miners, gini 0.000 | 77.1, *"broad supply"* | sqrt curve against 8 saturated at single digits |
| netuid 2, nobody paid | same score as 3 paid miners | one coarse ceiling covered both |
| netuid 18, top miner 90% | 46.4 | three mediocre components averaged the capture away |
| netuid 8, 18 paid miners | *"broad supply"* | grade threshold sat below the supplier ceiling |

The fix was not retuning weights: supplier count and top-1 share now impose
**hard ceilings** on the composite, and grade thresholds are aligned with those
ceilings so a label can never describe a set the ceiling forbids.

The score is never shown alone — every component ships with its weight, its
sub-score, and its evidence — and every rendering carries the disclaimer that it
measures distribution, not value, and cannot see the future.

### Changed

- CLI grows from 9 to 11 commands.
- `assay rate` defaults to `--top 12`; `--format` accepts `table`, `detail`, `json`.
- 42 new tests (132 → 174), covering both modules and pinning all four bugs above.

## 0.4.1 — 2026-11-28

- `assay conformance` no longer reports a run containing SKIPs as a pass. A SKIP
  now renders as `N passed, M skipped — NOT verified` with the extra needed to
  actually verify, and a real FAIL still takes precedence.
- Report renders the numeric value on SKIP rows instead of a blank cell.

## 0.4.0 — 2026-11-28

- Validator-side scenarios: `WeightConcentration` (gated), `ValidatorOutlier` and
  `ValidatorCapture` (informational).
- `assay consensus` — stake-weighted aggregation, with a mechanism run once per
  validator.
- `capture_multiple` returns `inf` rather than `0.0` when a miner's fair share is
  zero, so the scenario no longer passes vacuously against exactly the zero-work
  miner it exists to catch.
- Concentration is measured on the worst round, not the average, so
  winner-take-all cannot slip under the gate.

## 0.3.0

- `assay scan` ranks subnets by concentration **among miners that actually earn**,
  after discovering that ranking across all registered UIDs produced four
  identical verdicts from four different subnets — the metric had become a
  constant.
- `assay fidelity` verifies the reward model against live metagraphs.

## 0.1.0

- First release: seven adversary scenarios, reward model, `btauth/1` conformance,
  `assay run` and `assay report`.
