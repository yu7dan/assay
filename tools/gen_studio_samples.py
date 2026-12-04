"""The Audit Studio's command transcripts, printed by the commands themselves.

The studio is a CLI tour — ten panels, each a command and what it prints — and
five of those panels were typed by hand. A typed transcript rots in a way nobody
notices: the page keeps its shape and its numbers quietly stop being the
command's. Two had already drifted. `assay report` showed four rows and a `…`
where the command prints seven and a "What broke" section, and `assay fidelity`
showed three lines, which is not what the command prints at all — it prints a
header, an agreement line and a table of the worst miners.

So the six that can be re-run without a chain are generated here, into the JSON
the site renders:

    conformance   `assay conformance`                 six golden vectors, exit 0
    health        `assay health --snapshot <json>`     a saved board for one subnet
    init          `assay init my_subnet_adapter.py`   the scaffold's two lines
    report        `assay report <json> -f markdown`   a saved run as a table
    fidelity      `assay fidelity --snapshot <json>`  the model against a recorded read
    diff          `assay run <adapter> --diff <json>`  what a saved run moved

`health` was the last hand-typed panel, and it was the one that could not be
made generated until the command could read a saved payload: the studio cannot
run Python, so a board whose only input is the chain was a table someone copied.
`assay health --snapshot` is that input, and the payload it reads is committed
beside it and re-derived below.

`fidelity` needs a weight snapshot, and the one it names is committed:
`docs/evidence/weights-sn64-2026-12-04.json`, read from finney at 12:01Z. Its
sha256 travels in the payload beside the transcript, so a reader can hash the
input to the panel they are looking at — and re-run it with no chain access.
That read records the block it was taken at, so the panel names a state of the
chain and not a date.

`diff` needs the same kind of input, and `--diff` takes a saved run: two of them
are committed beside the snapshot — `run-single-sample.json`, the mechanism as it
is, and `run-per-coldkey.json`, the same suite against the coldkey-aggregating
variant. Both are `assay run -f json` bytes, written by this file and compared to
a fresh run in `--check`, so the panel cannot show a pair the run would not
produce today. The panel's own command names the baseline path, which is why the
pair is committed at the path it prints rather than kept in a temp directory.

The `| head -N` or `| tail -N` in a displayed command is a claim about the
transcript, so the slice is the one place that implements it (`_head`, `_tail`),
not the renderer.

The same bytes land in two repositories, because `site/` deploys alone and this
one is what CI can see: `docs/evidence/studio-samples.json` is the record, and
`site/lib/studio-samples.json` is the copy the pages import. One function writes
both, so they cannot disagree; `make status-check` fails when either is stale.

Run:  make studio-samples      (rewrite the pair, the record and the site copy)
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

#: `run --diff` compares a saved run with a fresh one, so the saved one is a
#: file. The panel shows the command that names these paths, which is why they
#: are committed under the names the transcript prints.
DIFF_ADAPTER = "examples/per_coldkey.py"
DIFF_BASELINE = "docs/evidence/run-single-sample.json"
DIFF_CURRENT = "docs/evidence/run-per-coldkey.json"
#: The two adapters the pair was measured from, in the order they were written.
DIFF_RUNS = (
    (DIFF_BASELINE, "examples/single_sample.py"),
    (DIFF_CURRENT, DIFF_ADAPTER),
)
#: The line naming the baseline, the repair table, the summary, the caveat and
#: the blank line the command ends on; the transcript is the tail of its output,
#: because the run table above it is what the `--suggest` panel already shows.
DIFF_LINES = 15

#: The run `report` re-renders. The template is finding 1 on `docs/FINDINGS.md`,
#: so the panel and the findings page show the same three failures from the same
#: run — one fact, one home.
REPORT_ADAPTER = "examples/real/subnet_template.py"

#: The board the health panel renders, and the subnet it shows. `assay health`
#: joins two committed reads — a scan for what was paid, a registry pass for the
#: slots, burn and age — so its export is a fact about those two files and not
#: about the chain today. The payload is written below and read back by
#: `--snapshot`; the two dates live inside it, because a file name is a bad place
#: to keep two of them.
HEALTH = "docs/evidence/health-board.json"
HEALTH_SUBNET = 82


def _head(text: str, n: int) -> str:
    """What `| head -n` prints: the first n lines, each keeping its newline."""
    return "".join(line + "\n" for line in text.splitlines()[:n])


def _tail(text: str, n: int) -> str:
    """What `| tail -n` prints: the last n lines, each keeping its newline."""
    return "".join(line + "\n" for line in text.splitlines()[-n:])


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


def _panel(
    shown: str,
    argv: list[str],
    *,
    head: int | None = None,
    tail: int | None = None,
    cwd: Path | None = None,
) -> dict:
    """A card body: the command a reader would run, then what it printed."""
    text, code = _capture(argv, cwd=cwd)
    if head is not None:
        text = _head(text, head)
    if tail is not None:
        text = _tail(text, tail)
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


def diff() -> dict:
    """What the second run moved, measured against the first.

    The command reads the committed baseline and prints its repair table, its
    one-line summary and its own caveat — the caveat is the point: these are two
    mechanisms side by side, not one mechanism repaired, and the tool says so in
    the transcript rather than in a caption beside it. The transcript is the
    command's tail; the run table above it is what `--suggest` already shows, and
    the pair behind the table is in `docs/evidence/`.
    """
    return _panel(
        f"assay run {DIFF_ADAPTER} --diff {DIFF_BASELINE} | tail -{DIFF_LINES}",
        ["run", DIFF_ADAPTER, "--diff", DIFF_BASELINE, "--no-color"],
        tail=DIFF_LINES,
    )


def health() -> dict:
    """One subnet's board, rendered from the export the command wrote.

    The panel and the payload are two renderings of one board: `-f json` writes
    the file, `--snapshot` reads it back with no chain and no `data/` scan, and
    the four lines under the caption are the command's markdown — including the
    caption, which names the two reads the row was joined from. No `| head`: the
    whole output is five lines, and a card that cuts a five-line answer teaches a
    reader to pipe a command that does not need it.
    """
    return _panel(
        f"assay health --snapshot {HEALTH} --netuid {HEALTH_SUBNET} -f markdown",
        [
            "health",
            "--snapshot",
            str(ROOT / HEALTH),
            "--netuid",
            str(HEALTH_SUBNET),
            "-f",
            "markdown",
        ],
    )


def health_payload(scratch: Path) -> str:
    """The board as `assay health -f json` writes it, byte for byte.

    Written through `-o` rather than re-serialised here, for the same reason the
    run pair is: the file has to be the command's output, or the panel is a
    picture of a board again.
    """
    dest = scratch / "health.json"
    _capture(["health", "-f", "json", "-o", str(dest)])
    return dest.read_text(encoding="utf-8")


def _run_json(adapter: str, dest: Path) -> str:
    """One `assay run -f json` report, byte for byte the file it wrote."""
    _capture(["run", adapter, "-f", "json", "-o", str(dest), "--no-color"])
    return dest.read_text(encoding="utf-8")


def runs(scratch: Path) -> dict[str, str]:
    """The pair, as `assay run -f json` writes it now.

    `-o` and not stdout: the file *is* the command's output, and writing it
    through the CLI is what makes the committed bytes reproducible rather than
    re-serialised here. The seed is the default, so the pair records the same
    conditions and `--diff` compares instead of refusing.
    """
    return {
        rel: _run_json(adapter, scratch / f"{index}.json")
        for index, (rel, adapter) in enumerate(DIFF_RUNS)
    }


def payload() -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp)
        samples = {
            "conformance": conformance(),
            "health": health(),
            "init": init(scratch),
            "report": report(scratch),
            "fidelity": fidelity(),
            "diff": diff(),
        }
    snapshot = ROOT / SNAPSHOT
    board = ROOT / HEALTH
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
        "board": _board(HEALTH, board),
        "runs": {rel: _describe(ROOT / rel) for rel, _ in DIFF_RUNS},
        "samples": samples,
    }


def _board(rel: str, path: Path) -> dict:
    """The saved health board, by its hash and by the two reads it joins."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    return {
        "path": rel,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "as_of_scan": payload.get("as_of_scan"),
        "as_of_registry": payload.get("as_of_registry"),
        "subnets": len(payload.get("subnets") or []),
        "repro": f"assay health --snapshot {rel}",
    }


def _describe(path: Path) -> dict:
    """A committed run, named by what ran and by the hash of its bytes."""
    return {
        "mechanism": json.loads(path.read_text(encoding="utf-8"))["mechanism"],
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }


def render() -> str:
    return json.dumps(payload(), indent=2, ensure_ascii=False) + "\n"


def _stale(path: Path, fresh: str) -> bool:
    return not path.is_file() or path.read_text(encoding="utf-8") != fresh


def _fresh_evidence() -> dict[str, str]:
    """Every committed file this script re-derives, measured once per run.

    The run pair and the health board are the same kind of file: bytes a command
    writes today from inputs committed beside it. One temporary directory for
    all of them, because two adapters and a board written twice is how a
    transcript and its payload end up from different runs.
    """
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp)
        return {**runs(scratch), HEALTH: health_payload(scratch)}


def main(argv: list[str]) -> int:
    fresh = _fresh_evidence()
    stale = [rel for rel, text in fresh.items() if _stale(ROOT / rel, text)]

    if "--check" in argv:
        for rel in stale:
            print(
                f"{rel} is not what its command writes today;"
                " run `make studio-samples`",
                file=sys.stderr,
            )
        if stale:
            return 1
        print(f"{', '.join(fresh)} are the bytes their commands write today")
    else:
        for rel, text in fresh.items():
            path = ROOT / rel
            if _stale(path, text):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
                print(f"wrote {path.relative_to(ROOT)}")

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
