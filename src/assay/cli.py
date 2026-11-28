"""assay command line.

Exit codes are the contract with CI:
    0  every scenario held
    1  at least one scenario broke the mechanism
    2  usage / loading error
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__, conformance, report as report_mod, runner
from .mechanism import load_mechanism
from .scenarios import ALL_SCENARIOS

TEMPLATE = '''"""An assay adapter for a Bittensor subnet.

Wrap your subnet's actual reward logic in `score()`. The only contract is:

    score(batch, evaluate) -> {uid: weight in [0, 1]}

`evaluate(response)` returns a noisy quality estimate — it stands in for
whatever expensive judgement your validator really does.

Run:  assay run {filename}
"""

from __future__ import annotations

from assay import Batch, Mechanism, Response


class MyMechanism(Mechanism):
    name = "my-subnet"

    def score(self, batch: Batch, evaluate) -> dict[int, float]:
        weights: dict[int, float] = {{}}
        for resp in batch.responses:
            # TODO: this is the naive version — it trusts one noisy sample and
            # does not deduplicate. Run `assay` and watch it fail.
            weights[resp.uid] = evaluate(resp)
        return weights


MECHANISM = MyMechanism()
'''


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="assay",
        description="Assay a Bittensor subnet's incentive mechanism against a library of adversaries.",
    )
    p.add_argument("--version", action="version", version=f"assay {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="run the attack library against a mechanism")
    run.add_argument("mechanism", help="path to a .py file exposing a Mechanism")
    run.add_argument("--scenario", "-s", action="append", help="run only these scenarios (repeatable)")
    run.add_argument("--format", "-f", choices=["table", "json", "markdown"], default="table")
    run.add_argument("--out", "-o", help="write the report to a file instead of stdout")
    run.add_argument("--seed", type=int, default=0)
    run.add_argument("--sigma", type=float, default=0.12, help="evaluator noise (default 0.12)")
    run.add_argument("--no-color", action="store_true")

    sub.add_parser("list", help="list the adversaries in the library")

    conf = sub.add_parser("conformance", help="check btauth/1 against the published golden vectors")
    conf.add_argument("--format", "-f", choices=["table", "json"], default="table")
    conf.add_argument("--no-color", action="store_true")

    init = sub.add_parser("init", help="scaffold a mechanism adapter")
    init.add_argument("path", help="where to write the adapter (e.g. assay_my_subnet.py)")

    return p


def cmd_run(args: argparse.Namespace) -> int:
    try:
        load_mechanism(args.mechanism)
    except Exception as exc:
        print(f"assay: cannot load mechanism: {exc}", file=sys.stderr)
        return 2

    try:
        scenarios = runner.ordered_scenarios(args.scenario, ALL_SCENARIOS)
    except KeyError as exc:
        print(f"assay: {exc}", file=sys.stderr)
        return 2

    def on_scenario(scenario, verdict):
        if args.format == "table" and not args.no_color:
            mark = {"PASS": "\033[32m·\033[0m", "FAIL": "\033[31mx\033[0m"}.get(verdict.status, "·")
            print(f"  {mark} {scenario.name}", file=sys.stderr, end="\r")

    rep = runner.run_all(
        scenarios,
        lambda: load_mechanism(args.mechanism),
        seed=args.seed,
        eval_sigma=args.sigma,
        on_scenario=on_scenario,
    )
    warnings = runner.sanity_check(rep)

    if args.format == "json":
        text = report_mod.render_json(rep, warnings)
    elif args.format == "markdown":
        text = report_mod.render_markdown(rep, warnings)
    else:
        text = report_mod.render_table(rep, color=not args.no_color)
        if warnings:
            text += "\n" + "\n".join(f"  ⚠️  {w}" for w in warnings) + "\n"

    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"wrote {args.out}", file=sys.stderr)
    else:
        print(text)

    return rep.exit_code()


def cmd_list(_args: argparse.Namespace) -> int:
    print(report_mod.render_list(cls() for cls in ALL_SCENARIOS))
    return 0


def cmd_conformance(args: argparse.Namespace) -> int:
    checks = conformance.run_conformance()
    if args.format == "json":
        import json

        print(
            json.dumps(
                [{"check": c.name, "status": c.status, "detail": c.detail} for c in checks],
                indent=2,
            )
        )
    else:
        print(conformance.render(checks, color=not args.no_color))
    return 0 if all(c.status != "FAIL" for c in checks) else 1


def cmd_init(args: argparse.Namespace) -> int:
    path = Path(args.path)
    if path.exists():
        print(f"assay: {path} already exists", file=sys.stderr)
        return 2
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(TEMPLATE.format(filename=path.name), encoding="utf-8")
    print(f"wrote {path}")
    print(f"next:  assay run {path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    handlers = {
        "run": cmd_run,
        "list": cmd_list,
        "conformance": cmd_conformance,
        "init": cmd_init,
    }
    return handlers[args.command](args)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
