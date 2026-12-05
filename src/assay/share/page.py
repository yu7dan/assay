"""What `assay share` reads: a `Record` and the `ViewSet` it is drawn with.

Both types belong to `assay.records`; this module adds no vocabulary. It adds
two things a file needs and a dataclass does not:

* a strict JSON encoding for the view set (the `record/1` schema covers the
  record, not the views), so a page on disk carries its own source excerpt —
  `SourceView.lines` is the text, and the page opens offline without the
  repository;
* a URL whitelist at the point a link enters the page. `records.Link` is a
  pair of strings; a decoded page must not be able to carry `javascript:`.

The file is either:

    {"record": <record/1>, "views": [<view/1>, ...]}     # a share page
    <record/1>                                            # a bare record

A bare record renders the views its payload implies (`assay.views`); a bundle
renders exactly the views it carries, which is how a page gets its candidate
block and pinned source without either pretending to be a payload field.
"""

from __future__ import annotations

import dataclasses
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path

from .. import records
from ..records import (
    BarView,
    DiffRow,
    DiffView,
    Link,
    NoticeView,
    Record,
    SourceView,
    TableColumn,
    TableRow,
    TableView,
    View,
    ViewSet,
)


class ShareError(ValueError):
    """A page that cannot be read, or a link that cannot be trusted."""


# ---------------------------------------------------------------------------
# links
# ---------------------------------------------------------------------------

_SCHEMES = frozenset({"http", "https"})
_SCHEME_RE = re.compile(r"^([A-Za-z][A-Za-z0-9+.-]*):")


def safe_url(href: str) -> str:
    """Return `href` if it may go in an `href`, else raise.

    A whitelist, not a blacklist: `javascript:` is not special, it is simply not
    on the list. Three escape hatches browsers accept in a scheme are closed
    first — embedded control characters, HTML entities (`&#106;`), and
    backslashes (`\\\\evil.test` becomes `//evil.test` in some parsers).
    """
    if not isinstance(href, str) or not href.strip():
        raise ShareError("link.href: expected a non-empty string")
    value = href.strip()
    if any(ord(char) < 0x20 or ord(char) == 0x7F for char in value):
        raise ShareError(f"link.href: control character in {value!r}")
    if "\\" in value:
        raise ShareError(f"link.href: backslash in {value!r}")
    if "&#" in value:
        raise ShareError(f"link.href: HTML entity in {value!r}")
    match = _SCHEME_RE.match(value.casefold())
    if match is not None:
        if match.group(1) not in _SCHEMES:
            raise ShareError(f"link.href: scheme {match.group(1)!r} is not allowed")
        return value
    if value.casefold().startswith("//"):
        raise ShareError(f"link.href: protocol-relative URL {value!r} is not allowed")
    return value


def _link(value: object, where: str) -> Link:
    obj = _mapping(value, where)
    _keys(obj, where, required=("label", "href"))
    label = _str(obj, "label", where)
    if not label.strip():
        raise ShareError(f"{where}.label: expected a non-empty string")
    return Link(label=label, href=safe_url(_str(obj, "href", where)))


# ---------------------------------------------------------------------------
# strict decoding helpers (the view encoding is ours; keep it as strict as
# record/1, for the same reason: a typo must not become a blank)
# ---------------------------------------------------------------------------


def _mapping(value: object, where: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ShareError(f"{where}: expected an object, got {type(value).__name__}")
    return value


def _keys(
    value: dict[str, object],
    where: str,
    *,
    required: tuple[str, ...] = (),
    optional: tuple[str, ...] = (),
) -> None:
    unknown = sorted(set(value) - set(required) - set(optional))
    if unknown:
        raise ShareError(f"{where}: unknown field(s) {', '.join(unknown)}")
    missing = [name for name in required if name not in value]
    if missing:
        raise ShareError(f"{where}: missing field(s) {', '.join(missing)}")


def _str(value: dict[str, object], key: str, where: str) -> str:
    raw = value.get(key)
    if not isinstance(raw, str) or not raw.strip():
        raise ShareError(f"{where}.{key}: expected a non-empty string")
    return raw


def _text(value: dict[str, object], key: str, where: str) -> str:
    """A string that may be empty (a line of source code)."""
    raw = value.get(key)
    if not isinstance(raw, str):
        raise ShareError(f"{where}.{key}: expected a string")
    return raw


def _opt_str(value: dict[str, object], key: str, where: str) -> str | None:
    raw = value.get(key)
    if raw is None:
        return None
    if not isinstance(raw, str):
        raise ShareError(f"{where}.{key}: expected a string or null")
    return raw


def _num(value: dict[str, object], key: str, where: str) -> float:
    raw = value.get(key)
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise ShareError(f"{where}.{key}: expected a number")
    number = float(raw)
    if not math.isfinite(number):
        raise ShareError(f"{where}.{key}: expected a finite number, got {number}")
    return number


def _int(value: dict[str, object], key: str, where: str) -> int:
    raw = value.get(key)
    if isinstance(raw, bool) or not isinstance(raw, int):
        raise ShareError(f"{where}.{key}: expected an integer")
    return raw


def _seq(value: dict[str, object], key: str, where: str) -> list[object]:
    raw = value.get(key)
    if not isinstance(raw, list):
        raise ShareError(f"{where}.{key}: expected an array")
    return raw


# ---------------------------------------------------------------------------
# view/1 encoding
# ---------------------------------------------------------------------------

_VIEW_TYPE: dict[type[View], str] = {
    TableView: "table",
    SourceView: "source",
    BarView: "bar",
    DiffView: "diff",
    NoticeView: "notice",
}


def _column(value: object, where: str) -> TableColumn:
    obj = _mapping(value, where)
    _keys(obj, where, required=("key", "label"), optional=("align", "format"))
    align = obj.get("align", "left")
    if align not in ("left", "right"):
        raise ShareError(f"{where}.align: expected left or right")
    return TableColumn(
        key=_str(obj, "key", where),
        label=_str(obj, "label", where),
        align=align,
        format=_opt_str(obj, "format", where) or "",
    )


def _row(value: object, where: str) -> TableRow:
    obj = _mapping(value, where)
    _keys(obj, where, required=("cells",), optional=("status", "glyph", "links"))
    status = _opt_str(obj, "status", where)
    try:
        return TableRow(
            cells=tuple(_text({"v": item}, "v", f"{where}.cells") for item in _seq(obj, "cells", where)),
            status=status,
            glyph=_opt_str(obj, "glyph", where) or "",
            links=tuple(
                _link(item, f"{where}.links[{index}]")
                for index, item in enumerate(_seq(obj, "links", where))
            )
            if "links" in obj
            else (),
        )
    except ValueError as exc:
        raise ShareError(f"{where}: {exc}") from exc


def _view_from_obj(value: object, where: str) -> View:
    obj = _mapping(value, where)
    kind = obj.get("type")
    if not isinstance(kind, str):
        raise ShareError(f"{where}.type: expected one of {', '.join(_VIEW_TYPE.values())}")
    body = {key: item for key, item in obj.items() if key != "type"}
    try:
        if kind == "table":
            _keys(body, where, required=("id", "title", "columns", "rows"), optional=("empty",))
            return TableView(
                id=_str(body, "id", where),
                title=_str(body, "title", where),
                columns=tuple(
                    _column(item, f"{where}.columns[{index}]")
                    for index, item in enumerate(_seq(body, "columns", where))
                ),
                rows=tuple(
                    _row(item, f"{where}.rows[{index}]")
                    for index, item in enumerate(_seq(body, "rows", where))
                ),
                empty=_opt_str(body, "empty", where) or "No rows",
            )
        if kind == "source":
            _keys(
                body,
                where,
                required=("id", "title", "path", "language", "start", "end", "lines"),
                optional=("commit", "highlight", "sha256"),
            )
            return SourceView(
                id=_str(body, "id", where),
                title=_str(body, "title", where),
                path=_str(body, "path", where),
                language=_str(body, "language", where),
                commit=_opt_str(body, "commit", where),
                start=_int(body, "start", where),
                end=_int(body, "end", where),
                lines=tuple(
                    _text({"v": item}, "v", f"{where}.lines") for item in _seq(body, "lines", where)
                ),
                highlight=_int(body, "highlight", where) if "highlight" in body else None,
                sha256=_opt_str(body, "sha256", where),
            )
        if kind == "bar":
            _keys(
                body,
                where,
                required=("id", "title", "label", "value", "threshold"),
                optional=("domain", "status", "glyph"),
            )
            domain_value = body.get("domain", [0.0, 1.0])
            if not isinstance(domain_value, list) or len(domain_value) != 2:
                raise ShareError(f"{where}.domain: expected [low, high]")
            return BarView(
                id=_str(body, "id", where),
                title=_str(body, "title", where),
                label=_str(body, "label", where),
                value=_num(body, "value", where),
                threshold=_num(body, "threshold", where),
                domain=(_num({"v": domain_value[0]}, "v", where), _num({"v": domain_value[1]}, "v", where)),
                status=_opt_str(body, "status", where),
                glyph=_opt_str(body, "glyph", where) or "",
            )
        if kind == "diff":
            _keys(body, where, required=("id", "title", "rows"))
            return DiffView(
                id=_str(body, "id", where),
                title=_str(body, "title", where),
                rows=tuple(
                    _diff_row(item, f"{where}.rows[{index}]")
                    for index, item in enumerate(_seq(body, "rows", where))
                ),
            )
        if kind == "notice":
            _keys(
                body,
                where,
                required=("id", "title", "level", "text"),
                optional=("actions",),
            )
            return NoticeView(
                id=_str(body, "id", where),
                title=_str(body, "title", where),
                level=_str(body, "level", where),  # records validates the vocabulary
                text=_text(body, "text", where),
                actions=tuple(
                    _link(item, f"{where}.actions[{index}]")
                    for index, item in enumerate(_seq(body, "actions", where))
                )
                if "actions" in body
                else (),
            )
    except (TypeError, ValueError) as exc:
        if isinstance(exc, ShareError):
            raise
        raise ShareError(f"{where}: {exc}") from exc
    raise ShareError(f"{where}.type: {kind!r} is not one of {', '.join(_VIEW_TYPE.values())}")


def _diff_row(value: object, where: str) -> DiffRow:
    obj = _mapping(value, where)
    _keys(obj, where, required=("scenario", "base", "head", "change"))
    try:
        return DiffRow(
            scenario=_str(obj, "scenario", where),
            base=_str(obj, "base", where),
            head=_str(obj, "head", where),
            change=_str(obj, "change", where),
        )
    except ValueError as exc:
        raise ShareError(f"{where}: {exc}") from exc


def _plain(value: object) -> object:
    if isinstance(value, (tuple, list)):
        return [_plain(item) for item in value]
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {field.name: _plain(getattr(value, field.name)) for field in dataclasses.fields(value)}
    return value


def view_to_obj(view: View) -> dict[str, object]:
    """Encode one view for a page file. Field order follows the dataclass."""
    return {"type": _VIEW_TYPE[type(view)], **_plain(view)}  # type: ignore[dict-item]


def views_to_obj(views: ViewSet) -> dict[str, object]:
    return {"version": views.version, "views": [view_to_obj(view) for view in views.views]}


def views_from_obj(value: object) -> ViewSet:
    where = "views"
    obj = _mapping(value, where)
    _keys(obj, where, required=("views",), optional=("version",))
    if _opt_str(obj, "version", where) not in (None, records.VIEW_VERSION):
        raise ShareError(f"{where}.version: this build reads {records.VIEW_VERSION!r}")
    return ViewSet(
        views=tuple(
            _view_from_obj(item, f"{where}[{index}]")
            for index, item in enumerate(_seq(obj, "views", where))
        )
    )


# ---------------------------------------------------------------------------
# the page file
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Bundle:
    """One record and the views a page draws it with."""

    record: Record
    views: ViewSet


def decode(text: str) -> Bundle:
    """Decode a page file: a bundle, or a bare record (which gets its own views)."""
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ShareError(f"not JSON: {exc.msg} at line {exc.lineno}") from exc
    obj = _mapping(parsed, "page")
    if "record" in obj or "views" in obj:
        _keys(obj, "page", required=("record", "views"))
        try:
            record = records.from_dict(_mapping(obj["record"], "page.record"))
        except (TypeError, ValueError) as exc:
            raise ShareError(f"page.record: {exc}") from exc
        return Bundle(record=record, views=views_from_obj(obj["views"]))
    try:
        record = records.from_dict(obj)
    except (TypeError, ValueError) as exc:
        raise ShareError(f"page: {exc}") from exc
    # The Record→ViewSet projection belongs to `assay.views` (shared with the
    # TUI). Until it lands, a bare record is refused rather than projected
    # here: two projections is exactly the drift this split exists to prevent.
    try:
        from assay.views import views_for  # type: ignore[import-not-found]
    except ImportError as exc:
        raise ShareError(
            "a bare record needs assay.views.views_for to project its views; "
            "save the page with its view set instead"
        ) from exc
    try:
        return Bundle(record=record, views=views_for(record))
    except ValueError as exc:
        raise ShareError(f"page: {exc}") from exc


def load(path: Path | str) -> Bundle:
    """Read a page file, with its path in any error message.

    A file that is not UTF-8 is a refusal with a sentence, not a traceback: the
    command's contract is exit 2 for a page it cannot read.
    """
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise ShareError(
            f"cannot read {path}: not UTF-8 (invalid byte at offset {exc.start})"
        ) from exc
    except OSError as exc:
        raise ShareError(f"cannot read {path}: {exc.strerror or exc}") from exc
    try:
        return decode(text)
    except ShareError as exc:
        raise ShareError(f"{path}: {exc}") from exc


def bundle_to_text(bundle: Bundle) -> str:
    """The canonical page file: canonical record JSON plus the view encoding."""
    obj = {"record": records.to_dict(bundle.record), "views": views_to_obj(bundle.views)}
    return json.dumps(obj, indent=2, ensure_ascii=False) + "\n"


def output_name(record: Record) -> str:
    """A file name for a record's page, derived so it cannot leave its directory.

    `id` is record data. A record whose id is `../../etc/passwd` must not choose
    where `assay share` writes; the stem keeps `[A-Za-z0-9._-]`, collapses the
    rest, and refuses to start with a dot.
    """
    stem = re.sub(r"[^A-Za-z0-9._-]+", "-", record.id).strip(".-")[:80]
    return f"{stem or 'record'}.html"
