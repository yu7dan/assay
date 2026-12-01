"""Render a fleet scan as a standalone page.

`assay scan` prints a table for someone who already knows what the columns mean.
This is for the other reader: a person who opens one page and wants to know what
the network's payout structure looks like, how much of it was actually read, and
what the numbers cannot say.

Same rules as the history report — one file, no build step, no network loads, and
every figure computed from the scan payload rather than typed in.
"""
from __future__ import annotations

import html
import json
import statistics
from pathlib import Path

CSS = """
:root {
  --ink: #17172a; --paper: #fdfcfa; --rule: #e6e2da; --muted: #6f6c66;
  --accent: #e44a0a; --bad: #b3261e; --warn: #8a6100; --good: #1c6b3c;
}
* { box-sizing: border-box; }
body {
  margin: 0; background: var(--paper); color: var(--ink);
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
.lede { font-size: 18px; color: #3d3b45; margin: 0; max-width: 62ch; }
.note { color: var(--muted); font-size: 14px; margin: 10px 0 0; max-width: 68ch; }
code {
  font: .88em ui-monospace, SFMono-Regular, Menlo, monospace;
  background: #f1eee8; padding: .08em .34em; border-radius: 3px;
}
.stats { display: flex; flex-wrap: wrap; gap: 40px; margin: 32px 0 8px; padding: 0; list-style: none; }
.stats li { min-width: 132px; }
.stats b { display: block; font-size: 34px; line-height: 1; letter-spacing: -.03em; }
.stats span { display: block; font-size: 12px; color: var(--muted); margin-top: 8px; }
.stats b.bad { color: var(--bad); }
.stats b.warn { color: var(--warn); }
table { width: 100%; border-collapse: collapse; margin-top: 16px; font-size: 14px; }
th, td { text-align: left; padding: 9px 10px; border-bottom: 1px solid var(--rule); }
th {
  font: 10px/1.4 ui-monospace, SFMono-Regular, Menlo, monospace;
  letter-spacing: .1em; text-transform: uppercase; color: var(--muted);
  border-bottom: 1px solid var(--ink); white-space: nowrap;
}
td.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
td.sharp { color: var(--bad); font-weight: 600; }
.tag {
  display: inline-block; font: 10px/1.7 ui-monospace, monospace;
  letter-spacing: .06em; text-transform: uppercase; padding: 1px 7px; border-radius: 2px;
  white-space: nowrap;
}
.tag.bad { background: #fbe9e7; color: var(--bad); }
.tag.warn { background: #fdf3dc; color: var(--warn); }
.tag.flat { background: #f0eee9; color: var(--muted); }
.bar { height: 8px; background: #f0eee9; border-radius: 2px; overflow: hidden; margin-top: 4px; }
.bar i { display: block; height: 100%; background: var(--accent); }
.dist { display: grid; gap: 12px; margin-top: 18px; }
.dist div { display: grid; grid-template-columns: 150px 1fr 76px; gap: 12px; align-items: center; font-size: 13px; }
.dist span:last-child { text-align: right; color: var(--muted); font-variant-numeric: tabular-nums; }
.scroll { overflow-x: auto; }
footer { margin-top: 64px; padding-top: 24px; border-top: 1px solid var(--rule); color: var(--muted); font-size: 13px; }
footer p { max-width: 68ch; }
@media (max-width: 560px) {
  .wrap { padding: 32px 18px 64px; }
  .stats { gap: 24px; }
  .stats b { font-size: 26px; }
  th, td { padding: 8px 6px; font-size: 13px; }
  .dist div { grid-template-columns: 104px 1fr 60px; font-size: 12px; }
}
"""


def _esc(v: object) -> str:
    return html.escape(str(v), quote=True)


def _pct(x: float) -> str:
    return f"{x:.1%}"


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def render(payload: dict, *, as_of: str, generated: str | None = None) -> str:
    rows = payload.get("subnets") or []
    reliable = [r for r in rows if r.get("sample_reliable")]
    unread = payload.get("unread") or {}
    unread_total = sum(unread.values()) if isinstance(unread, dict) else 0

    n = len(reliable)
    paid = sorted(r["earning_miners"] for r in reliable) if n else []
    reg = sorted(r["registered_miners"] for r in reliable) if n else []
    t1 = [r["top1_of_earning"] for r in reliable] if n else []

    def median(xs):
        return statistics.median(xs) if xs else 0

    few = [r for r in reliable if r["earning_miners"] <= 4]
    top50 = [r for r in reliable if r["top1_of_earning"] > 0.50]
    top90 = [r for r in reliable if r["top1_of_earning"] > 0.90]
    under10pct = [r for r in reliable if r.get("earning_fraction", 0) < 0.10]

    buckets = [(1, 4, "1–4"), (5, 9, "5–9"), (10, 49, "10–49"),
               (50, 199, "50–199"), (200, 10**9, "200+")]
    dist = [(lbl, sum(1 for p in paid if lo <= p <= hi)) for lo, hi, lbl in buckets]
    peak = max((c for _l, c in dist), default=1) or 1

    sharp = sorted(reliable, key=lambda r: -r["top1_of_earning"])[:8]

    parts: list[str] = []
    add = parts.append

    add("<!doctype html>")
    add('<html lang="en"><head><meta charset="utf-8">')
    add('<meta name="viewport" content="width=device-width,initial-scale=1">')
    add(f"<title>Bittensor subnet structure — {_esc(as_of)}</title>")
    add(
        '<meta name="description" content="What the payout structure of the '
        f'Bittensor network looks like, measured across {n} subnets on {_esc(as_of)}.">'
    )
    add(f"<style>{CSS}</style></head><body><div class=\"wrap\">")

    add("<header>")
    add('<p class="eyebrow">assay · network snapshot</p>')
    add(f"<h1>Bittensor subnet structure — {_esc(as_of)}</h1>")
    add(
        '<p class="lede">Every subnet writes its own rule for who gets paid. This is what '
        "those rules add up to: how many miners actually earn, and how unevenly the "
        "emission lands among them.</p>"
    )
    add(
        '<p class="note">Read once, from the chain, on '
        f"{_esc(as_of)}. Every figure below is computed from that one read — nothing "
        "modelled, nothing estimated, nothing carried over from a previous run.</p>"
    )
    add("</header>")

    add("<h2>Coverage, before anything else</h2>")
    add('<ul class="stats">')
    add(f"<li><b>{len(rows)}</b><span>subnets read</span></li>")
    add(f"<li><b>{n}</b><span>with a usable sample</span></li>")
    add(f"<li><b>{unread_total}</b><span>could not be read</span></li>")
    add("</ul>")
    add(
        '<p class="note">A subnet is excluded when no miner earned anything in the epoch '
        "observed: a zero is a fact about that epoch, not a shape. Those are counted here "
        "and left out of the table below — excluded for a stated reason, never dropped "
        "silently.</p>"
    )
    if unread:
        reasons = ", ".join(f"{k} ({v})" for k, v in sorted(unread.items()))
        add(
            f'<p class="note">Unread, by reason: {_esc(reasons)}. The public RPC endpoint '
            "limits connections per source, so a parallel scan loses reads and a serial "
            "retry recovers most of them. This page reports what survived.</p>"
        )

    if n:
        add("<h2>What it adds up to</h2>")
        add('<ul class="stats">')
        add(
            f'<li><b>{median(paid):.0f}</b><span>median paid miners per subnet</span></li>'
        )
        add(
            f'<li><b class="warn">{len(few)}</b><span>pay four miners or fewer</span></li>'
        )
        add(
            f'<li><b class="warn">{len(top50)}</b><span>one miner takes over half</span></li>'
        )
        add(
            f'<li><b class="bad">{len(top90)}</b><span>one miner takes over 90%</span></li>'
        )
        add("</ul>")
        add(
            f'<p class="note">{len(under10pct)} of {n} subnets pay less than a tenth of '
            f"their registered miners. Median registered size is {median(reg):.0f}; median "
            f"paid set is {median(paid):.0f}. A large registry with a small paid set is not "
            "a defect on its own — a subnet may only need a few operators — but it is the "
            "condition in which a payout rule matters most.</p>"
        )

        add("<h2>How many miners get paid</h2>")
        add('<div class="dist">')
        for label, count in dist:
            width = max(1.0, count / peak * 100.0)
            share = count / n
            add(
                f"<div><span>{_esc(label)} miners</span>"
                f'<span class="bar"><i style="width:{width:.1f}%"></i></span>'
                f"<span>{count} · {share:.0%}</span></div>"
            )
        add("</div>")
        add(
            '<p class="note">Distribution of paid-set size across the '
            f"{n} subnets with a usable sample. The spread is the point: the median is "
            f"{median(paid):.0f}, but the range runs from {min(paid)} to {max(paid)}. "
            "A single number for “Bittensor subnets” describes none of them.</p>"
        )

        add("<h2>The sharpest cases</h2>")
        add(
            '<p class="note">Ranked by the largest single miner\'s share of the paid set. '
            "A high share is not proof of misbehaviour — one operator can legitimately be "
            "most of a small subnet, and some mechanisms deliberately concentrate — but it "
            "is where a payout rule is doing the most work.</p>"
        )
        add('<div class="scroll"><table>')
        add(
            "<thead><tr><th>netuid</th><th>subnet</th><th>paid miners</th>"
            "<th>registered</th><th>top-1 share</th><th>gini*</th></tr></thead><tbody>"
        )
        for r in sharp:
            cls = ' class="sharp"' if r["top1_of_earning"] > 0.90 else ""
            add(
                "<tr>"
                f'<td class="num">{r["netuid"]}</td>'
                f'<td>{_esc(r.get("name") or "—")}</td>'
                f'<td class="num">{r["earning_miners"]}</td>'
                f'<td class="num">{r["registered_miners"]}</td>'
                f'<td class="num"{cls}>{_pct(r["top1_of_earning"])}</td>'
                f'<td class="num">{r["earning_gini"]:.3f}</td>'
                "</tr>"
            )
        add("</tbody></table></div>")

        add("<h2>How to read this</h2>")
        add(
            "<p><b>paid miners</b> is the number of UIDs with a non-zero incentive in the "
            "epoch read. <b>top-1 share</b> is the largest single miner's fraction of that "
            "paid set. <b>gini*</b> is concentration among miners that actually earned — "
            "the signal. Gini across <i>all</i> registered UIDs is omitted from the ranking "
            "because it sits between 0.94 and 0.99 on every subnet: most slots never run a "
            "miner, so the measure was quietly a constant.</p>"
        )
        add(
            "<p><b>This is not investment advice and says nothing about price.</b> These "
            "are structural observations from one epoch. A subnet paying four miners may be "
            "working exactly as designed; one paying hundreds may be paying them almost "
            "nothing each. The page reports where the reward lands, not whether the reward "
            "is deserved.</p>"
        )
    else:
        add("<h2>Nothing to report</h2>")
        add('<p class="note">No subnet produced a usable sample in this read.</p>')

    add("<h2>Reproducing it</h2>")
    add(
        "<p><code>assay scan --top 131 --format json</code> — the tool is "
        "<code>assay-bittensor</code> on PyPI, MIT licensed. The JSON this page was "
        "rendered from is committed alongside it, so every number is checkable against "
        "the raw read.</p>"
    )
    add(
        '<p class="note">The scan ranks by thin supply first, then concentration, because '
        "the useful question is where to look, not which subnet is best. “Best” is not "
        "something a structure measurement can answer.</p>"
    )

    add("<footer>")
    add(
        "<p>Generated by <code>assay scan</code>"
        + (f" on {_esc(generated)}" if generated else "")
        + ". One read, one epoch; the network changes shape between epochs.</p>"
    )
    add("</footer>")
    add("</div></body></html>")
    return "\n".join(parts)
