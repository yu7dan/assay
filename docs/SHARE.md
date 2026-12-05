# Share — one record, one page

`assay share` turns a record into a static HTML page. The record is the input
and the page is the output: nothing is fetched, nothing is measured, no build
step and no JavaScript. The page is what the site's `/scoring-rule-test/sn22`
will be made of, instead of a second hand-written version of the same numbers.

```bash
assay share share/records/sn22-scoring-rule-test.json
# → wrote share/sn22-scoring-rule-test.html

assay share <page.json> --out page.html     # choose the file
assay share <page.json> --fragment          # body only, for embedding
```

Exit `0` when a page was written, `2` when the file was refused or could not be
read. A refusal names the field.

## What the input is

There is no record or view type in `src/assay/share/`. `assay.records` owns
both — the `record/1` envelope and the `view/1` vocabulary (`Table`, `Source`,
`Bar`, `Diff`, `Notice`). The projection between them is
`assay.views.views_for(record) -> ViewSet`, owned by the TUI work (omp) and
shared by both surfaces:

```
Record → assay.views.views_for(record) → ViewSet
                                          ├── TUI (terminal)
                                          └── share.render(views, ...) → HTML
```

That is the same-source rule: the page and the pane read the same `ViewSet`,
so `0.422` on the page and `0.422` in the terminal are one field, not two
renderings of a number that was copied.

Share's entry point is deliberately `render(views: ViewSet, ...)`. It does not
project a record, and it does not fall back to its own projection: two
projections is exactly the drift the split exists to prevent. `views_for` is
not in this tree yet, so `assay share` on a **bare** record is refused by name;
the SN22 page is saved with its view set (the fixture path), and the generator
switches its first two views to `views_for` when that function lands.

A page file is either a bundle or a bare record:

```jsonc
{"record": { /* record/1, digest included */ },
 "views":  {"version": "view/1", "views": [ {"type": "bar", ...}, ... ]}}
```

```jsonc
{ /* record/1 */ }
```

A **bundle** renders exactly the views it carries, which is how a page gets its
pinned source: it is a `Notice`/`Source` view, not
payload fields, and not a second record shape. `SourceView.lines` carries the
excerpt text, so the page opens offline without the repository.

A bare record is handed to `assay.views.views_for` once that module exists. It
is not in this tree yet, so a bare record is refused rather than projected
here.

Only the record is decoded by `record/1`: digest, schema version, unknown
fields, payload/kind agreement all checked. The view encoding is decoded just
as strictly (unknown field, wrong type, missing field), and a link's scheme is
whitelisted at that moment — `http`, `https`, or a relative path;
`javascript:`, `data:`, `file:`, `mailto:` and protocol-relative `//host` are
refused by name.

## What a page is

Five view types, and only five. The templates (`src/assay/share/templates/`)
draw them and know nothing about payloads. `Page` adds only the three pieces
of chrome a header needs — crumb, headline, lede — and every one of them can be
supplied or derived: the headline from the bar (`0.422 vs 0.40 → THROUGH` is
the bar's value, threshold and status), the crumb and the date from the record.
A title cannot disagree with the drawing it introduces.

Jinja2 runs with `autoescape=True` and `StrictUndefined`. There is no `|safe`
anywhere, and a test fails if one appears. A subnet name, a scenario title, a
line of someone's source, a plugin's sentence — all of it is data. A page
carrying `<script>alert(1)</script>` in every free string field renders that
text, escaped (a test replaces every such field and counts).

The standalone page loads nothing from the network: no `<script>`, no `<link>`,
no `<img>`. It uses the system font stack, carries its own scoped `.share-*`
styles, and honours `prefers-color-scheme`. `--fragment` emits the same body and
styles without `<html>`/`<head>`, for a host page that already has a shell.

## What the tests hold

* the escaping test walks the record and the views **recursively**, so a column
  label, a row cell, a notice action, a diff row or a verdict's scenario is
  attacked too — not only top-level strings; closed vocabularies, hashes and
  timestamps are kept because replacing them would fail validation first;
* every replaced field arrives escaped (no raw `<script`), and a synthetic page
  with all five view types is attacked as well;
* the scheme whitelist is a whitelist: `http`, `https`, relative; `javascript:`,
  `data:`, `file:`, `mailto:` and `//host` are each a rejection test;
* the page loads nothing (no `<script>`, `<link>`, `<img>`);
* every number on the run table is one of the record's, and the record's
  verdicts are the run's, field for field;
* a non-UTF-8 page is a refusal with a message and exit 2, not a traceback.

## The first page

`share/sn22-scoring-rule-test.html` — SN22 (DEsearch, former) paid-volume.
Headline `0.422 vs 0.40 → THROUGH`, one bar, seven rows with their own lines,
the pinned source, provenance and three limits on what the page claims.

Nothing numeric is typed. `tools/gen_share.py`:

* runs `examples/real/sn22_paid_volume.py` in process (`-f json --suggest`) and
  builds a `run` record from it: values, thresholds, statuses, details and
  suggestions;
* takes each row's "what it asks" from that scenario's own title in
  `assay.scenarios`;
* hashes the adapter for the provenance band, and pins the upstream commit;
* builds the `BarView` from that record's `sybil_farm` row;
* pins the source excerpt as a `SourceView` (line 50 highlighted, the one that
  pays per UID).

One thing is deliberately *not* derived, and the page says so: the line `0.40`
is this project's choice, not a reading from the subnet. Everything else is
regenerable from `examples/real/sn22_paid_volume.py` at the pinned commit — a
page with a hand-typed number is a page a reviewer cannot check.

`make share` rewrites the page file and the HTML; `make share-check` (and the
CI step of the same name) fails when a committed page no longer matches the
run. `make share-check` is also in `make status-check`. `assay share` on the
saved page file reproduces the committed HTML byte for byte.

## Site migration (planned, not deployed)

> **Paused 2026-12-06 by the owner.** Website work is parked for now; this is
> the plan to pick up later, not a scheduled change. Share itself — the command
> and the HTML — ships independently of it.

Today the page exists twice: `site/app/scoring-rule-test/sn22/page.tsx` and
`site/components/scoring-rule-test.tsx`, with the seven rows, the source
excerpt typed into the component, and a slider that moves the line in the
browser.

Target: the site serves the share page and owns none of its numbers.

1. `make share` in the assay repo produces `share/sn22-scoring-rule-test.html`
   (standalone) and, with `assay share … --fragment`, the embeddable body.
2. The site copies the fragment into `site/public/share/` in the site PR that
   moves the route — the same "generated artefact is published, not retyped"
   rule as `reports/`.
3. `app/scoring-rule-test/sn22/page.tsx` becomes a server component that reads
   that fragment at build time and renders it inside the existing
   `SiteNav`/`SiteFooter` shell (`dangerouslySetInnerHTML`). That is safe
   because the fragment is produced by an autoescaping renderer and a test
   asserts it contains no `<script>`; a route handler like
   `app/reports/[slug]/route.ts` is the fallback if a nested shell is rejected.
4. Delete `site/components/scoring-rule-test.tsx` (it is used only by this
   page) and the page's `SOURCE` constant and inline styles.
5. Keep the landing page, `/docs/**`, `/subnets/**`, `/reports/**`, `/prereg`,
   `/changes` (its link to this page keeps working), `/owner` (the CTA target)
   and `/tools/check`. They are hand-written pages about other things; v1 moves
   only pages that are a rendering of one record.

Risks, stated:

* the slider goes. The static page shows the default line and says the line is
  the project's choice. If the interaction is worth keeping, it becomes a small
  client wrapper that takes the measured value from props and re-renders only
  the status — the measurement still does not move.
* the site's `metadata` title/description are the host page's job; the share
  page carries its own `<title>` (`eyebrow — headline`) for the offline copy.
* one page moves in v1. `/subnets`, `/changes` and the docs stay hand-written
  until they have records to render.

## Remaining work

* switch `tools/gen_share.py` to `assay.views.views_for` for the bar and the
  seven-row table once omp's `views.py` merges; until then those two views are
  built in the generator from the record's own verdicts (the fixture path).
* the site route itself (step 3 above) is the next change, on a site branch,
  once this page is merged.
