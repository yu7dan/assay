"""Generate terminal-output SVGs from real assay runs.

Why not a screenshot: screenshots go stale, blur on HiDPI, and cannot be
regenerated when the tool changes. This renders the actual stdout of an actual
command into vector text, so the image in the README is always the real output
of the real code — and anyone can re-run the generator to prove it.

    python tools/render_terminal_svg.py

Writes into assets/.
"""

from __future__ import annotations

import html
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"


@dataclass(frozen=True)
class Theme:
    bg: str = "#0d1117"
    chrome: str = "#161b22"
    border: str = "#30363d"
    text: str = "#c9d1d9"
    dim: str = "#6e7681"
    green: str = "#3fb950"
    red: str = "#f85149"
    amber: str = "#d29922"
    cyan: str = "#79c0ff"
    font_size: int = 12
    line_height: int = 19
    char_width: float = 7.2
    pad_x: int = 22
    pad_y: int = 18
    title_height: int = 34


def classify(line: str, theme: Theme) -> str:
    """Pick a colour for one line of terminal output."""
    stripped = line.strip()
    if not stripped:
        return theme.text
    # status badges come first in the table rows
    if re.match(r"^\s*PASS\b", line):
        return theme.green
    if re.match(r"^\s*FAIL\b", line):
        return theme.red
    if re.match(r"^\s*SKIP\b", line):
        return theme.amber
    if stripped.startswith("✗"):
        return theme.red
    if stripped.startswith("·"):
        return theme.dim
    # box drawing and rules
    if stripped and all(ch in "─━ ═" for ch in stripped):
        return theme.border
    if stripped.startswith("assay") or "mechanism:" in stripped:
        return theme.cyan
    if stripped.startswith("$ "):
        return theme.cyan
    if stripped.startswith("⚠"):
        return theme.amber
    return theme.text


def render(lines: list[str], *, title: str, theme: Theme, command: str | None = None) -> str:
    body = ([f"$ {command}", ""] if command else []) + lines
    # strip trailing blanks so the window does not end with dead space
    while body and not body[-1].strip():
        body.pop()

    longest = max((len(l) for l in body), default=40)
    width = int(round(longest * theme.char_width)) + theme.pad_x * 2
    height = theme.title_height + theme.pad_y * 2 + len(body) * theme.line_height

    out: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{html.escape(title)}">',
        f"  <title>{html.escape(title)}</title>",
        "  <style>",
        f"    .t {{ font-family: ui-monospace, SFMono-Regular, 'SF Mono', Menlo, "
        f"Consolas, 'Liberation Mono', monospace; font-size: {theme.font_size}px; "
        f"white-space: pre; }}",
        "  </style>",
        f'  <rect width="{width}" height="{height}" rx="10" fill="{theme.bg}"/>',
        f'  <path d="M 0 10 A 10 10 0 0 1 10 0 L {width - 10} 0 A 10 10 0 0 1 {width} 10 '
        f'L {width} {theme.title_height} L 0 {theme.title_height} Z" fill="{theme.chrome}"/>',
        f'  <line x1="0" y1="{theme.title_height}" x2="{width}" y2="{theme.title_height}" '
        f'stroke="{theme.border}" stroke-width="1"/>',
        f'  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="10" '
        f'fill="none" stroke="{theme.border}" stroke-width="1"/>',
    ]

    # window chrome: three dots and a title
    dot_y = theme.title_height / 2
    for i, colour in enumerate(("#ff5f57", "#febc2e", "#28c840")):
        out.append(f'  <circle cx="{20 + i * 18}" cy="{dot_y}" r="5.5" fill="{colour}"/>')
    out.append(
        f'  <text class="t" x="{width / 2}" y="{dot_y + 4}" text-anchor="middle" '
        f'font-size="11" fill="{theme.dim}">{html.escape(title)}</text>'
    )

    y = theme.title_height + theme.pad_y + theme.font_size
    for line in body:
        colour = classify(line, theme)
        weight = ' font-weight="600"' if re.match(r"^\s*(PASS|FAIL|SKIP)\b", line) else ""
        out.append(
            f'  <text class="t" x="{theme.pad_x}" y="{y}" fill="{colour}"{weight}>'
            f"{html.escape(line.rstrip())}</text>"
        )
        y += theme.line_height

    out.append("</svg>")
    return "\n".join(out) + "\n"


#: Where each image should stop, so the picture makes one point instead of
#: repeating what the prose already says.
CUT_MARKERS = {
    "terminal-quality-only.svg": "scenarios broke your mechanism",
    "terminal-hardened.svg": "all scenarios held",
    "terminal-scan.svg": "how to read this",
}


def trim(lines: list[str], filename: str) -> list[str]:
    """Keep the header, the table, and the headline result. Drop the rest."""
    marker = CUT_MARKERS.get(filename)
    if marker:
        for i, line in enumerate(lines):
            if marker in line:
                kept = lines[: i + 1]
                break
        else:
            kept = lines
    else:
        kept = lines

    if filename.endswith("scan.svg"):
        kept = kept + ["", "  ... ranked by supply structure; see README for the full method"]

    while kept and not kept[-1].strip():
        kept.pop()
    return kept


def run(cmd: list[str]) -> str:
    result = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    # assay exits 1 when scenarios fail, which is the demo we want — so the
    # return code is deliberately ignored, but a crash is not
    if result.returncode not in (0, 1):
        sys.stderr.write(result.stderr)
        raise SystemExit(f"command failed: {' '.join(cmd)}")
    return result.stdout


def main() -> None:
    ASSETS.mkdir(exist_ok=True)
    theme = Theme()

    jobs = [
        (
            "terminal-quality-only.svg",
            "assay — a competent first-pass mechanism, still loses 5 of 7",
            ["assay", "run", "examples/quality_only.py", "--no-color"],
        ),
        (
            "terminal-hardened.svg",
            "assay — the reference mechanism holds every scenario",
            ["assay", "run", "examples/hardened.py", "--no-color"],
        ),
        (
            "terminal-scan.svg",
            "assay scan — 14 of the largest subnets",
            ["assay", "scan", "--top", "14", "--no-color"],
        ),
    ]

    for filename, title, cmd in jobs:
        text = run(cmd)
        lines = trim(text.splitlines(), filename)
        svg = render(lines, title=title, theme=theme, command=" ".join(cmd))
        (ASSETS / filename).write_text(svg, encoding="utf-8")
        print(f"wrote assets/{filename}  ({len(svg)} bytes)")


if __name__ == "__main__":
    main()
