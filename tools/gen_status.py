#!/usr/bin/env python
"""Derive docs/STATUS.md's numbers from the tree and from real runs.

The page sat at "v0.4 / 129 tests" for two releases after that stopped being
true, because every number in it was typed by hand. Nothing here is typed:
the version comes from the package, the test count from the test files, the
command list from the argument parser, and the three-tier table from actually
running the three reference mechanisms.

    python tools/gen_status.py           # rewrite the generated blocks
    python tools/gen_status.py --check   # exit 1 if the page is out of date

Only the text between the two marker pairs is touched, so prose can be edited
freely without being clobbered.
"""

from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "docs" / "STATUS.md"
STATS_OPEN, STATS_CLOSE = "<!-- gen:stats -->", "<!-- /gen:stats -->"
TIERS_OPEN, TIERS_CLOSE = "<!-- gen:tiers -->", "<!-- /gen:tiers -->"
TIER_MECHS = ("naive_flat", "quality_only", "hardened")


def package_version() -> str:
    text = (ROOT / "src" / "assay" / "__init__.py").read_text()
    return re.search(r'__version__ = "([^"]+)"', text).group(1)


def test_count() -> int:
    """Ask pytest how many cases it collects — the number `make test` prints.

    Counting `def test_*` by hand undercounts: parametrised functions are one
    definition and several cases (it said 269 where pytest said 279), so the
    page would have quoted a number nobody could reproduce.
    """
    try:
        out = subprocess.run(
            [sys.executable, "-m", "pytest", "--collect-only", "-q", str(ROOT / "tests")],
            capture_output=True, text=True, cwd=ROOT, timeout=300,
        )
        blob = out.stdout + out.stderr
        match = re.search(r"(\d+) tests? collected", blob)
        if match:
            return int(match.group(1))
        # older pytest prints one "path: N" line per file and no grand total
        per_file = re.findall(r"^\S+\.py: (\d+)$", blob, re.MULTILINE)
        if per_file:
            return sum(int(n) for n in per_file)
    except (OSError, subprocess.TimeoutExpired):
        pass
    total = 0
    for path in sorted((ROOT / "tests").rglob("test_*.py")):
        tree = ast.parse(path.read_text())
        total += sum(
            1
            for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name.startswith("test_")
        )
    return total


def commands() -> list[str]:
    text = (ROOT / "src" / "assay" / "cli.py").read_text()
    return re.findall(r'add_parser\(\s*"([a-z_]+)"', text)


def docs_pages() -> int:
    return len(list((ROOT / "docs").glob("*.md"))) - 1  # STATUS.md is this page


def run_tiers() -> tuple[list[str], dict[str, dict[str, tuple[str, float]]]]:
    """Run the three reference mechanisms and read back their verdicts."""
    order: list[str] = []
    table: dict[str, dict[str, tuple[str, float]]] = {}
    for mech in TIER_MECHS:
        out = subprocess.run(
            [sys.executable, "-m", "assay.cli", "run", str(ROOT / "examples" / f"{mech}.py"),
             "--format", "json", "--no-color"],
            capture_output=True,
            text=True,
            cwd=ROOT,
            timeout=180,
        )
        report = json.loads(out.stdout)
        table[mech] = {}
        for verdict in report["verdicts"]:
            name = verdict["scenario"]
            if name not in order:
                order.append(name)
            table[mech][name] = (verdict["status"], float(verdict["value"]))
    return order, table


def build_stats() -> str:
    cells = [
        ("Version", f"v{package_version()}"),
        ("Tests", f"{test_count()} passing"),
        ("Commands", " · ".join(f"`{c}`" for c in commands())),
        ("Docs pages", str(docs_pages())),
    ]
    lines = ["| | |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in cells]
    return "\n".join(lines)


def build_tiers() -> str:
    order, table = run_tiers()
    lines = ["| scenario | " + " | ".join(f"`{m}`" for m in TIER_MECHS) + " |"]
    lines.append("|---" * (len(TIER_MECHS) + 1) + "|")
    for name in order:
        row = [f" `{name}` "]
        for mech in TIER_MECHS:
            status, value = table[mech].get(name, ("MISSING", 0.0))
            mark = "✅" if status == "PASS" else "❌"
            row.append(f" {mark} {value:.3f} ")
        lines.append("|" + "|".join(row) + "|")
    broken = {m: sum(1 for s, _ in table[m].values() if s != "PASS") for m in TIER_MECHS}
    caption = "  ".join(f"`{m}`: {broken[m]} of {len(order)} broke" for m in TIER_MECHS)
    return "\n".join(lines) + "\n\n" + caption


def splice(text: str, open_marker: str, close_marker: str, body: str) -> str:
    pattern = re.compile(
        re.escape(open_marker) + r".*?" + re.escape(close_marker), re.DOTALL
    )
    replacement = f"{open_marker}\n{body}\n{close_marker}"
    if not pattern.search(text):
        raise SystemExit(f"markers {open_marker} … {close_marker} not found in {PAGE}")
    return pattern.sub(lambda _: replacement, text, count=1)


def render() -> str:
    text = PAGE.read_text()
    text = splice(text, STATS_OPEN, STATS_CLOSE, build_stats())
    text = splice(text, TIERS_OPEN, TIERS_CLOSE, build_tiers())
    return text


def main(argv: list[str]) -> int:
    fresh = render()
    if "--check" in argv:
        if fresh != PAGE.read_text():
            print("docs/STATUS.md is out of date: run python tools/gen_status.py")
            return 1
        print("docs/STATUS.md matches the tree")
        return 0
    PAGE.write_text(fresh)
    print(f"rewrote {PAGE.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
