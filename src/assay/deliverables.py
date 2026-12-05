"""Deliverables for a reader who was not in the room.

Two documents, both generated from bytes that already exist:

* an HTML report for one mechanism run. Self-contained by construction: one
  inline style block, no scripts, no remote fonts, no fetched images. A file
  that needs a network to render stops rendering the day the network moves.
* a series export for a date window. The rows are the recorded observations,
  laid out in the ``structure/1`` columns, with a ``SHA256SUMS`` beside them so
  a download can be checked without installing this package.

PDF is an optional extra. The package itself keeps no runtime dependencies, so
the conversion is imported only when a caller asks for it and the refusal names
the extra that supplies it.
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import html
import json
import re
import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

from . import __version__
from .history import (
    CSV_COLUMNS,
    MIN_PAID_FOR_SHARE,
    Observation,
    _iso_utc,
    available_netuids,
    load,
    pass_numbers,
)
from . import scenarios as scenarios_mod
from .report import word as verdict_word
from .types import Report, Verdict


class DeliverableError(Exception):
    """A request this module refuses, with the reason a caller can act on."""


class PdfUnavailable(DeliverableError):
    """The optional PDF converter is not installed."""


# ---------------------------------------------------------------------------
# provenance
# ---------------------------------------------------------------------------


def sha256_file(path: str | Path) -> str:
    """Hash the adapter bytes, not a rendered description of them."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _git(args: Sequence[str], cwd: Path) -> str | None:
    try:
        done = subprocess.run(
            ["git", *args],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode != 0:
        return None
    value = done.stdout.strip()
    return value or None


def _repo_label(remote: str) -> str:
    """``owner/name`` from a remote URL, without a scheme a reader must fetch."""
    value = remote.strip()
    value = re.sub(r"^(?:https?://|ssh://)", "", value)
    value = re.sub(r"^git@([^:]+):", r"\1/", value)
    value = re.sub(r"\.git$", "", value)
    return value


def adapter_source(path: str | Path) -> str:
    """Repository and commit for the adapter, when it sits in a checkout.

    Local only: ``git`` against the adapter's own directory. No network, and no
    attempt to guess a project from the file name. When there is no checkout,
    the report says so rather than leaving the field blank.
    """
    adapter = Path(path).expanduser()
    top = _git(["rev-parse", "--show-toplevel"], adapter.parent)
    if top is None:
        return "not available — the adapter is not in a git checkout"
    commit = _git(["rev-parse", "HEAD"], Path(top))
    if commit is None:
        return "not available — git could not read HEAD"
    remote = _git(["remote", "get-url", "origin"], Path(top))
    label = _repo_label(remote) if remote else ""
    where = f"{label} @ {commit}" if label else f"local checkout @ {commit}"
    return f"{where} (HEAD; the adapter sha256 above identifies the bytes)"


def reference_line() -> str:
    """A content version for the thresholds this project chose.

    The name is derived from the scenario names, criteria and limits, so a
    report cannot claim the same line after any of them moved. It is not a
    standard and not a chain rule; the HTML says so in words beside it.
    """
    digest = hashlib.sha256()
    for cls in scenarios_mod.ALL_SCENARIOS:
        scenario = cls()
        digest.update(
            f"{scenario.name}\0{scenario.criterion}\0{scenario.threshold:.6f}\n".encode(
                "utf-8"
            )
        )
    return f"rl-{digest.hexdigest()[:12]}"


# ---------------------------------------------------------------------------
# the HTML report
# ---------------------------------------------------------------------------

_CSS = """
:root {
  --ink: #17172a;
  --paper: #fdfcfa;
  --rule: #e6e2da;
  --muted: #6f6c66;
  --accent: #e44a0a;
  --held: #1c6b3c;
  --through: #b3261e;
  --refused: #8a6100;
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
header { border-bottom: 2px solid var(--ink); padding-bottom: 24px; margin-bottom: 32px; }
.eyebrow {
  font: 11px/1.4 ui-monospace, SFMono-Regular, Menlo, monospace;
  letter-spacing: .14em; text-transform: uppercase; color: var(--accent); margin: 0 0 14px;
}
h1 { font-size: clamp(30px, 4.4vw, 46px); line-height: 1.08; letter-spacing: -.03em; margin: 0 0 16px; }
h2 { font-size: 22px; letter-spacing: -.02em; margin: 48px 0 8px; }
.lede { font-size: 18px; color: #3d3b45; margin: 0; max-width: 64ch; }
code, pre { font: .88em ui-monospace, SFMono-Regular, Menlo, monospace; }
code { background: #f1eee8; padding: .08em .34em; border-radius: 3px; overflow-wrap: anywhere; }
pre { background: #f1eee8; padding: 14px 16px; border-radius: 4px; overflow-x: auto; }
.meta { display: grid; grid-template-columns: minmax(150px, 210px) 1fr; gap: 0; margin: 24px 0 0; }
.meta dt { color: var(--muted); padding: 8px 12px 8px 0; border-bottom: 1px solid var(--rule); }
.meta dd { margin: 0; padding: 8px 0; border-bottom: 1px solid var(--rule); overflow-wrap: anywhere; }
table { width: 100%; border-collapse: collapse; margin-top: 14px; font-size: 14px; }
th, td { text-align: left; padding: 10px; border-bottom: 1px solid var(--rule); vertical-align: top; }
th {
  font: 10px/1.4 ui-monospace, SFMono-Regular, Menlo, monospace;
  letter-spacing: .1em; text-transform: uppercase; color: var(--muted);
  border-bottom: 1px solid var(--ink); white-space: nowrap;
}
td.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
.setup { color: var(--muted); font-size: 13px; }
.badge {
  display: inline-block; font: 10px/1.4 ui-monospace, SFMono-Regular, Menlo, monospace;
  letter-spacing: .08em; padding: 2px 7px; border-radius: 3px; white-space: nowrap;
}
.held { color: var(--held); border: 1px solid var(--held); }
.through { color: var(--through); border: 1px solid var(--through); }
.refused { color: var(--refused); border: 1px solid var(--refused); }
.muted { color: var(--muted); }
ul.plain { padding-left: 20px; }
ul.plain li { margin: 8px 0; }
footer { margin-top: 56px; color: var(--muted); font-size: 13px; border-top: 1px solid var(--rule); padding-top: 16px; }
@media print {
  .wrap { max-width: none; padding: 0; }
  a { color: inherit; }
  h2 { break-after: avoid; }
  tr { break-inside: avoid; }
}
"""

#: The label comes from the same mapping the terminal table and markdown use;
#: the tone is this page's own. One vocabulary, rendered twice.
_TONE = {
    "PASS": "held",
    "FAIL": "through",
    "INVALID": "refused",
    "SKIP": "muted",
}


def _e(value: object) -> str:
    return html.escape(str(value), quote=True)


def _number(value: float) -> str:
    if value == float("inf"):
        return "inf"
    if value == float("-inf"):
        return "-inf"
    return f"{value:.3f}"


def _distance(value: float, threshold: float) -> str:
    gap = value - threshold
    if gap == float("inf"):
        return "+inf"
    if gap == float("-inf"):
        return "-inf"
    return f"{gap:+.3f}"


def _verdict_row(verdict: Verdict, setup: str) -> str:
    label = verdict_word(verdict.status)
    tone = _TONE.get(verdict.status, "muted")
    # A refused scenario was refused because no number could support a verdict.
    # Printing the zero it happened to land on beside that word would turn a
    # refusal back into a measurement, so both numeric cells stay empty.
    if verdict.status in ("PASS", "FAIL"):
        measured = _number(verdict.value)
        distance = _distance(verdict.value, verdict.threshold)
    else:
        measured = "—"
        distance = "—"
    return (
        "<tr>"
        f'<td><span class="badge {tone}">{_e(label)}</span></td>'
        f"<td><code>{_e(verdict.scenario)}</code>"
        f'<div class="setup">{_e(setup)}</div></td>'
        f"<td>{_e(verdict.criterion)}</td>"
        f'<td class="num">{_e(measured)}</td>'
        f'<td class="num">{_e(distance)}</td>'
        "</tr>"
    )


def render_html_report(
    report: Report,
    *,
    adapter: str | Path,
    adapter_sha256: str,
    source: str,
    generated_utc: str,
    population: str,
    reproduction: str,
    warnings: Iterable[str] = (),
) -> str:
    """One self-contained HTML document for one run.

    Every volatile fact — hash, time, seed — is passed in rather than read here,
    so the same report object renders the same document in a test and from the
    CLI. The two lists a reader most needs, the refused scenarios and what the
    document does not say, are built from the report rather than from prose.
    """
    titles = scenarios_mod.titles()
    line = reference_line()
    rows = [
        _verdict_row(v, titles.get(v.scenario, "")) for v in report.verdicts
    ]
    refused = report.invalid
    warning_list = [w for w in warnings if w]

    if refused:
        refused_html = (
            '<ul class="plain">'
            + "".join(
                f"<li><code>{_e(v.scenario)}</code> — {_e(v.detail)}</li>"
                for v in refused
            )
            + "</ul>"
        )
    else:
        refused_html = '<p class="muted">None. Every scenario produced an outcome it could be judged on.</p>'

    warnings_html = ""
    if warning_list:
        warnings_html = (
            "<h2>Read these first</h2>"
            '<ul class="plain">'
            + "".join(f"<li>{_e(w)}</li>" for w in warning_list)
            + "</ul>"
        )

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>assay report — {_e(report.mechanism)}</title>
<style>{_CSS}</style>
</head>
<body>
<main class="wrap">
<header>
<p class="eyebrow">assay · mechanism report</p>
<h1>{_e(report.mechanism)}</h1>
<p class="lede">Six scripted adversaries and an honest baseline, one mechanism, and one line this project chose. The measurement is the mechanism's; the line is ours.</p>
</header>

<dl class="meta">
<dt>Adapter</dt><dd><code>{_e(adapter)}</code></dd>
<dt>Adapter sha256</dt><dd><code>{_e(adapter_sha256)}</code></dd>
<dt>Source</dt><dd>{_e(source)}</dd>
<dt>Suite version</dt><dd>{_e(__version__)}</dd>
<dt>Seed</dt><dd>{_e(report.seed if report.seed is not None else "not recorded")}</dd>
<dt>Population</dt><dd>{_e(population)}</dd>
<dt>Generated (UTC)</dt><dd>{_e(generated_utc)}</dd>
<dt>Reference line</dt><dd><code>{_e(line)}</code> — the thresholds are chosen by this project, not by the subnet and not by a chain standard</dd>
</dl>

{warnings_html}

<h2>Scenarios</h2>
<table>
<thead>
<tr><th>status</th><th>scenario · what it asks</th><th>criterion</th><th>measured</th><th>distance to line</th></tr>
</thead>
<tbody>
{chr(10).join(rows)}
</tbody>
</table>
<p class="muted">Distance is measured minus the criterion's limit. A negative value is inside the line; a positive value is past it.</p>

<h2>Not modelled</h2>
{refused_html}

<h2>Reproduce</h2>
<pre><code>{_e(reproduction)}</code></pre>

<h2>What this report does not say</h2>
<ul class="plain">
<li>It is not a production finding. Every number comes from scripted populations inside this harness, not from live miners, and no network was read to produce it.</li>
<li>It is not a rating of a subnet. A THROUGH row says this mechanism paid a scripted adversary past the line above; it does not compare this subnet with any other.</li>
<li>NOT MODELLED is not a conclusion. Those scenarios were refused because the outcome could not support a verdict — the missing quantity is named beside each one.</li>
<li>The line is this project's choice. Its thresholds are not a safety standard, a chain rule, or an auditor's bar, and moving them would change which rows read as THROUGH.</li>
<li>One run is one seed. It is not a claim about every population, every validator, or every round.</li>
</ul>

<footer>assay-bittensor {_e(__version__)} · reference line {_e(line)} · adapter sha256 {_e(adapter_sha256)}</footer>
</main>
</body>
</html>
"""


def render_pdf(html_text: str) -> bytes:
    """Convert the same HTML to PDF through the optional extra.

    Kept behind an import so ``import assay`` and every core command stay
    dependency-free. The failure is a sentence, not a stack trace.
    """
    try:
        from weasyprint import HTML  # type: ignore[import-not-found]
    except Exception as exc:  # pragma: no cover - depends on the environment
        raise PdfUnavailable(
            "PDF output needs the optional converter: "
            "pip install 'assay-bittensor[pdf]' (the HTML report has no such requirement)"
        ) from exc
    try:
        return HTML(string=html_text).write_pdf()
    except Exception as exc:
        raise PdfUnavailable(f"PDF conversion failed: {exc}") from exc


# ---------------------------------------------------------------------------
# the series export
# ---------------------------------------------------------------------------

_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _date(value: str, flag: str) -> _dt.date:
    if not isinstance(value, str) or not _DATE.match(value):
        raise DeliverableError(f"{flag} must be YYYY-MM-DD (got {value!r})")
    try:
        return _dt.date.fromisoformat(value)
    except ValueError as exc:
        raise DeliverableError(f"{flag} is not a calendar date: {value!r}") from exc


def parse_window(since: str, until: str) -> tuple[_dt.date, _dt.date]:
    """Inclusive dates on both ends, in UTC.

    An inverted window is refused before anything is written. An export that is
    empty by construction would look like a quiet network rather than a
    mistyped range.
    """
    start = _date(since, "--since")
    end = _date(until, "--until")
    if start > end:
        raise DeliverableError(
            f"--since {since} is after --until {until}; no date can satisfy the window"
        )
    return start, end


def _top1(observation: Observation) -> float | None:
    """The measured share, or ``None`` when arithmetic fixed it.

    With zero or one paid miner the value is 0.0 or 1.0 before any chain is
    read, so it is not an observation of concentration. Empty in the CSV and
    null in JSONL, matching the ``top1_of_earning`` contract in docs/SCHEMA.md.
    """
    if observation.earning_miners < MIN_PAID_FOR_SHARE:
        return None
    return observation.top1_of_earning


def _json_value(observation: Observation, number: int | None) -> dict:
    """The same fields as the CSV, with types a JSON reader does not parse.

    Empty in the CSV stays null here. It never becomes zero: a block that was
    not recorded is not block 0, and a missing observation is not a row at all.
    """
    top1 = _top1(observation)
    return {
        "netuid": observation.netuid,
        "observed_at_utc": _iso_utc(observation.ts),
        "block": observation.block,
        "name": observation.name or "",
        "registered_miners": observation.registered_miners,
        "validators": observation.validators,
        "earning_miners": observation.earning_miners,
        "earning_fraction": float(f"{observation.earning_fraction:.6f}"),
        "earning_gini": float(f"{observation.earning_gini:.6f}"),
        "top1_of_earning": None if top1 is None else float(f"{top1:.6f}"),
        "incentive_gini_all": float(f"{observation.incentive_gini_all:.6f}"),
        "earning_uids": list(observation.earning_uids),
        "network": observation.network or "",
        "pass": number,
        "network_subnets": observation.network_subnets or None,
    }


def _csv_cell(value: str) -> str:
    if any(ch in value for ch in ',"\n'):
        return '"' + value.replace('"', '""') + '"'
    return value


def _csv_row(observation: Observation, number: int | None) -> str:
    top1 = _top1(observation)
    row = [
        str(observation.netuid),
        _iso_utc(observation.ts),
        "" if observation.block is None else str(observation.block),
        observation.name or "",
        str(observation.registered_miners),
        str(observation.validators),
        str(observation.earning_miners),
        f"{observation.earning_fraction:.6f}",
        f"{observation.earning_gini:.6f}",
        "" if top1 is None else f"{top1:.6f}",
        f"{observation.incentive_gini_all:.6f}",
        " ".join(str(uid) for uid in observation.earning_uids),
        observation.network or "",
        "" if number is None else str(number),
        "" if not observation.network_subnets else str(observation.network_subnets),
    ]
    return ",".join(_csv_cell(cell) for cell in row)


def _rows(
    *, since: _dt.date, until: _dt.date, netuid: int | None, store: Path | None
) -> list[tuple[Observation, int | None]]:
    netuids = (
        [netuid] if netuid is not None else sorted(available_netuids(store=store))
    )
    numbers = pass_numbers(store=store)
    out: list[tuple[Observation, int | None]] = []
    for n in netuids:
        for observation in load(n, store=store):
            day = _dt.datetime.fromtimestamp(
                observation.ts, _dt.timezone.utc
            ).date()
            if since <= day <= until:
                out.append((observation, numbers.get((observation.netuid, observation.ts))))
    # Oldest first, then by subnet. Two files written for the same window keep
    # the same order, so a diff between them is about values, not row order.
    out.sort(key=lambda pair: (pair[0].ts, pair[0].netuid))
    return out


@dataclass(frozen=True, slots=True)
class ExportResult:
    path: Path
    sums: Path
    rows: int
    sha256: str


def _write_sums(directory: Path, name: str, digest: str) -> Path:
    """Update ``SHA256SUMS`` without dropping files a previous export wrote.

    Format: ``<hex>  <file>``, which ``sha256sum -c`` reads directly. Entries
    are kept sorted by file name so rerunning one export does not reorder the
    manifest for an unrelated file.
    """
    path = directory / "SHA256SUMS"
    entries: dict[str, str] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            parts = line.split(None, 1)
            if len(parts) != 2:
                continue
            entries[parts[1].lstrip("*")] = parts[0]
    entries[name] = digest
    text = "".join(f"{entries[key]}  {key}\n" for key in sorted(entries))
    path.write_text(text, encoding="utf-8")
    return path


def export_readings(
    *,
    since: str,
    until: str,
    netuid: int | None,
    fmt: str,
    out_dir: str | Path,
    store: Path | None = None,
) -> ExportResult:
    """Write one window of recorded reads, plus the manifest that verifies it.

    Missing reads are missing rows. Nothing here fills a gap, smooths a point,
    or derives a value the store did not record.
    """
    start, end = parse_window(since, until)
    if fmt not in ("csv", "jsonl"):
        raise DeliverableError(f"unknown format {fmt!r}; choose csv or jsonl")
    if netuid is not None and netuid < 0:
        raise DeliverableError(f"--netuid must be zero or greater (got {netuid})")

    rows = _rows(since=start, until=end, netuid=netuid, store=store)
    directory = Path(out_dir)
    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise DeliverableError(f"cannot write export directory {directory}: {exc}") from exc

    stem = f"series-{since}_{until}"
    if netuid is not None:
        stem += f"-netuid-{netuid}"
    name = f"{stem}.{fmt}"
    path = directory / name

    if fmt == "csv":
        text = ",".join(CSV_COLUMNS) + "\n"
        text += "".join(_csv_row(observation, number) + "\n" for observation, number in rows)
    else:
        text = "".join(
            json.dumps(_json_value(observation, number), ensure_ascii=False) + "\n"
            for observation, number in rows
        )

    payload = text.encode("utf-8")
    try:
        path.write_bytes(payload)
        digest = hashlib.sha256(payload).hexdigest()
        sums = _write_sums(directory, name, digest)
    except OSError as exc:
        raise DeliverableError(f"cannot write {path}: {exc}") from exc
    return ExportResult(path=path, sums=sums, rows=len(rows), sha256=digest)


def reproduction_command(
    resource: str, *, fmt: str, out: str | None, seed: int = 0, sigma: float = 0.12
) -> str:
    """The command that produced the report, with the arguments that moved it."""
    parts = ["assay", "report", shlex.quote(resource), "--format", fmt]
    if fmt in ("html", "pdf"):
        parts += ["--seed", str(seed), "--sigma", str(sigma)]
    if out:
        parts += ["--out", shlex.quote(out)]
    return " ".join(parts)
