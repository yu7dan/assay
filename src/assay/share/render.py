"""ViewSet → HTML.

This module does not decide *which* views a record produces. That projection
(`views_for(record) -> ViewSet`) belongs to `assay.views` and is shared with the
TUI, so a number on the page and the same number in the terminal are one field.
Share's entry point is `render(views, ...)`: give it a `ViewSet` and it draws.

One Jinja2 environment, one rule: `autoescape=True`, for every template,
including the fragments a site embeds. A view can carry a scenario title, a
line of someone's source, a plugin's sentence — so there is no path from a
string to markup. The templates speak `{{ }}`; the filters here only ever
*narrow* what a value may be (a URL passes the scheme whitelist), never widen
it.

Two outputs, because a page has two lives:

* `render` — a standalone document. No network loads, no build step, opens
  offline in ten years. This is what `assay share` writes to disk.
* `render_fragment` — the same views without `<html>`/`<head>`, for a host page
  that already has a shell (the site's `/scoring-rule-test/sn22`). It carries
  its own scoped stylesheet so the host does not have to know our class names.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined, TemplateError

from ..records import BarView, DiffView, FindingPayload, GatePayload, NoticeView, Record, RunPayload, SourceView, TableView, ViewSet
from .page import ShareError, safe_url

#: Where the templates live. `FileSystemLoader` (not `PackageLoader`) so the
#: same path works from a checkout, an editable install and a wheel.
TEMPLATES = Path(__file__).with_name("templates")


def measured(value: float) -> str:
    """A measurement, at the precision the console command prints it."""
    return f"{value:.3f}"


def line(value: float) -> str:
    """A threshold, at the precision the console command prints it."""
    return f"{value:.2f}"


def _percent(value: float, domain: tuple[float, float]) -> str:
    low, high = domain
    clamped = min(high, max(low, value))
    return f"{((clamped - low) / (high - low)) * 100.0:.2f}"


def _date(value: str) -> str:
    """The date part of an RFC3339 stamp; the time of an assay run is noise."""
    return value[:10]


def _tone(status: str | None) -> str:
    """The two words a reader sees never differ; only the colour does."""
    return {
        "HELD": "good",
        "THROUGH": "bad",
        "NOT MODELLED": "muted",
        "SKIP": "muted",
    }.get(status or "", "plain")


def _environment() -> Environment:
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES)),
        autoescape=True,
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
        # Every partial ends with a newline, and the page is assembled from
        # partials; without this the whole body lands on one line.
        keep_trailing_newline=True,
    )
    # Defence in depth: `page.decode` already refused a bad scheme when the
    # page file was read, and this checks again where the string becomes an href.
    env.filters["safe_url"] = safe_url
    env.filters["measured"] = measured
    env.filters["line"] = line
    env.filters["percent"] = _percent
    env.filters["date"] = _date
    env.filters["tone"] = _tone
    # The body dispatches on the view type without reaching into `__class__`
    # from a template: five names, one place.
    env.tests["table"] = lambda view: isinstance(view, TableView)
    env.tests["source"] = lambda view: isinstance(view, SourceView)
    env.tests["bar"] = lambda view: isinstance(view, BarView)
    env.tests["diff"] = lambda view: isinstance(view, DiffView)
    env.tests["notice"] = lambda view: isinstance(view, NoticeView)
    return env


_ENV = _environment()


def environment() -> Environment:
    """The environment, exposed so tests can assert its policy rather than guess."""
    return _ENV


@dataclass(frozen=True, slots=True)
class Page:
    """A view set plus the header that introduces it.

    The chrome is three strings, not a view vocabulary: crumb, headline, lede.
    The headline is computed from the bar when there is one, so the title and
    the drawing cannot disagree. Everything else a reader sees is a `View`.
    """

    views: ViewSet
    record: Record | None = None
    eyebrow: str = ""
    headline: str = ""
    lede: str = ""
    captured_at: str | None = None


def _first_bar(views: ViewSet) -> BarView | None:
    return next((view for view in views.views if isinstance(view, BarView)), None)


def headline_for(views: ViewSet) -> str:
    """The page's one-line answer, when a bar carries it."""
    bar = _first_bar(views)
    if bar is None or bar.status is None:
        return ""
    return f"{measured(bar.value)} vs {line(bar.threshold)} → {bar.status}"


def eyebrow_for(record: Record | None) -> str:
    if record is None:
        return ""
    payload = record.payload
    if isinstance(payload, RunPayload):
        return f"Scoring-rule test · {payload.rule_id}"
    if isinstance(payload, FindingPayload):
        return f"Finding · {payload.rule_id}"
    if isinstance(payload, GatePayload):
        return f"Gate · {payload.base_run} → {payload.head_run}"
    return record.kind


def lede_for(views: ViewSet, record: Record | None) -> str:
    """The run's own sentence for the row the page opens with.

    Not editorial copy: it is the verdict's `detail`, which is what the command
    printed for that row. A page that wants a different sentence can pass one.
    """
    bar = _first_bar(views)
    if bar is None or record is None or not isinstance(record.payload, RunPayload):
        return ""
    # The shared projection carries the scenario in `title` (the label is the
    # sentence the bar draws beside it); a hand-built bar may use either.
    names = {bar.label, bar.title}
    return next(
        (verdict.detail for verdict in record.payload.verdicts if verdict.scenario in names),
        "",
    )


def captured_for(record: Record | None) -> str | None:
    if record is None:
        return None
    payload = record.payload
    if isinstance(payload, RunPayload):
        return payload.captured_at
    return record.provenance.checked_at


def page(
    views: ViewSet,
    *,
    record: Record | None = None,
    eyebrow: str | None = None,
    headline: str | None = None,
    lede: str | None = None,
    captured_at: str | None = None,
) -> Page:
    """Compose a page, filling only what the caller left out."""
    return Page(
        views=views,
        record=record,
        eyebrow=eyebrow if eyebrow is not None else eyebrow_for(record),
        headline=headline if headline is not None else headline_for(views),
        lede=lede if lede is not None else lede_for(views, record),
        captured_at=captured_at if captured_at is not None else captured_for(record),
    )


def render_page(page_obj: Page) -> str:
    """Render a standalone document for one page."""
    try:
        return _ENV.get_template("base.html").render(page=page_obj)
    except TemplateError as exc:  # pragma: no cover - a template bug, not input
        raise ShareError(f"share template failed: {exc}") from exc


def render_fragment_page(page_obj: Page) -> str:
    """Render the inner HTML of a page, for embedding in a host document."""
    try:
        return _ENV.get_template("fragment.html").render(page=page_obj)
    except TemplateError as exc:  # pragma: no cover - a template bug, not input
        raise ShareError(f"share template failed: {exc}") from exc


def render(
    views: ViewSet,
    *,
    record: Record | None = None,
    eyebrow: str | None = None,
    headline: str | None = None,
    lede: str | None = None,
    captured_at: str | None = None,
) -> str:
    """Render a `ViewSet` as a standalone HTML document.

    The named arguments are the optional header (`record` supplies the crumb
    and date; the bar supplies the headline). Omit them and they are derived.
    """
    return render_page(
        page(views, record=record, eyebrow=eyebrow, headline=headline, lede=lede, captured_at=captured_at)
    )


def render_fragment(
    views: ViewSet,
    *,
    record: Record | None = None,
    eyebrow: str | None = None,
    headline: str | None = None,
    lede: str | None = None,
    captured_at: str | None = None,
) -> str:
    """Render a `ViewSet` as a fragment for a host page."""
    return render_fragment_page(
        page(views, record=record, eyebrow=eyebrow, headline=headline, lede=lede, captured_at=captured_at)
    )


def write(
    views: ViewSet,
    out: Path,
    *,
    fragment: bool = False,
    record: Record | None = None,
    eyebrow: str | None = None,
    headline: str | None = None,
    lede: str | None = None,
    captured_at: str | None = None,
) -> Path:
    """Write one page to `out`, creating parent directories."""
    text = (
        render_fragment(
            views,
            record=record,
            eyebrow=eyebrow,
            headline=headline,
            lede=lede,
            captured_at=captured_at,
        )
        if fragment
        else render(
            views,
            record=record,
            eyebrow=eyebrow,
            headline=headline,
            lede=lede,
            captured_at=captured_at,
        )
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    return out
