"""The Audit Studio's command transcripts, printed by the commands themselves.

The studio is a CLI tour — nine panels, each a command and what it prints — and
four of those panels were typed by hand. A typed transcript rots in a way nobody
notices: the page keeps its shape and its numbers quietly stop being the
command's. Two had already drifted. `assay report` showed four rows and a `…`
where the command prints seven and a "What broke" section, and `assay fidelity`
showed three lines, which is not what the command prints at all — it prints a
header, an agreement line and a table of the worst miners.

So the four that can be re-run without a chain are generated here, into the JSON
the site renders:

    conformance   `assay conformance`                 six golden vectors, exit 0
    init          `assay init my_subnet_adapter.py`   the scaffold's two lines
    report        `assay report <json> -f markdown`   a saved run as a table
    fidelity      `assay fidelity --snapshot <json>`  the model against a recorded read

`fidelity` needs a weight snapshot, and the one it names is committed:
`docs/evidence/weights-sn64-2026-12-04.json`, read from finney at 12:01Z. Its
sha256 travels in the payload beside the transcript, so a reader can hash the
input to the panel they are looking at — and re-run it with no chain access.
That read records the block it was taken at, so the panel names a state of the
chain and not a date.

The `| head -N` in a displayed command is a claim about the transcript, so the
slice is the one place that implements it (`_head`), not the renderer.

The same bytes land in two repositories, because `site/` deploys alone and this
one is what CI can see: `docs/evidence/studio-samples.json` is the record, and
`site/lib/studio-samples.json` is the copy the pages import. One function writes
both, so they cannot disagree; `make status-check` fails when either is stale.

Run:  make studio-samples      (rewrite both)
      make status-check        (exit 1 if the committed JSON no longer matches)
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
#: The record, in this repository, where `make status-check` and the tests can
#: reach it. CI clones this tree and not the site's.
RECORD = ROOT / "docs" / "evidence" / "studio-samples.json"
#: The copy the site imports. Absent in CI, which is why it is checked only when
#: it is there — the same rule `gen_findings.py` uses for its site payload.
SITE = ROOT.parent / "site" / "lib" / "studio-samples.json"

#: The recorded chain read the fidelity panel is computed from. Committed beside
#: the generator so the panel has an input a reader can download and hash; the
#: command line in the panel names this exact path.
SNAPSHOT = "docs/evidence/weights-sn64-2026-12-04.json"

#: The run `report` re-renders. The template is finding 1 on `docs/FINDINGS.md`,
#: so the panel and the findings page show the same three failures from the same
#: run — one fact, one home.
REPORT_ADAPTER = "examples/real/subnet_template.py"


def _head(text: str, n: int) -> str:
    """What `| head -n` prints: the first n lines, each keeping its newline."""
    return "".join(line + "\n" for line in text.splitlines()[:n])


def _capture(argv: list[str], *, cwd: Path | None = None) -> tuple[str, int]:
    """One command, in this process, with its stdout returned.

    In process rather than `.venv/bin/assay`, because that path exists on a
    developer's machine and not in CI — `make status-check` went red on main for
    four commits the last time a generator shelled out to the console script.
    """
    from assay import cli as cli_mod
    from assay.stubs import fresh_import_state

    out, err = io.StringIO(), io.StringIO()
    previous = Path.cwd()
    try:
        if cwd is not None:
            os.chdir(cwd)
        with fresh_import_state(), redirect_stdout(out), redirect_stderr(err):
            code = cli_mod.main(argv)
    finally:
        os.chdir(previous)
    return out.getvalue(), int(code)


def _panel(shown: str, argv: list[str], *, head: int | None = None, cwd: Path | None = None) -> dict:
    """A card body: the command a reader would run, then what it printed."""
    text, code = _capture(argv, cwd=cwd)
    if head is not None:
        text = _head(text, head)
    return {"exit": code, "out": f"$ {shown}\n{text}"}


def conformance() -> dict:
    return _panel("assay conformance", ["conformance", "--no-color"], head=11)


def init(scratch: Path) -> dict:
    # The scaffold writes a file, so it writes one into a temporary directory and
    # the transcript shows the name it was given. Exit 0 is "created".
    return _panel(
        "assay init my_subnet_adapter.py",
        ["init", "my_subnet_adapter.py"],
        cwd=scratch,
    )


def report(scratch: Path) -> dict:
    """A saved run, re-rendered as the markdown a pull request can carry.

    The run is recorded here first — `assay report` reads a JSON artifact and
    nothing else — and the eleven lines end on the last verdict row, so the
    transcript shows a whole table rather than a table cut off by a card.
    """
    artifact = scratch / "assay-report.json"
    _capture(["run", REPORT_ADAPTER, "-f", "json", "-o", str(artifact), "--no-color"])
    return _panel(
        "assay report assay-report.json --format markdown | head -11",
        ["report", str(artifact), "--format", "markdown", "--no-color"],
        head=11,
    )


def fidelity() -> dict:
    """The model against a committed read, through the line that names its block.

    Eleven lines end on the verdict's own explanation: the header, the block the
    read was taken at, the four facts it was measured from, and the agreement
    line. The per-uid table starts on the twelfth and is cut, because the panel
    is about whether the model holds, and the table is what `assay fidelity`
    prints when a reader runs it themselves.
    """
    return _panel(
        f"assay fidelity --snapshot {SNAPSHOT} | head -11",
        ["fidelity", "--snapshot", str(ROOT / SNAPSHOT), "--no-color"],
        head=11,
    )


def payload() -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp)
        samples = {
            "conformance": conformance(),
            "init": init(scratch),
            "report": report(scratch),
            "fidelity": fidelity(),
        }
    snapshot = ROOT / SNAPSHOT
    return {
        "generated_by": "tools/gen_studio_samples.py",
        "note": (
            "Each `out` is one command's own stdout, with the exit code beside it. "
            "Edit the command or the generator, never this file: `make status-check` "
            "compares it to a fresh run."
        ),
        "evidence": {
            "path": SNAPSHOT,
            "sha256": hashlib.sha256(snapshot.read_bytes()).hexdigest(),
            "netuid": json.loads(snapshot.read_text(encoding="utf-8"))["netuid"],
            "repro": f"assay fidelity --snapshot {SNAPSHOT}",
        },
        "samples": samples,
    }


def render() -> str:
    return json.dumps(payload(), indent=2, ensure_ascii=False) + "\n"


def _stale(path: Path, fresh: str) -> bool:
    return not path.is_file() or path.read_text(encoding="utf-8") != fresh


def main(argv: list[str]) -> int:
    fresh = render()
    targets = [RECORD] + ([SITE] if SITE.parent.is_dir() else [])

    if "--check" in argv:
        for path in targets:
            if _stale(path, fresh):
                print(f"{path} is stale — run `make studio-samples`", file=sys.stderr)
                return 1
        print(f"{RECORD.relative_to(ROOT)} matches the commands it shows")
        return 0

    for path in targets:
        if _stale(path, fresh):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(fresh, encoding="utf-8")
            print(f"wrote {path}")
        else:
            print(f"{path} already current")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
