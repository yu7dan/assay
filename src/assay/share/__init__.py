"""The share layer: a `ViewSet` rendered as a page.

    from assay.share import load, render
    bundle = load("share/records/sn22-scoring-rule-test.json")
    print(render(bundle.views, record=bundle.record))

`assay share <page.json>` is the command form. The page is static: one file, no
network, no JavaScript.

Share owns no record or view type. `assay.records` owns `Record` and `ViewSet`;
`assay.views.views_for(record)` owns the projection between them (shared with
the TUI). This package only draws what it is handed.
"""

from __future__ import annotations

from .page import (
    Bundle,
    ShareError,
    bundle_to_text,
    decode,
    load,
    output_name,
    safe_url,
    view_to_obj,
    views_from_obj,
    views_to_obj,
)
from .render import (
    Page,
    captured_for,
    environment,
    eyebrow_for,
    headline_for,
    lede_for,
    page,
    render,
    render_fragment,
    render_fragment_page,
    render_page,
    write,
)

__all__ = [
    "Bundle",
    "Page",
    "ShareError",
    "bundle_to_text",
    "captured_for",
    "decode",
    "environment",
    "eyebrow_for",
    "headline_for",
    "lede_for",
    "load",
    "output_name",
    "page",
    "render",
    "render_fragment",
    "render_fragment_page",
    "render_page",
    "safe_url",
    "view_to_obj",
    "views_from_obj",
    "views_to_obj",
    "write",
]
