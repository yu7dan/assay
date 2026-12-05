"""Standalone parser for ``assay ext``.

The main command registry is owned by another v1 module. This parser is kept
thin and side-effect free so it can be wired into that registry later without
changing the report or its formatting.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from ..capability.types import ItemStatus
from .loader import ExtReport, build_report
from .view import report_view, status_glyph, viewset_json


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="assay ext", description="Inspect assay extensions."
    )
    sub = parser.add_subparsers(dest="command", required=True)
    listing = sub.add_parser(
        "list",
        help="show active, shadowed, disabled, untrusted, and invalid extensions",
    )
    listing.add_argument(
        "--json", action="store_true", help="emit a machine-readable report"
    )
    listing.add_argument(
        "--trust-project",
        action="store_true",
        help="trust this workspace's project extensions for this run only",
    )
    listing.add_argument(
        "--trust-always",
        action="store_true",
        help="remember this workspace's current project extensions as trusted",
    )
    listing.add_argument(
        "--no-extensions",
        action="store_true",
        help="load only builtins (no user or project code)",
    )
    listing.add_argument(
        "--cwd", default=".", help="workspace to inspect (default: current directory)"
    )
    return parser


def _display_path(path: str, root: str) -> str:
    try:
        return Path(path).relative_to(root).as_posix()
    except ValueError:
        return path


def _table(report: ExtReport) -> str:
    if report.trusted and report.trust_persisted:
        trust = "trusted (remembered)"
    elif report.trusted:
        trust = "trusted (this run)"
    else:
        trust = "untrusted"
    extensions = (
        "enabled" if report.extensions_enabled else "disabled (--no-extensions)"
    )
    lines = [
        f"workspace   {report.workspace}",
        f"trust       {trust}  ({report.workspace_hash[:12]})",
        f"extensions  {extensions}",
    ]
    if not report.entries:
        lines.append("")
        lines.append("no extensions found")
        for warning in report.warnings:
            lines.append(f"WARN  {warning}")
        if report.trust_error:
            lines.append(f"ERROR  {report.trust_error}")
        return "\n".join(lines) + "\n"

    rows = [
        (
            status_glyph(entry.status),
            entry.name,
            entry.kind,
            entry.status.value,
            entry.source.level,
            entry.source.provider_name,
            _display_path(entry.source.path, report.workspace),
            entry.reason,
        )
        for entry in report.entries
    ]
    headers = (
        "GLYPH",
        "NAME",
        "KIND",
        "STATUS",
        "LEVEL",
        "PROVIDER",
        "SOURCE",
        "REASON",
    )
    widths = [
        max(len(str(row[index])) for row in [headers, *rows])
        for index in range(len(headers))
    ]
    lines.append("")
    lines.append(
        "  ".join(
            header.ljust(widths[index]) for index, header in enumerate(headers)
        ).rstrip()
    )
    for row in rows:
        lines.append(
            "  ".join(
                str(value).ljust(widths[index]) for index, value in enumerate(row)
            ).rstrip()
        )
    lines.append("")
    summary = {
        status.value: report.count(status)
        for status in (
            ItemStatus.ACTIVE,
            ItemStatus.SHADOWED,
            ItemStatus.DISABLED,
            ItemStatus.SUPPRESSED,
            ItemStatus.UNTRUSTED,
            ItemStatus.INVALID,
        )
        if report.count(status)
    }
    noun = "extension" if len(report.entries) == 1 else "extensions"
    lines.append(
        f"{len(report.entries)} {noun}: "
        + ", ".join(f"{count} {name}" for name, count in summary.items())
    )
    if not report.trusted and report.extensions_enabled:
        lines.append(
            "project extensions stay untrusted until `--trust-project` (this run) "
            "or `--trust-always` (remember)"
        )
    for warning in report.warnings:
        lines.append(f"WARN  {warning}")
    if report.trust_error:
        lines.append(f"ERROR  {report.trust_error}")
    return "\n".join(lines) + "\n"


def run_list(args: argparse.Namespace) -> int:
    report = build_report(
        Path(args.cwd),
        trust_project=args.trust_project,
        trust_always=args.trust_always,
        no_extensions=args.no_extensions,
    )
    sys.stdout.write(viewset_json(report_view(report)) if args.json else _table(report))
    if report.trust_error:
        sys.stderr.write(f"assay ext: {report.trust_error}\n")
        return 2
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "list":
        return run_list(args)
    return 2
