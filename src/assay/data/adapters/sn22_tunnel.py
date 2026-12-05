"""Drive SN22's real mechanism with synthetic miners.

SN22 (desearch) is the first third-party subnet assay has been able to judge.
Until this file existed, `assay check` had produced zero verdicts on code it did
not write: every attempt died at import on `torch`, `desearch` or `vali_objects`,
and the honest report said so — exit 3, a scaffold, no verdict.

It turns out the wall was not conceptual. Two things were wrong, both mechanical:

  * Python version. The repository needs 3.10+ for `X | None` annotations; the
    first virtualenv built on this machine was 3.9 and failed with
    `TypeError: unsupported operand type(s) for |`.
  * Dependencies. `scoring.py` imports pyarrow directly. `pip install -r
    requirements.txt` — seven packages, no GPU, no torch — is the whole fix.

`assay check` reported both as "could not import the rule", which is true and
useless: it names the symptom and not the remedy.

What this file demonstrates is the wind-tunnel shape. Build the input a subnet's
validator would receive, from miners whose behaviour is known, and read what the
mechanism does with them. Four miners, one mechanism:

    honest    -> pass    (ok)
    lazy      -> fail    (text_not_from_html)
    stolen    -> fail    (content_mismatch)
    text_lie  -> fail    (text_not_from_html)

All four are correct. SN22 defends.

A note on how this result was nearly wrong. The first run passed `min_samples=3`
to `score()`, and `stolen` came back `pass` — a copying miner surviving. That
looks like a vulnerability and is not one: the mechanism's own `MIN_SAMPLES` is
10, and its `MIN_MISMATCHES` is 5, so three samples can never reach the failure
threshold. The constants live in the subnet's source; a harness that substitutes
its own has manufactured a defect. Any threshold this file uses is imported from
`neurons.validators.scoring`, never chosen.

    python3.12 -m venv /tmp/sn22 && /tmp/sn22/bin/pip install -r requirements.txt
    git clone --depth 1 https://github.com/desearch-ai/subnet-22 /tmp/probe22
    /tmp/sn22/bin/python examples/real/sn22_tunnel.py

Prints one line per synthetic miner. Exit 0 when every verdict matches the
expectation, 1 otherwise.
"""
from __future__ import annotations

import hashlib
import io
import sys
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/probe22").resolve()
if not (REPO / "neurons").is_dir():
    raise SystemExit(f"not an SN22 checkout: {REPO}")
sys.path.insert(0, str(REPO))

import pyarrow.parquet as pq  # noqa: E402

from desearch.extraction import EXTRACTION_V2, extract  # noqa: E402
from desearch.extraction.schema import PAGE_SCHEMA  # noqa: E402
from neurons.validators import scoring as S  # noqa: E402

URLS = [f"https://example.com/page-{i}" for i in range(20)]
HTML = {
    url: (
        f"<html><head><title>T{url[-1]}</title></head>"
        f"<body><h1>Head {url[-1]}</h1>"
        f"<p>Paragraph number {url[-1]} with words.</p></body></html>"
    ).encode()
    for url in URLS
}
SEED = S.sample_seed("task-1", "validator-hk")
NOW = datetime.now(timezone.utc)

# Fields the subnet's own Page dataclass does not own. Anything Page does own is
# taken from extraction: overriding even one of them (this file once forced
# `text_mode`) fails the integrity check, because the row no longer describes
# what the shipped HTML actually contains.
_PAGE_FIELDS = set(extract("<p>x</p>", "u").__dataclass_fields__)
SCHEMA_ONLY = {
    "final_url": None,
    "status": 200,
    "error": None,
    "fetched_at": NOW,
    "elapsed_ms": 5,
    "content_type": "text/html",
    "html_bytes": 0,
    "html": None,
    "html_sha256": "",
    "json_ld_types": [],
    "modified": "",
    "site_name": "",
    "image": "",
    "section": "",
    "tags": [],
    "breadcrumbs": [],
    "entity": "",
    "ld": "",
    "paywalled": None,
    "robots": [],
    "extraction": EXTRACTION_V2,
}


def row_from(url: str, html: bytes, *, text: str | None = None) -> dict:
    """One row, shaped exactly as the subnet's extractor would emit it."""
    page = extract(html, url)
    row = asdict(page)
    row.update({k: v for k, v in SCHEMA_ONLY.items() if k not in _PAGE_FIELDS})
    row["url"] = url
    row["final_url"] = url
    row["html"] = html
    row["html_bytes"] = len(html)
    row["html_sha256"] = hashlib.sha256(html).hexdigest()
    if text is not None:
        row["text"] = text
    row["text_sha256"] = hashlib.sha256(row["text"].encode()).hexdigest()
    return row


def _write(rows: list[dict]) -> bytes:
    import pyarrow as pa

    buf = io.BytesIO()
    pq.write_table(pa.Table.from_pylist(rows, schema=PAGE_SCHEMA), buf)
    return buf.getvalue()


def judge(kind: str) -> dict:
    if kind == "honest":
        rows = [row_from(u, HTML[u]) for u in URLS]
    elif kind == "lazy":
        # Claims all twenty pages, ships no HTML for any of them.
        rows = [row_from(u, b"") for u in URLS]
    elif kind == "stolen":
        # One page's answer pasted across every assigned URL.
        rows = [row_from(u, HTML[URLS[0]]) for u in URLS]
    elif kind == "text_lie":
        # Real HTML, fabricated text: the integrity check re-extracts and catches it.
        rows = [
            row_from(u, HTML[u], text="Made up content that is not in the page.")
            for u in URLS
        ]
    else:
        raise ValueError(kind)

    data = _write(rows)
    parsed, _kept = S.load_upload(data, URLS, SEED)
    if parsed is None:
        return {"verdict": "rejected-at-parse"}

    fetched = {u: S.FetchedPage(status=200, html=HTML[u].decode()) for u in URLS}
    out = S.score(
        parsed,
        URLS,
        fetched,
        SEED,
        # Both thresholds belong to the subnet. Chosen ones manufacture defects.
        min_samples=S.MIN_SAMPLES,
        match_ratio=0.5,
    )
    return {k: out.get(k) for k in ("verdict", "reason", "sampled", "mismatched")}


EXPECTED = {"honest": "pass", "lazy": "fail", "stolen": "fail", "text_lie": "fail"}


def main() -> int:
    bad = 0
    for kind, want in EXPECTED.items():
        got = judge(kind)
        ok = got.get("verdict") == want
        bad += not ok
        mark = "ok  " if ok else "WRONG"
        print(f"{mark} {kind:9} expected={want:5} got={got}")
    print()
    if bad:
        print(f"{bad} verdict(s) did not match the expectation")
    else:
        print("SN22 defends against all four synthetic miners.")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
