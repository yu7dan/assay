"""Render a history report as a standalone page.

The markdown report is for a repository: it renders on GitHub and can be read in
a terminal. This is for a person who has never heard of the project — it has to
explain what was measured, what the columns mean, and what the numbers do *not*
say, without anyone standing next to it.

Deliberately one file, no build step, no framework. A page that needs a toolchain
to regenerate will stop being regenerated. This one is `assay history --html` and
a path.

Type is set in the system stack and the palette is the furnace mark's: charcoal,
paper, one orange. Nothing here loads from a network, so the file works offline
and in ten years.
"""
from __future__ import annotations

import html
import re
from typing import Sequence

from . import __version__
from .history import (
    CSV_COLUMN_DOCS,
    STABLE_READING,
    STOPPED_PAYING,
    Panel,
    Trend,
    Unranked,
    _full_passes,
    _iso_utc,
    moved_spread,
    unfresh_sentence,
    panel_paragraphs,
    panel_window_sentence,
    reads_derivation,
    unchanged_sentences,
    stopped_paying_sentence,
    direction_band_sentence,
    reading_breakdown_sentence,
    REVERSAL_CLOSING,
    REVERSAL_HEADING,
    REVERSAL_INTRO,
    reversal_sentences,
    table_window,
    window_blocks,
    window_reach,
    longest_series,
    share,
    share_delta,
)

#: Reading → (label, tone). The tone drives the colour, and the label is what a
#: reader sees. Kept short: a table cell is not a paragraph.
READINGS: dict[str, tuple[str, str]] = {
    STOPPED_PAYING: ("stopped paying", "bad"),
    "supply base narrowing on both measures": ("narrowing, both measures", "bad"),
    "supply base narrowing": ("narrowing", "bad"),
    "fewer paid miners": ("fewer paid miners", "warn"),
    "more concentrated": ("more concentrated", "warn"),
    "mixed — more miners, but more concentrated": ("more miners, more concentrated", "warn"),
    "more paid miners, no share to compare against": ("more miners, no share to compare", "flat"),
    "supply base widening": ("widening", "good"),
    "less concentrated": ("less concentrated", "good"),
    "stable over this window": ("unchanged", "flat"),
}

CSS = """
:root {
  --ink: #17172a;
  --paper: #fdfcfa;
  --rule: #e6e2da;
  --muted: #6f6c66;
  --accent: #e44a0a;
  --bad: #b3261e;
  --warn: #8a6100;
  --good: #1c6b3c;
  --flat: #6f6c66;
}
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body {
  margin: 0;
  background: var(--paper);
  color: var(--ink);
  font: 16px/1.6 -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif;
  font-feature-settings: "tnum" 1;
}
.wrap { max-width: 1080px; margin: 0 auto; padding: 56px 24px 96px; }
header { border-bottom: 2px solid var(--ink); padding-bottom: 24px; margin-bottom: 40px; }
.eyebrow {
  font: 11px/1.4 ui-monospace, SFMono-Regular, Menlo, monospace;
  letter-spacing: .14em; text-transform: uppercase; color: var(--accent); margin: 0 0 14px;
}
h1 { font-size: clamp(30px, 4.4vw, 46px); line-height: 1.08; letter-spacing: -.03em; margin: 0 0 16px; }
h2 { font-size: 22px; letter-spacing: -.02em; margin: 56px 0 6px; }
h2:first-of-type { margin-top: 40px; }
.lede { font-size: 18px; color: #3d3b45; margin: 0; max-width: 60ch; }
/* `overflow-wrap` is not decoration: the citation note carries a 64-character
   sha256, and an unbroken token makes the whole page wider than a phone screen
   (556px of document at a 390px viewport on every structure page published
   since the hash was added). The table has its own scroll wrapper; this is the
   one element that made the *document* scroll. */
.note { color: var(--muted); font-size: 14px; margin: 10px 0 0; max-width: 68ch; overflow-wrap: anywhere; }
code {
  font: .88em ui-monospace, SFMono-Regular, Menlo, monospace;
  background: #f1eee8; padding: .08em .34em; border-radius: 3px;
}
.stats { display: flex; flex-wrap: wrap; gap: 40px; margin: 32px 0 8px; padding: 0; list-style: none; }
.stats li { min-width: 132px; }
.stats b { display: block; font-size: 34px; line-height: 1; letter-spacing: -.03em; }
.stats span { display: block; font-size: 12px; color: var(--muted); margin-top: 8px; }
table { width: 100%; border-collapse: collapse; margin-top: 16px; font-size: 14px; }
th, td { text-align: left; padding: 9px 10px; border-bottom: 1px solid var(--rule); }
th {
  font: 10px/1.4 ui-monospace, SFMono-Regular, Menlo, monospace;
  letter-spacing: .1em; text-transform: uppercase; color: var(--muted);
  border-bottom: 1px solid var(--ink); white-space: nowrap;
}
td.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
/* A sequence of readings, not one figure: quieter than the cells it explains,
   and the same width whether a subnet was read four times or six. */
td.trail { color: var(--muted); font-size: 13px; }
tr.moved td { background: #fdf6f2; }
.tag {
  display: inline-block; font: 10px/1.7 ui-monospace, monospace;
  letter-spacing: .06em; text-transform: uppercase; padding: 1px 7px; border-radius: 2px;
  white-space: nowrap;
}
.tag.bad { background: #fbe9e7; color: var(--bad); }
.tag.warn { background: #fdf3dc; color: var(--warn); }
.tag.good { background: #e8f4ec; color: var(--good); }
.tag.flat { background: #f0eee9; color: var(--flat); }
.scroll { overflow-x: auto; }
footer { margin-top: 64px; padding-top: 24px; border-top: 1px solid var(--rule); color: var(--muted); font-size: 13px; }
footer p { max-width: 68ch; }
a { color: var(--accent); }
@media (max-width: 560px) {
  .wrap { padding: 32px 18px 64px; }
  .stats { gap: 24px; }
  .stats b { font-size: 26px; }
  th, td { padding: 8px 6px; font-size: 13px; }
}
"""


def _code_spans(value: str) -> str:
    """Escape, then turn `backtick` spans into <code>.

    The prose shared with the markdown report names a command, so it carries
    backticks. Escaping first and splitting after is the only order that cannot
    let a `<` in the text reach the page as markup.
    """
    parts = value.split("`")
    return "".join(
        f"<code>{_esc(part)}</code>" if i % 2 else _esc(part)
        for i, part in enumerate(parts)
    )


def _bold(escaped: str) -> str:
    """Markdown emphasis (**x**) as <b>x</b>, on text that is already escaped.

    The Unchanged sentences are written once, in history.py, and read by both
    renderers. Keeping the wording in one place means markdown emphasis has to
    survive the trip into HTML rather than being retyped as a tag.
    """
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escaped)


def _italic(escaped: str) -> str:
    """Markdown *x* as <i>x</i>, for the sentences that name a reading.

    Run after _bold, never before: an italic pass first would match across the
    boundary of a **bold** span and eat one of its asterisks.
    """
    return re.sub(r"\*(.+?)\*", r"<i>\1</i>", escaped)


def _esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def _row(t: Trend) -> str:
    label, tone = READINGS.get(t.reading, (t.reading, "flat"))
    moved = not (t.reading == "stable over this window" and t.delta_earning == 0)
    delta_paid = f"{t.delta_earning:+d}" if t.delta_earning else "0"
    # One formatter for both pages: the rounding rule lived in two places for a
    # release and the same row read "+0.0%" here and "0.0%" in the markdown.
    delta_top1 = share_delta(t.delta_top1_share)
    return (
        f'<tr class="{"moved" if moved else ""}">'
        f'<td class="num">{t.netuid}</td>'
        f"<td>{_esc(t.name or '—')}</td>"
        f'<td class="num">{t.points}</td>'
        f'<td class="num">{t.span_days:.1f}</td>'
        # The heights this row's pair of values was read at. Coverage states the
        # panel's range; a citation of this row needs this subnet's, and the
        # recorder walks several thousand blocks inside a pass.
        f'<td class="num">{_esc(t.block_span)}</td>'
        f'<td class="num">{t.earning_then} → {t.earning_now}</td>'
        f'<td class="num">{delta_paid}</td>'
        f'<td class="num">{share(t.top1_then_share)} → {share(t.top1_now_share)}</td>'
        f'<td class="num">{delta_top1}</td>'
        # Every read, not two of them. Styled like a number because it is one;
        # a reader comparing it with the pair to its left can see the window
        # turning without installing anything.
        f'<td class="num">{t.top1_range}</td>'
        # Every read of the count the pair above is two of. One number cannot
        # say how many reads it is made of: a Δ of -111 is a soft fall on one
        # row and the gap between two samples on another, and both printed the
        # same figure until this column existed.
        f'<td class="num trail">{_esc(t.paid_trail)}</td>'
        f'<td><span class="tag {tone}">{_esc(label)}</span></td>'
        "</tr>"
    )


def render(
    trends: Sequence[Trend],
    *,
    as_of: str,
    generated: str | None = None,
    thin: Sequence[Unranked] = (),
    panel_info: Panel | None = None,
    chain: str | None = None,
    cite: str | None = None,
    stamp: str | None = None,
) -> str:
    """The whole page, as one string."""
    rated = [t for t in trends if t.enough_points]
    pending = [t for t in trends if not t.enough_points]

    order = {
        STOPPED_PAYING: -1,
        "supply base narrowing on both measures": 0,
        "supply base narrowing": 1,
        "fewer paid miners": 2,
        "more concentrated": 3,
        "mixed — more miners, but more concentrated": 4,
        "supply base widening": 5,
        "less concentrated": 6,
        STABLE_READING: 8,
    }
    # A row with no comparable share sorts after the ones that have one, inside
    # its reading group — never first, and never through abs(None).
    rated.sort(
        key=lambda t: (
            order.get(t.reading, 7),
            -abs(t.delta_top1_share) if t.delta_top1_share is not None else -1.0,
        )
    )

    def _moved(t: Trend) -> bool:
        # One criterion, and it is the reading's own: a subnet belongs in
        # "What changed" exactly when the label says something happened. Writing
        # a second predicate here produced a table headed "What changed" that
        # contained unchanged rows.
        return t.reading != STABLE_READING

    moved = [t for t in rated if _moved(t)]
    flat = [t for t in rated if not _moved(t)]

    if rated:
        span_lo = min(t.span_days for t in rated)
        span_hi = max(t.span_days for t in rated)
        window = f"{span_lo:.1f}–{span_hi:.1f} days" if abs(span_hi - span_lo) > 0.05 else f"{span_hi:.1f} days"
    else:
        window = "—"

    breakdown = reading_breakdown_sentence(rated)

    parts: list[str] = []
    add = parts.append

    add("<!doctype html>")
    add('<html lang="en"><head><meta charset="utf-8">')
    add('<meta name="viewport" content="width=device-width,initial-scale=1">')
    add(f"<title>Subnet structure report — {_esc(as_of)}</title>")
    add(
        '<meta name="description" content="What changed in the paid miner set of '
        f'the {len(trends)} Bittensor subnets the recorder reads, over {_esc(window)}.">'
    )
    add(f"<style>{CSS}</style></head><body><div class=\"wrap\">")

    add("<header>")
    add('<p class="eyebrow">assay · subnet structure</p>')
    add(f"<h1>Subnet structure report — {_esc(as_of)}</h1>")
    add(
        '<p class="lede">A subnet pays miners according to rules its owner wrote in code. '
        "Those rules decide not only who gets paid but how many operators there are to pay. "
        "This records that shape, twice a day, and reports what changed since the first "
        "observation.</p>"
    )
    add(
        '<p class="note">Every figure below is a measurement taken from the chain. '
        "Nothing here is modelled, estimated or forecast.</p>"
    )
    add("</header>")

    add("<h2>Coverage</h2>")
    add('<ul class="stats">')
    add(f"<li><b>{len(rated)}</b><span>subnets with enough history to read</span></li>")
    # Not "observation window": this is the span of the series, and one of them
    # reaches further back than the passes the table is computed from. The
    # paragraph under the tiles names both numbers.
    add(f"<li><b>{_esc(window)}</b><span>span of the series</span></li>")
    add(f"<li><b>{len(moved)}</b><span>moved measurably</span></li>")
    add(f"<li><b>{len(flat)}</b><span>unchanged</span></li>")
    add(f"<li><b>{len(pending) + len(thin)}</b><span>still below three observations</span></li>")
    # The denominator, when a pass recorded it. Same number the markdown page
    # prints as its first Coverage bullet, from the same property — a coverage
    # tile without it is the "130 subnets" claim this project kept making about
    # a network of 131.
    if panel_info is not None and panel_info.coverage() is not None:
        add(
            f"<li><b>{_esc(panel_info.coverage())}</b><span>subnets the chain "
            "listed at the newest pass</span></li>"
        )
    add("</ul>")
    add(
        '<p class="note">A direction needs three observations spaced across days. '
        f"Subnets below that threshold are counted here and excluded from the table — "
        "never dropped, because a report that shows only its good cases misstates its "
        "own coverage.</p>"
    )
    if rated or thin:
        first = min([t.first_ts for t in rated] + [u.first_ts for u in thin])
        last = max([t.last_ts for t in rated] + [u.last_ts for u in thin])
        reads = (
            sum(t.points for t in trends) + sum(u.points for u in thin)
        )
        block_lo, block_hi, with_block, ends = window_blocks(rated + pending, thin)
        if block_lo is not None and block_hi is not None:
            _ends = (
                "at both ends of every series"
                if with_block == ends
                else f"at {with_block} of {ends} series ends — the node returned no block for the rest"
            )
            blocks = (
                f" In blocks the store spans <b>{block_lo:,} → {block_hi:,}</b> — the "
                f"earliest first block and the latest last block, {_esc(_ends)}. "
                "A timestamp is when this machine's clock said the "
                "read happened; a block is the state that was read, and anyone with "
                "a node can return to it."
            )
        else:
            blocks = " No read in the store reported a block height, so the window is fixed by time alone."
        derivation = ""
        panel_note = ""
        if panel_info is not None and panel_info.n_passes:
            derived = reads_derivation(panel_info, reads)
            if derived:
                derivation = f" ({_esc(derived.lstrip(' —'))})"
            w = panel_info.window
            if w is not None and (w.first_ts > first or w.reads < reads):
                # This page used to call the store's window "the window any
                # comparison on this page refers to", while the table under it
                # was computed from the full passes only — 2.8 days describing
                # 2.0 days of panel reads.
                sentence = panel_window_sentence(w)
                panel_note = f" {_esc(sentence[0].upper() + sentence[1:])}."
        add(
            f'<p class="note">First observation {_esc(_iso_utc(first))}, last '
            f"{_esc(_iso_utc(last))} — <b>{reads}</b> chain reads in "
            f"<b>{len(rated) + len(pending) + len(thin)}</b> subnets{derivation}. "
            f"Those two timestamps are the store's window, which is every read this "
            f"project holds rather than every read the panel has.{blocks}{panel_note}</p>"
        )
    if chain is not None:
        add(
            f'<p class="note">Chain: {_code_spans(chain)}.</p>'
        )
    if panel_info is not None and panel_info.n_passes:
        add(
            f'<p class="note"><b>{_full_passes(panel_info.n_full_passes)}</b> '
            f"of {panel_info.panel_size} subnets. A pass is every "
            "observation taken inside a single stretch of minutes; the count is "
            "what the twice-daily cadence actually delivered, and a pass the "
            "machine slept through is missing here rather than interpolated.</p>"
        )
        for para in panel_paragraphs(panel_info):
            add(f'<p class="note">{_code_spans(para)}</p>')
    if thin:
        add(
            f'<p class="note">Recorded but not yet rateable: '
            + _esc(", ".join(f"{u.netuid} ({u.name or '—'}, {u.points} point)" for u in thin))
            + ".</p>"
        )

    if not rated:
        add("<h2>Nothing to report yet</h2>")
        add(
            '<p class="note">No subnet has three observations. The recorder runs twice a '
            "day; this page fills in on its own.</p>"
        )
    else:
        add("<h2>What changed</h2>")
        add(
            f'<p class="note">{len(moved)} of {len(rated)} subnets moved measurably over '
            f"{_esc(window)}. Sorted by how much the reading asks for attention, not by "
            "size.</p>"
        )
        if moved:
            add('<div class="scroll"><table>')
            add(
                "<thead><tr><th>netuid</th><th>subnet</th><th>points</th><th>days</th>"
                "<th>blocks</th>"
                "<th>paid miners</th><th>Δ</th><th>top-1 share</th><th>Δ</th>"
                "<th>top-1 over the window</th><th>paid count, read by read</th>"
                "<th>reading</th></tr></thead><tbody>"
            )
            for t in moved:
                add(_row(t))
            add("</tbody></table></div>")
        else:
            add(
                '<p class="note">Nothing moved. Every subnet with enough history held its '
                "structure unchanged across this window. That is an honest reading of a "
                "short window, not a finding about the network.</p>"
            )

        if flat:
            # Three unlike cases shared this heading once. The sentences come
            # from history.unchanged_sentences so both pages say the same thing;
            # ** is markdown emphasis and becomes <b> here.
            add("<h2>Unchanged</h2>")
            for sentence in unchanged_sentences(rated):
                add(f'<p class="note">{_bold(_esc(sentence))}</p>')

        flipped = reversal_sentences(rated)
        if flipped:
            add(f"<h2>{_esc(REVERSAL_HEADING)}</h2>")
            add(f'<p class="note">{_bold(_esc(REVERSAL_INTRO))}</p>')
            add("<ul>")
            for sentence in flipped:
                add(f"<li>{_italic(_bold(_esc(sentence)))}</li>")
            add("</ul>")
            add(f'<p class="note">{_bold(_esc(REVERSAL_CLOSING))}</p>')

        add("<h2>How to read this</h2>")
        reach = window_reach(rated)
        longest = longest_series(rated)
        add(
            "<p><b>paid miners</b> is the number of UIDs that earned anything in the "
            "epoch observed. <b>top-1 share</b> is the largest single supplier's fraction "
            "of that paid set. A paid set shrinking while top-1 rises is the shape a "
            "subnet would have if it came to depend on one operator. "
            + (
                f"The longest series here is "
                f"{f'netuid {longest.netuid}&rsquo;s' if longest else 'the'} "
                f"{reach[0]} reads over {reach[1]:.1f} "
                "days, and that cannot show that it has.</p>"
                if reach
                else "No subnet has enough history for this to say anything yet.</p>"
            )
        )
        add(
            "<p><b>top-1 share</b> and its <b>Δ</b> are the first and last read. "
            "<b>top-1 over the window</b> is every read — the lowest and highest share "
            "seen, which is why it can be wider than the pair beside it. Where it is, "
            "the subnet's concentration moved in both directions during the window and "
            "the delta describes two endpoints rather than a trend.</p>"
        )
        add(f"<p>{_bold(_esc(direction_band_sentence()))}</p>")
        add(
            "<p>A share is only read off a paid set of <b>two or more miners</b>. "
            "With nobody paid the profile records 0.0 and with exactly one paid "
            "miner that miner holds 1.0 — both are arithmetic, not observations "
            "about concentration, so those reads print <b>—</b> and the window "
            "range says how many reads it was taken from. That is why a row can "
            "show a paid count that moved and no Δ for top-1: the count was "
            "measured at both ends and the share was not.</p>"
        )
        _stopped = stopped_paying_sentence(rated)
        if _stopped:
            add(f'<p class="note">{_bold(_esc(_stopped))}</p>')
        add(
            "<p><b>paid count, read by read</b> is the paid-set count at every read, "
            "oldest first — the values the pair and its Δ are two of. A Δ is one "
            "number and does not say how many reads it is made of: 978 → 867 can be "
            "a fall over four reads or the gap between two samples of a count that "
            "never repeats, and the row printed −111 either way. Nothing is computed "
            "from this column; it is there so the Δ can be read against it, and "
            "against the CSV below.</p>"
        )
        add(
            "<p><b>blocks</b> is the chain height at those two reads, for that subnet. "
            "It is the pair to quote when citing a row: the values beside it were read "
            "from the state of the chain at that height, and a range under Coverage "
            "is the whole panel's, not this subnet's. A side with no recorded block "
            "reads — rather than borrowing its neighbour's.</p>"
        )
        # The previous sentence here said the subnets that move are "usually small
        # enough that a single operator joining or leaving accounts for it". The
        # store says otherwise: the largest subnet's paid set has moved by more
        # than a hundred UIDs between two reads, which is not one operator. An
        # explanation the rows do not support is the same defect as a number the
        # rows do not support, so the spread is counted and stated instead.
        spread = moved_spread(moved)
        if spread:
            # The window sentence used to be typed here as "over a day and a half";
            # the same quantity, typed by hand four times across two renderers, gave
            # four different answers. Then it read the widest series on the page —
            # 2.8 days — under a table in which every row spans 2.0. It comes from
            # the rows under it now.
            moved_days = table_window(moved)
            unfresh = unfresh_sentence(rated)
            add(
                f'<p class="note">{breakdown} Among the {len(moved)} that moved, '
                f"the paid-set count moved {spread} — "
                "a zero there means the count held while the concentration shifted. How "
                "much that means depends on the size of the paid set — one miner joining "
                "a set of three is a different event from one miner joining a set of nine "
                "hundred — so the counts sit in the table beside the reading. "
                # The window and the Δ are two true statements that compose into a
                # false one: that the change took the window. It usually did not,
                # and how many rows it did not is counted off those rows.
                + (f"{_esc(unfresh)} " if unfresh else "")
                + (
                    f"Over {moved_days:.1f} days this is not a finding about the network; "
                    if moved_days
                    else "This is not yet a finding about the network; "
                )
                + "it becomes one as the window lengthens.</p>"
            )
        add(
            "<p><b>This is not investment advice and says nothing about price.</b> A "
            "narrowing supply base is not proof of a defect — the commodity may simply "
            "need fewer operators now. A widening one is not a reason to hold anything. "
            "Both are observations about structure, and a structure can be healthy or "
            "unhealthy for reasons this does not measure.</p>"
        )

    add("<h2>Reproducing it</h2>")
    add(
        "<p>The tool is <code>assay-bittensor</code> on PyPI, MIT licensed. Each "
        "observation is a chain read:</p>"
    )
    add(
        "<p><code>assay history --record --full-network</code> &nbsp;·&nbsp; "
        "<code>assay history --all --report</code> &nbsp;·&nbsp; "
        "<code>assay history --all --html</code></p>"
    )
    add(
        '<p class="note">The recorded series is a set of JSONL files, one line per '
        "observation, and the numbers on this page are computed from them — not typed "
        "in by hand. The whole series exports as one CSV:</p>"
    )
    csv_name = f"series-{as_of}.csv"
    legend_name = f"series-{as_of}.columns.md"
    add(
        '<p>The export is written beside this page by the same command that wrote '
        f'it: <a href="{_esc(csv_name)}">{_esc(csv_name)}</a>'
        " — one row per chain read, timestamps in UTC, with its column dictionary "
        f'in <a href="{_esc(legend_name)}">{_esc(legend_name)}</a>. Both links are '
        "relative, so they resolve from the directory this file sits in — and not "
        "from a copy of the page that travelled alone.</p>"
    )
    add(
        '<p class="note">The readings in the table are derived; the CSV is the '
        "measurements they are derived from, so a reader can redo the arithmetic "
        "without trusting this page. That includes the pass split above: the "
        "<code>pass</code> column carries the grouping, so counting the subnets "
        "per pass gives the panel back without anyone having to guess where one "
        "pass ends and the next begins.</p>"
    )

    add("<h3>What each column is</h3>")
    add(
        '<p class="note">A row is one chain read. Two of the columns are easy to '
        "confuse, so they are stated separately: <code>earning_gini</code> measures "
        "the paid set alone, <code>incentive_gini_all</code> measures every "
        "registered miner including the idle majority, and is context rather than "
        "a ranking signal.</p>"
    )
    add('<div class="scroll"><table>')
    add("<thead><tr><th>column</th><th>meaning</th></tr></thead>")
    add("<tbody>")
    for _name, _doc in CSV_COLUMN_DOCS:
        add(f"<tr><td><code>{_esc(_name)}</code></td><td>{_esc(_doc)}</td></tr>")
    add("</tbody></table></div>")
    add(
        '<p class="note">The same table prints on its own with '
        "<code>assay history --csv-docs</code>, so a copy of the CSV does not have "
        "to travel with this page.</p>"
    )

    # Same paragraph the markdown gets, from the same function: the fact that a
    # dated file is rewritten by a later pass on the same day used to be printed
    # only in the markdown, and this is the page a stranger actually reads.
    if cite:
        add(f'<p class="note">{_esc(cite)}</p>')

    add("<footer>")
    add(
        f"<p>{_esc(stamp)}</p>"
        if stamp
        else (
            f"<p>Generated by <code>assay-bittensor {_esc(__version__)}</code>"
            + (f" on {_esc(generated)}" if generated else "")
            + " — the version that wrote this page, which is what a citation should "
            "name. Observation times are the recorder's, not a market's.</p>"
        )
    )
    add("</footer>")
    add("</div></body></html>")
    return "\n".join(parts)
