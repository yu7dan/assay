"""assay command line.

Exit codes are the contract with CI:
    0  every scenario held
    1  at least one measured past the line, or at least one scenario was not modelled
    2  usage / loading error
"""

from __future__ import annotations

import argparse
import hashlib as _hashlib
import json
import sys
from pathlib import Path

from . import (
    __version__,
    conformance,
    deliverables,
    diff as diff_mod,
    report as report_mod,
    runner,
)
from .mechanism import load_mechanism
from .scenarios import ALL_SCENARIOS

TEMPLATE = '''"""An assay adapter for a Bittensor subnet.

Wrap your subnet's actual reward logic in `score()`. The only contract is:

    score(batch, evaluate) -> {{uid: weight in [0, 1]}}

`evaluate(response)` returns a noisy quality estimate — it stands in for
whatever expensive judgement your validator really does.

Run:  assay run {filename}
"""

from __future__ import annotations

from assay import Batch, Mechanism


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


def build_parser() -> argparse.ArgumentParser:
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
    # live-chain replay
    run.add_argument(
        "--netuid", type=int, help="replay against this real subnet's miner distribution"
    )
    run.add_argument("--network", default="finney", help="finney (mainnet), test, or local")
    run.add_argument(
        "--honest-count", type=int, default=32, help="cap real miners included (default 32)"
    )
    run.add_argument("--no-adversaries", action="store_true", help="real miners only, no injected adversaries")
    run.add_argument("--snapshot", help="use this saved metagraph snapshot instead of the network")
    run.add_argument("--cached", action="store_true", help="use the cache, never hit the network")
    run.add_argument(
        "--suggest",
        action="store_true",
        help="under each failure, print the smallest edit its criterion implies",
    )
    run.add_argument(
        "--diff",
        metavar="BASELINE.json",
        help="compare this run with a saved `assay run -f json` report, scenario by "
        "scenario; refuses a baseline measured under other conditions",
    )

    cons = sub.add_parser(
        "consensus",
        help="run validator-side scenarios through stake-weighted consensus",
    )
    cons.add_argument("mechanism", help="path to a .py file exposing a Mechanism")
    cons.add_argument("--scenario", "-s", action="append", help="run only these (repeatable)")
    cons.add_argument("--format", "-f", choices=["table", "json", "markdown"], default="table")
    cons.add_argument("--out", "-o", help="write the report to a file instead of stdout")
    cons.add_argument("--seed", type=int, default=0)
    cons.add_argument("--sigma", type=float, default=0.12)
    cons.add_argument("--no-color", action="store_true")

    sub.add_parser("list", help="list the adversaries in the library")

    scan = sub.add_parser(
        "scan", help="profile many subnets and rank by reward concentration"
    )
    scan.add_argument("--netuids", help="comma-separated netuids, e.g. 1,4,8,64")
    scan.add_argument(
        "--top",
        type=int,
        default=None,
        help="when --netuids is omitted, scan the N largest subnets by neuron count "
        "(default 20; --full-network scans every one)",
    )
    scan.add_argument(
        "--full-network",
        action="store_true",
        help="scan every registered subnet — the payload records how many the "
        "chain listed, so a later page cannot call the scan the whole network "
        "when it was not",
    )
    scan.add_argument("--network", default="finney")
    scan.add_argument("--workers", type=int, default=4, help="parallel fetches (default 4)")
    scan.add_argument("--min-neurons", type=int, default=8, help="skip smaller subnets")
    scan.add_argument("--format", "-f", choices=["table", "json", "markdown"], default="table")
    scan.add_argument("--out", "-o", help="write the report to a file")
    scan.add_argument("--refresh", action="store_true", help="ignore the metagraph cache")
    scan.add_argument("--no-color", action="store_true")

    health = sub.add_parser(
        "health",
        help="what a new miner faces, subnet by subnet: slots, payout, stage",
    )
    health.add_argument(
        "--stage",
        help="only show one lifecycle stage (new, launched, open, nearly-full, listed, held, void)",
    )
    health.add_argument(
        "--only-enterable",
        action="store_true",
        help="only subnets a new miner can register into and be paid on",
    )
    health.add_argument("--netuid", type=int, help="one subnet")
    health.add_argument(
        "--snapshot",
        help="render a saved `assay health -f json` export instead of reading data/ — "
        "the rows, its stage counts and both read dates come from the file",
    )
    health.add_argument("--format", "-f", choices=["table", "json", "markdown"], default="table")
    health.add_argument("--out", "-o", help="write the report to a file")
    health.add_argument("--no-color", action="store_true")

    fid = sub.add_parser(
        "fidelity",
        help="verify the harness's weights-into-rewards model against the chain",
    )
    fid.add_argument("--netuid", type=int, help="subnet to check")
    fid.add_argument("--network", default="finney")
    fid.add_argument("--mechid", type=int, default=0, help="mechanism index (default 0)")
    fid.add_argument("--snapshot", help="read a saved weight snapshot instead of the chain")
    fid.add_argument("--save", help="write the weight snapshot to this path")
    fid.add_argument("--refresh", action="store_true", help="ignore the cache")
    fid.add_argument("--worst", type=int, default=10, help="how many rows to show (default 10)")
    fid.add_argument("--format", "-f", choices=["table", "json"], default="table")
    fid.add_argument("--no-color", action="store_true")

    check = sub.add_parser(
        "check",
        help="scan a subnet repository, generate an adapter, and run the suite",
    )
    check.add_argument(
        "repo",
        nargs="?",
        help="path to a cloned subnet repository (omit when using --netuid)",
    )
    check.add_argument(
        "--netuid",
        type=int,
        help="resolve the repository from this netuid's on-chain identity, then check it",
    )
    check.add_argument("--network", default="finney", help="network for --netuid (default finney)")
    check.add_argument("--function", help="name the scoring function explicitly")
    check.add_argument("--scenario", "-s", action="append", help="run only these scenarios")
    check.add_argument("--format", "-f", choices=["table", "json"], default="table")
    check.add_argument("--keep-adapter", action="store_true", help="keep the generated adapter")
    check.add_argument(
        "--suggest",
        action="store_true",
        help="under each failure, print the smallest edit its criterion implies",
    )
    check.add_argument(
        "--strict-imports",
        action="store_true",
        help="refuse when the rule's imports are missing instead of substituting placeholders",
    )
    check.add_argument(
        "--no-scaffold",
        action="store_true",
        help="do not write assay_adapter.py when the rule cannot be called generically",
    )
    check.add_argument(
        "--install",
        action="store_true",
        help=(
            "build an isolated environment from the repository's dependency file "
            "and read the rule with its real dependencies instead of placeholders"
        ),
    )
    check.add_argument(
        "--env-timeout",
        type=float,
        default=1800.0,
        help="seconds to allow the dependency install (default: 1800)",
    )
    check.add_argument(
        "--probe-top",
        type=int,
        default=5,
        help="ask this many top-ranked candidates the empty-submission question (default: 5)",
    )
    check.add_argument(
        "--probe-ok",
        action="store_true",
        help="exit 0 when the empty-submission probe passes, instead of 4",
    )
    check.add_argument(
        "--probe-timeout",
        type=float,
        default=120.0,
        help="seconds to allow the empty-submission probe (default: 120)",
    )
    check.add_argument("--seed", type=int, default=0)
    check.add_argument("--no-color", action="store_true")

    rate = sub.add_parser(
        "rate",
        help="score subnets on observed supply structure",
    )
    rate.add_argument("--netuid", type=int, action="append", help="subnet(s) to rate")
    rate.add_argument("--top", type=int, default=12, help="rate this many of the largest subnets")
    rate.add_argument("--network", default="finney")
    rate.add_argument("--store", help="history directory to read for the trend component")
    rate.add_argument("--format", "-f", choices=["table", "detail", "json"], default="table")
    rate.add_argument("--no-color", action="store_true")

    hist = sub.add_parser(
        "history",
        help="record subnet observations over time and compare them",
    )
    hist.add_argument("--netuid", type=int, action="append", help="subnet(s) to record or read")
    hist.add_argument("--top", type=int, help="record this many of the largest subnets")
    hist.add_argument(
        "--full-network",
        action="store_true",
        help="record every registered subnet — no size cut-off, so the panel "
        "grows with the network instead of falling behind it",
    )
    hist.add_argument("--record", action="store_true", help="take a new observation")
    hist.add_argument("--all", action="store_true", help="show every subnet that has history")
    hist.add_argument("--network", default="finney")
    hist.add_argument("--store", help="override the history directory")
    hist.add_argument("--report", action="store_true",
                      help="write a dated markdown report to --out (default: "
                      "reports/structure-<date>.md)")
    hist.add_argument("--html", action="store_true",
                      help="write a standalone HTML report to --out (default: "
                      "reports/structure-<date>.html)")
    hist.add_argument("--csv", action="store_true",
                      help="write recorded observations as CSV — the evidence under the report; "
                           "narrowed by --netuid when one is given")
    hist.add_argument("--csv-docs", action="store_true",
                      help="print what each CSV column means, as markdown")
    hist.add_argument("--out", help="where to write the report or the CSV")
    hist.add_argument("--format", "-f", choices=["table", "json"], default="table")
    hist.add_argument("--no-color", action="store_true")

    live = sub.add_parser("live", help="inspect a real subnet's miner distribution")
    live.add_argument("--netuid", type=int, required=True)
    live.add_argument("--network", default="finney", help="finney (mainnet), test, or local")
    live.add_argument("--snapshot", help="read this saved snapshot instead of the network")
    live.add_argument("--cached", action="store_true", help="use the cache, never hit the network")
    live.add_argument("--save", help="write the snapshot to this path")
    live.add_argument("--json", action="store_true", help="machine-readable output")
    live.add_argument("--no-color", action="store_true")

    conf = sub.add_parser("conformance", help="check btauth/1 against the published golden vectors")
    conf.add_argument("--format", "-f", choices=["table", "json"], default="table")
    conf.add_argument("--no-color", action="store_true")

    gate = sub.add_parser(
        "gate",
        help="compare a PR's base and head adapters; fail only on a newly THROUGH scenario",
    )
    gate.add_argument("--base", required=True, help="the base branch's adapter .py")
    gate.add_argument("--head", required=True, help="the PR's adapter .py")
    gate.add_argument("--seed", type=int, default=0)
    gate.add_argument("--sigma", type=float, default=0.12)
    gate.add_argument("--base-ref", help="the base branch/ref this adapter came from")
    gate.add_argument("--head-ref", help="the head branch/ref this adapter came from")
    gate.add_argument("--base-commit", help="the base commit (when the adapter is outside a checkout)")
    gate.add_argument("--head-commit", help="the head commit (when the adapter is outside a checkout)")
    gate.add_argument("--comment", help="write the PR comment markdown to this path")
    gate.add_argument("--json", dest="json_out", help="write the fingerprint and rows to this path")
    gate.add_argument("--no-color", action="store_true")

    rep = sub.add_parser(
        "report",
        help="run an adapter into an HTML/PDF report, or re-render a saved JSON report",
    )
    rep.add_argument(
        "path",
        help="adapter .py for html/pdf/table/markdown/json, or a saved report "
        "from `assay run -f json`; saved reports must be .json — anything else "
        "is run as an adapter",
    )
    rep.add_argument(
        "--format",
        "-f",
        choices=["table", "markdown", "json", "html", "pdf"],
        default="markdown",
    )
    rep.add_argument("--seed", type=int, default=0, help="seed for an adapter run")
    rep.add_argument(
        "--sigma", type=float, default=0.12, help="evaluator noise for an adapter run"
    )
    rep.add_argument("--out", "-o", help="write to this file instead of stdout")
    rep.add_argument("--no-color", action="store_true")

    exp = sub.add_parser(
        "export",
        help="export recorded reads as structure/1 CSV or JSONL, with SHA256SUMS",
    )
    exp.add_argument("--since", required=True, metavar="YYYY-MM-DD", help="first UTC day, inclusive")
    exp.add_argument("--until", required=True, metavar="YYYY-MM-DD", help="last UTC day, inclusive")
    exp.add_argument("--netuid", type=int, help="export this subnet only")
    exp.add_argument("--format", "-f", choices=["csv", "jsonl"], required=True)
    exp.add_argument("--out", "-o", required=True, metavar="DIR", help="directory to write the export into")
    exp.add_argument("--store", help="override the recorded-history directory")

    share = sub.add_parser(
        "share",
        help="render a Record JSON as a static HTML page (no network, no build step)",
    )
    share.add_argument("record", help="path to a Record JSON file")
    share.add_argument(
        "--out",
        "-o",
        help="write here instead of share/<record-id>.html",
    )
    share.add_argument(
        "--fragment",
        action="store_true",
        help="write only the page body (with its scoped styles), for embedding in a host page",
    )

    init = sub.add_parser("init", help="scaffold a mechanism adapter")
    init.add_argument("path", help="where to write the adapter (e.g. assay_my_subnet.py)")

    rule_p = sub.add_parser("rule", help="rule-level commands")
    rule_sub = rule_p.add_subparsers(dest="rule_command", required=True)
    rule_test = rule_sub.add_parser("test", help="run the suite against a mechanism")
    rule_test.add_argument("mechanism", help="path to a .py file exposing a Mechanism")
    rule_test.add_argument("--json", action="store_true", help="machine-readable report")
    rule_test.add_argument("--seed", type=int, default=0)
    rule_test.add_argument("--sigma", type=float, default=0.12)
    rule_test.add_argument("--no-color", action="store_true")

    open_p = sub.add_parser("open", help="open a workspace and start its .assay journal")
    open_p.add_argument("path", nargs="?", default=".", help="workspace root (default: .)")

    resume_p = sub.add_parser("resume", help="replay a workspace's session journal")
    resume_p.add_argument("path", nargs="?", default=".", help="workspace root (default: .)")
    resume_p.add_argument("--session", dest="session_id", help="a specific session id")

    return p


def _stubbed_dependencies(path) -> list[str]:
    """Packages the mechanism's own module replaced with placeholders.

    The list is process-global (`assay.stubs.STUBBED`) because one run loads one
    mechanism, and it is only filled when the rule's module is imported — which
    happens on the first score, so this must be read after the run.
    """
    from . import stubs

    return [str(name) for name in getattr(stubs, "STUBBED", [])]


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

    # --- optional baseline to compare against --------------------------------
    # Read, but not yet judged: whether these two runs share conditions cannot
    # be decided until the population is known, and nothing should be measured
    # before that is settled.
    baseline_report = None
    comparison = None
    if args.diff:
        try:
            baseline_report = diff_mod.load(args.diff)
        except diff_mod.Incomparable as exc:
            print(f"assay: {exc}", file=sys.stderr)
            return 3

    # --- optional live-chain population --------------------------------------
    population_builder = None
    header = ""
    if args.netuid is not None or args.snapshot:
        from . import live as live_mod

        try:
            if args.snapshot:
                snapshot = live_mod.load_snapshot(args.snapshot)
            else:
                snapshot = live_mod.fetch_metagraph(
                    args.netuid,
                    network=args.network,
                    use_cache=True,
                    max_age=(
                        float("inf") if args.cached else live_mod.CACHE_TTL_SECONDS
                    ),
                )
        except live_mod.ChainUnavailable as exc:
            print(f"assay: {exc}", file=sys.stderr)
            return 2

        def population_builder(scenario_name: str, snap=snapshot):
            # honest_baseline gets a clean population: injecting adversaries
            # there would guarantee a failing baseline and make every other
            # PASS in the report meaningless.
            return live_mod.population_from_snapshot(
                snap,
                honest_count=args.honest_count,
                adversaries=(scenario_name != "honest_baseline") and not args.no_adversaries,
                seed=args.seed,
            )

        inc = snapshot.incentive_distribution()
        header = (
            f"replaying {snapshot.name or ('netuid ' + str(snapshot.netuid))} "
            f"({snapshot.network}, block {snapshot.block}) — "
            f"{int(inc.get('count', 0))} real miners, gini {inc.get('gini', 0):.3f}"
        )
        if args.format == "table":
            print(f"\n  {header}\n", file=sys.stderr)

    if baseline_report is not None:
        try:
            diff_mod.require_same_conditions(
                baseline_report,
                diff_mod.Conditions(seed=args.seed, sigma=args.sigma, source=header),
                path=args.diff,
            )
            recorded = {v.scenario for v in baseline_report.verdicts}
            selected = [cls().name for cls in scenarios]
            if not recorded.intersection(selected):
                raise diff_mod.Incomparable(
                    f"{args.diff} shares no scenario with the ones selected here "
                    f"({', '.join(selected)}) — nothing would be compared"
                )
        except diff_mod.Incomparable as exc:
            # Every refusal happens before a scenario runs, so no number is
            # printed that could be read as a repair; the reason is the answer.
            print(f"assay: {exc}", file=sys.stderr)
            return 3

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
        population_builder=population_builder,
        suggest=args.suggest,
    )
    rep.source = header
    if baseline_report is not None:
        # The overlap was checked before the run, so this cannot refuse; it is
        # the arithmetic the pre-flight was protecting.
        comparison = diff_mod.compare(baseline_report, rep, baseline=args.diff)
    warnings = runner.sanity_check(rep)
    # A filled-in scaffold imports the rule's module for real, so on a laptop the
    # subnet's dependencies (bittensor, torch) are placeholders. Those verdicts
    # describe the rule as it runs without them — say so, or the number looks
    # like a finding about the subnet.
    stubbed = _stubbed_dependencies(args.mechanism)
    if stubbed:
        warnings.append(
            f"{len(stubbed)} import(s) stubbed ({', '.join(stubbed)}) — the rule ran "
            "without them, so these verdicts describe the rule as it runs without "
            "those packages"
        )

    if args.format == "json":
        text = report_mod.render_json(rep, warnings, comparison)
    elif args.format == "markdown":
        text = report_mod.render_markdown(rep, warnings, comparison)
    else:
        text = report_mod.render_table(rep, color=not args.no_color)
        if warnings:
            text += "\n" + "\n".join(f"  ⚠️  {w}" for w in warnings) + "\n"
        if comparison is not None:
            text += comparison.render_table(color=not args.no_color)

    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"wrote {args.out}", file=sys.stderr)
    else:
        print(text)

    return rep.exit_code()


def cmd_consensus(args: argparse.Namespace) -> int:
    from .validator_scenarios import ALL_CONSENSUS_SCENARIOS

    try:
        load_mechanism(args.mechanism)
    except Exception as exc:
        print(f"assay: cannot load mechanism: {exc}", file=sys.stderr)
        return 2

    selected = list(ALL_CONSENSUS_SCENARIOS)
    if args.scenario:
        wanted = [s.strip() for s in args.scenario]
        known = {c().name for c in ALL_CONSENSUS_SCENARIOS}
        unknown = [w for w in wanted if w not in known]
        if unknown:
            print(
                f"assay: unknown scenario {unknown[0]!r}; known: {', '.join(sorted(known))}",
                file=sys.stderr,
            )
            return 2
        selected = [c for c in ALL_CONSENSUS_SCENARIOS if c().name in wanted]

    rep = runner.run_all_consensus(
        selected,
        lambda: load_mechanism(args.mechanism),
        seed=args.seed,
        eval_sigma=args.sigma,
    )
    rep.source = "validator-side: mechanism runs once per validator, combined by stake"

    warnings: list[str] = []
    informational = [v for v in rep.verdicts if v.status == "SKIP"]
    if informational:
        warnings.append(
            f"{len(informational)} scenario(s) are informational: a hostile validator "
            "overwrites the mechanism's output after it runs, so no scoring rule "
            "prevents the damage. Those numbers measure stake concentration, not your code."
        )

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


def cmd_gate(args: argparse.Namespace) -> int:
    from . import gate as gate_mod

    try:
        base = gate_mod.run_side(args.base, seed=args.seed, sigma=args.sigma)
        head = gate_mod.run_side(args.head, seed=args.seed, sigma=args.sigma)
    except Exception as exc:  # noqa: BLE001 — a load failure is a sentence, not a stack
        print(f"assay: {exc}", file=sys.stderr)
        return 2
    result = gate_mod.compare(
        base, head, seed=args.seed, sigma=args.sigma,
        commit=gate_mod.rule_commit(args.head),
        base_ref=args.base_ref, head_ref=args.head_ref,
        base_commit=args.base_commit or gate_mod.rule_commit(args.base),
        head_commit=args.head_commit or gate_mod.rule_commit(args.head),
    )
    print(gate_mod.render_table(result, color=not args.no_color))
    if args.comment:
        Path(args.comment).write_text(gate_mod.render_comment(result), encoding="utf-8")
        print(f"wrote {args.comment}", file=sys.stderr)
    if args.json_out:
        payload = {
            "fingerprint": result.fingerprint(),
            "failed": result.failed,
            "rows": [
                {"scenario": row.scenario, "base": row.base, "head": row.head,
                 "new_through": row.new_through, "fixed": row.fixed,
                 "still_through": row.still_through}
                for row in result.rows
            ],
        }
        Path(args.json_out).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {args.json_out}", file=sys.stderr)
    if not result.comparable:
        print("assay: base and head do not contain the same scenario set — not comparable",
              file=sys.stderr)
        return 2
    return 1 if result.failed else 0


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


def cmd_fidelity(args: argparse.Namespace) -> int:
    from . import fidelity as fid_mod
    from .live import ChainUnavailable

    if not args.netuid and not args.snapshot:
        print("assay: fidelity needs --netuid or --snapshot", file=sys.stderr)
        return 2

    try:
        if args.snapshot:
            snapshot = fid_mod.load_weight_snapshot(args.snapshot)
        else:
            snapshot = fid_mod.fetch_weights(
                args.netuid,
                network=args.network,
                mechid=args.mechid,
                use_cache=not args.refresh,
            )
    except ChainUnavailable as exc:
        print(f"assay: {exc}", file=sys.stderr)
        return 2
    except FileNotFoundError as exc:
        print(f"assay: {exc}", file=sys.stderr)
        return 2

    if args.save:
        import json

        Path(args.save).write_text(json.dumps(snapshot.to_dict()), encoding="utf-8")
        print(f"wrote weight snapshot to {args.save}", file=sys.stderr)

    if not snapshot.rows:
        print(
            "assay: no validator weight rows on this subnet — nothing to verify "
            "(nobody has set weights this epoch)",
            file=sys.stderr,
        )
        return 2

    result = fid_mod.measure_fidelity(snapshot, worst_n=args.worst)

    if args.format == "json":
        print(fid_mod.render_fidelity_json(result))
    else:
        print(fid_mod.render_fidelity(result, color=not args.no_color))

    # exit code reports whether the model held, so CI can gate on it
    return 0 if result.tvd <= fid_mod.CLOSE else 1


def cmd_scan(args: argparse.Namespace) -> int:
    from . import scan as scan_mod
    from .live import ChainUnavailable

    registered = 0
    if args.full_network and args.top:
        print("assay: --full-network and --top choose the same thing two ways", file=sys.stderr)
        return 2
    if args.netuids:
        try:
            netuids = [int(x.strip()) for x in args.netuids.split(",") if x.strip()]
        except ValueError:
            print("assay: --netuids must be a comma-separated list of integers", file=sys.stderr)
            return 2
    else:
        try:
            listed = scan_mod.list_subnets(
                network=args.network,
                # "full network" has to mean full: a neuron floor of its own
                # default would read 131 of 132 and call it everything.
                min_neurons=0 if args.full_network else args.min_neurons,
                limit=None if args.full_network else (args.top or 20),
            )
        except ChainUnavailable as exc:
            print(f"assay: {exc}", file=sys.stderr)
            return 2
        except Exception as exc:
            print(f"assay: cannot list subnets: {exc}", file=sys.stderr)
            from .env import chain_hint

            print(f"  {chain_hint()}", file=sys.stderr)
            return 2
        netuids = list(listed.netuids)
        registered = listed.registered

    if not netuids:
        print("assay: no subnets to scan", file=sys.stderr)
        return 2

    def progress(done: int, total: int, netuid: int, profile) -> None:
        if args.format == "table":
            mark = "." if profile is not None else "\033[31mx\033[0m"
            print(f"  {done}/{total} netuid {netuid} {mark}", file=sys.stderr, end="\r")

    profiles = scan_mod.scan(
        netuids,
        network=args.network,
        workers=args.workers,
        use_cache=not args.refresh,
        on_progress=progress,
    )
    if args.format == "table":
        print(" " * 48, file=sys.stderr, end="\r")

    # A partial read is reported as partial, in every output format. The first
    # full-network run printed "38 subnets" for a 131-subnet network because 93
    # reads were rate-limited and dropped without a word: the tool reported its
    # own failures as the shape of the network.
    partial = scan_mod.failure_summary()
    if partial:
        print(f"assay: {partial}", file=sys.stderr)
        print(
            f"       {len(profiles)} of {len(net) if (net := netuids) else 0} "
            "subnet(s) were read; the rest are missing from this result.",
            file=sys.stderr,
        )

    if not profiles:
        print("assay: no subnets could be profiled", file=sys.stderr)
        return 2

    if args.format == "json":
        text = scan_mod.render_scan_json(profiles, registered=registered)
    elif args.format == "markdown":
        text = scan_mod.render_scan_markdown(profiles, registered=registered)
    else:
        text = scan_mod.render_scan(
            profiles, color=not args.no_color, registered=registered
        )

    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"wrote {args.out}", file=sys.stderr)
    else:
        print(text)
    return 0


def _find_node(found, candidate):
    """The AST node for a candidate, or None when it cannot be located."""
    import ast

    path = found.resolve(candidate)
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except (SyntaxError, OSError):
        return None, None

    for item in ast.walk(tree):
        if (
            isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
            and item.name == candidate.function
        ):
            # A method and a module-level function can share a name, so a
            # candidate with an owner only matches inside a class.
            inside_class = any(
                isinstance(outer, ast.ClassDef) and item in outer.body
                for outer in ast.walk(tree)
            )
            if candidate.owner and not inside_class:
                continue
            return path, item
    return path, None


def _probe(found, candidates, env_dir, args: argparse.Namespace):
    """Ask each candidate what it does with an empty submission.

    The scanner's ranking is a guess, and on SN22 it guesses a wrapper two ranks
    above the rule that actually decides payouts. The probe does not care which
    one is the rule — it works on any signature — so the useful move is to ask
    every plausible candidate and show what each one does, rather than betting
    the answer on the ranking.
    """
    from . import probe as probe_mod

    results = []
    for candidate in candidates:
        path, node = _find_node(found, candidate)
        if node is None:
            continue
        slots = probe_mod.slots_for(node)
        if not slots:
            continue
        outcome = probe_mod.run(
            repo=str(found.paths_root),
            path=str(path),
            function=candidate.function,
            owner=candidate.owner,
            slots=slots,
            env_dir=env_dir,
            timeout=float(getattr(args, "probe_timeout", 120.0)),
        )
        results.append((candidate, outcome))
    return results or None


PROBE_MEANING = {
    "refuses": (
        "The mechanism will not pay a miner that submitted nothing. That is the\n"
        "  behaviour you want, and it is all this measured: one scenario, not seven."
    ),
    "pays": (
        "A submission carrying nothing was paid. Read the rule before assuming this\n"
        "  is exploitable — an empty request may be a legitimate one in this subnet —\n"
        "  but it is the shape every free-lunch attack starts from."
    ),
}


def _report_probe(results, chosen, args: argparse.Namespace) -> int:
    """Print what each candidate does with nothing, and return the exit code.

    Exit codes say how much was measured, not just whether something failed:

        0  seven scenarios ran and all held
        1  at least one measured past the line, or at least one scenario was not modelled
        2  no scoring function found
        3  found, and nothing could be measured
        4  found, the seven could not run, but the probe answered

    0 would be a lie for a one-scenario answer: it is the code a CI job treats as
    "verified". 4 lets that job choose, and `--probe-ok` lets it say 0 on purpose.
    """
    import json as json_mod

    # The overall answer is driven by what was measured, not by what could not be.
    # Four candidates answering and one that could not be built is a judgement
    # with a caveat, not an unknown: discarding the four would be the same
    # mistake as refusing every subnet in the first place.
    measured = [o for _c, o in results if o.judged]
    if any(o.outcome == "pays" for o in measured):
        worst = "pays"
    elif measured:
        worst = "nothing" if any(o.outcome == "nothing" for o in measured) else "refuses"
    else:
        worst = "unknown"
    unmeasured = len(results) - len(measured)

    if args.format == "json":
        print(
            json_mod.dumps(
                {
                    "probe": worst,
                    "candidates": [
                        {
                            "rule": c.label,
                            "outcome": o.outcome,
                            "detail": o.detail,
                            "returned": o.returned,
                            "arguments": [
                                {"name": s.name, "annotation": s.annotation, "given": s.value}
                                for s in o.slots
                            ],
                        }
                        for c, o in results
                    ],
                },
                indent=2,
            )
        )
        return 1 if worst == "pays" else (4 if worst != "unknown" else 3)

    print("\n  the adapter could not supply this rule's arguments, so the seven", file=sys.stderr)
    print("  scenarios did not run. One question still had an answer:\n", file=sys.stderr)
    print("    what does each candidate do when every miner submits nothing?\n", file=sys.stderr)

    marks = {"refuses": "✓", "nothing": "·", "pays": "✗", "unknown": "?"}
    #: Human words for the probe. `HELD*` keeps the asterisk the CLI always used
    #: for "passed because the miner submitted nothing" — the JSON status is still
    #: `PASS` / `FAIL` / `INVALID`.
    words = {
        "refuses": "HELD",
        "nothing": "HELD*",
        "pays": "THROUGH",
        "unknown": "NOT MODELLED",
    }
    for candidate, outcome in results:
        print(f"    {marks[outcome.outcome]} {words[outcome.outcome]:13} {candidate.label}", file=sys.stderr)
        print(f"      {outcome.detail}", file=sys.stderr)
        filled = ", ".join(
            f"{s.name}={s.value}" for s in outcome.slots if s.value
        )
        if filled:
            print(f"      called with {filled}", file=sys.stderr)
        print(file=sys.stderr)

    if any(o.outcome == "nothing" for _c, o in results):
        print(
            "    HELD* = the rule returned no weights when every miner submitted\n"
            "    nothing — weaker evidence than HELD, and reported as weak.\n",
            file=sys.stderr,
        )

    if unmeasured:
        print(
            f"  {unmeasured} candidate(s) could not be asked; {len(measured)} were.\n"
            "  The answer below covers the ones that were measured.\n",
            file=sys.stderr,
        )

    if worst == "nothing":
        print(
            "  The candidates measured return no weights when there is nothing to\n"
            "  weigh. That is not the same as rejecting the submission — they may\n"
            "  simply propagate emptiness without having noticed. Weak evidence,\n"
            "  and reported as weak.\n",
            file=sys.stderr,
        )

    if worst == "unknown":
        print(
            "  No verdict. The probe could not build an argument or a rule could not\n"
            "  be called; that is a limit of the probe, not of the subnet.\n",
            file=sys.stderr,
        )
    elif worst in PROBE_MEANING:
        print(f"  {PROBE_MEANING[worst]}\n", file=sys.stderr)

    print(
        "  One scenario out of seven, measured without knowing what the subnet's data\n"
        "  looks like: a lower bound, not a verdict on the mechanism.\n",
        file=sys.stderr,
    )

    if worst == "pays":
        return 1
    if worst != "unknown":
        return 0 if getattr(args, "probe_ok", False) else 4
    return 3


def _check_native(path, chosen, args: argparse.Namespace) -> int:
    """Run an assay mechanism found inside a repository. No adapter generated.

    `assay check examples/real` used to reply "no scoring function found" about
    the tool's own reference mechanisms. There is nothing to infer here: the file
    already implements `score(batch, evaluate)`.
    """
    scenarios = runner.ordered_scenarios(args.scenario, ALL_SCENARIOS)
    rep = runner.run_all(
        scenarios, lambda: load_mechanism(path), seed=args.seed, suggest=args.suggest
    )
    rep.source = str(chosen.label)
    warnings = runner.sanity_check(rep)

    if args.format != "json":
        print(
            f"\n  already an assay mechanism · {chosen.label}"
            f"\n  running it directly, no adapter generated\n",
            file=sys.stderr,
        )

    if args.format == "json":
        print(report_mod.render_json(rep, warnings))
    else:
        text = report_mod.render_table(rep, color=not args.no_color)
        if warnings:
            text += "\n" + "\n".join(f"  \u26a0\ufe0f  {w}" for w in warnings) + "\n"
        print(text)
    return rep.exit_code()


def cmd_check(args: argparse.Namespace) -> int:
    """Discover a scoring rule in a repository, wrap it, and run the suite."""
    import tempfile
    from pathlib import Path as _Path

    from . import check as check_mod

    if args.netuid is not None:
        from . import repo as repo_mod

        if args.repo:
            print("assay: give a repository path or --netuid, not both", file=sys.stderr)
            return 2
        try:
            url, subnet_name = repo_mod.repo_url(args.netuid, network=args.network)
            label = f"netuid {args.netuid}" + (f" ({subnet_name})" if subnet_name else "")
            print(f"  {label} publishes {url} on chain — using it", file=sys.stderr)
            target = repo_mod.fetch(url)
            print(f"  repository at {target}", file=sys.stderr)
        except repo_mod.RepoUnavailable as exc:
            print(f"assay: no repository to check — {exc}", file=sys.stderr)
            from .env import chain_hint

            print(f"  {chain_hint()}", file=sys.stderr)
            return 3
    elif not args.repo:
        print("assay: give a repository path, or --netuid to resolve one from the chain", file=sys.stderr)
        return 2
    else:
        target = _Path(args.repo).expanduser()

    if not target.exists():
        print(f"assay: {target} does not exist", file=sys.stderr)
        return 2
    root = target.resolve()
    if root.is_file() and root.suffix != ".py":
        print(f"assay: {target} is not a Python file", file=sys.stderr)
        return 2

    found = check_mod.discover(root)

    if args.function:
        # A function name alone is not enough in a repository of adapters, where
        # every mechanism's method is called `score`. Accept `Owner.method` too.
        def _matches(c) -> bool:
            return args.function in (c.function, f"{c.owner}.{c.function}") or (
                bool(c.owner) and args.function == c.owner
            )

        match = next((c for c in found.candidates if _matches(c)), None)
        if match is None:
            print(f"assay: no function named {args.function!r} scored high enough", file=sys.stderr)
            print(check_mod.render_discovery(found, color=not args.no_color), file=sys.stderr)
            return 2
        chosen = match
    else:
        if args.format == "table":
            print(check_mod.render_discovery(found, color=not args.no_color), file=sys.stderr)
        if found.best is None:
            return 2
        chosen = found.best

    if chosen.assay_native:
        # The file is already an adapter. Wrapping `Mechanism.score` in another
        # wrapper would call it with a float and report nonsense about a
        # repository that needs no inference at all.
        return _check_native(found.resolve(chosen), chosen, args)

    # A built environment is the difference between "could not import the rule"
    # and a verdict. It runs the repository's own install metadata, so it happens
    # only when asked for, and the plan is printed before anything is fetched.
    env_dir = None
    if getattr(args, "install", False):
        from . import env as envmod

        plan = envmod.plan(found.paths_root)
        print("\n  building an environment", file=sys.stderr)
        print("  " + plan.describe().replace("\n", "\n  "), file=sys.stderr)
        print(
            "  this runs the repository's own dependency declarations. "
            "Ctrl-C to stop.",
            file=sys.stderr,
        )
        built = envmod.build(plan, timeout=getattr(args, "env_timeout", 1800.0))
        if built.ok:
            suffix = " (reused)" if built.reused else ""
            print(f"  ✓ ready{suffix}", file=sys.stderr)
            if built.skipped:
                # Named, because a package that did not install is the first
                # thing to check when the rule then fails to import.
                print(
                    f"  ! {len(built.skipped)} package(s) could not be installed and were "
                    "skipped:",
                    file=sys.stderr,
                )
                for spec in built.skipped:
                    print(f"      {spec}", file=sys.stderr)
            print(file=sys.stderr)
            env_dir = built.env_dir
        else:
            print(f"  ✗ could not build the environment — {built.detail}\n", file=sys.stderr)

    tmpdir = _Path(tempfile.mkdtemp(prefix="assay-check-"))
    adapter = check_mod.write_adapter(
        found, chosen, tmpdir / "generated.py",
        stub_imports=not getattr(args, "strict_imports", False),
    )

    # Refuse to report a mechanism failure when the adapter itself is the problem.
    guard, stubbed = check_mod.run_self_check(
        adapter,
        env_dir=env_dir,
        fallback=not getattr(args, "strict_imports", False),
    )
    if guard is not None:
        print(f"\n  could not reproduce this mechanism", file=sys.stderr)
        print(f"  \u2717 {guard}\n", file=sys.stderr)

        # Default for every branch that reaches the `return probe_code` below:
        # a native-library failure never runs a probe, and an unbound name here
        # crashed `assay check` on the first repository that hit it.
        probe_code = 3

        # A refusal that names only the symptom leaves the reader with nothing to
        # do. Both import failures below have one remedy, and it is a flag.
        imports_failed = guard.startswith(
            ("could not import the rule", "importing the rule ran module code")
        )
        if imports_failed and not getattr(args, "install", False):
            from . import env as envmod

            hint = envmod.plan(found.paths_root)
            if hint.source is not None:
                print(
                    f"  This repository declares its dependencies in "
                    f"{hint.source.relative_to(hint.repo)}\n"
                    "  `assay check --install` builds them in an isolated environment and\n"
                    "  reads the rule with them instead of placeholders.\n",
                    file=sys.stderr,
                )
            else:
                print(
                    "  This repository declares no dependencies, so `--install` cannot\n"
                    "  supply them: the module imports something it does not list.\n",
                    file=sys.stderr,
                )

        if guard.startswith("a native library"):
            # Past dependency resolution, into the operating system. Naming the
            # missing file is the entire diagnosis; no pip command produces it.
            print(
                "  The dependencies resolved. What is missing is a system library, which\n"
                "  is not something this tool can install — it belongs to the machine.\n"
                "  A subnet is not at fault, and neither is assay.\n",
                file=sys.stderr,
            )
        elif guard.startswith("importing the rule ran module code"):
            # The refusal is about the module the rule lives in, not the rule.
            # `validator.py` on SN22 builds a Validator at import time, and with
            # its dependencies replaced by placeholders that constructor raises
            # before `proportions()` is ever reached.
            #
            # This used to test `"_Any" in guard`, which is true whenever a
            # stubbed type appears in the rule's *signature* — `-> np.ndarray`
            # with numpy absent renders as `->_gen._Any`. So a rule mis-called
            # with the wrong number of arguments was reported as "the module,
            # not the rule", sending the reader to fix something that was fine.
            # The guard says which failure it is; this reads that, not a string
            # that happens to contain a placeholder name.
            print(
                "  This is the module, not the rule. Importing "
                f"{chosen.path} runs code that\n"
                "  needs "
                f"{', '.join(stubbed)} "
                "— replaced with placeholders here, and those\n"
                "  placeholders cannot be constructed. Nothing the scanner can call.\n"
                "  Writing the adapter by hand avoids importing the module at all.\n",
                file=sys.stderr,
            )
        else:
            print(
                "  Nothing is wrong with the subnet. The scanner wrapped the function it\n"
                f"  found ({chosen.label}) but could not supply the arguments that function\n"
                "  expects, so any verdict from here would describe the wrapper rather\n"
                "  than the mechanism.\n",
                file=sys.stderr,
            )
            # One question still has an answer without knowing the data model:
            # what does the rule do when every miner submits nothing? It needs
            # the emptiest instance of each argument, not a real one.
            #
            # Reported before the scaffold is written and returned after, so a
            # partial measurement never costs the reader the skeleton they would
            # otherwise get.
            how_many = int(getattr(args, "probe_top", 3))
            shortlist = [chosen] + [
                c for c in found.candidates if c is not chosen
            ][: max(0, how_many - 1)]
            probed = _probe(found, shortlist, env_dir, args)
            probe_code = _report_probe(probed, chosen, args) if probed else 3
            # The refusal used to end at "write an adapter by hand", which asks
            # the reader to retype a signature the scanner already parsed. Write
            # the skeleton instead: real signature, the arguments assay can fill,
            # a _need() on each one it cannot.
            if not getattr(args, "no_scaffold", False):
                from . import scaffold as scaffold_mod

                target = (found.base or root) / "assay_adapter.py"
                written = scaffold_mod.write_scaffold(found, chosen, target)
                if written is not None:
                    print(
                        f"  Wrote a starting point: {written}\n"
                        "  It has the rule's real signature and one TODO per argument assay\n"
                        "  cannot fill. Fill them, then: "
                        f"assay run {target}\n",
                        file=sys.stderr,
                    )
                else:
                    print(
                        f"  {target} already exists — not overwriting it.\n",
                        file=sys.stderr,
                    )
        return probe_code

    scenarios = runner.ordered_scenarios(args.scenario, ALL_SCENARIOS)
    rep = runner.run_all(
        scenarios, lambda: load_mechanism(adapter), seed=args.seed, suggest=args.suggest
    )
    rep.source = f"generated from {chosen.label}"
    warnings = runner.sanity_check(rep)

    if stubbed:
        note = (
            f"{len(stubbed)} import(s) stubbed: {', '.join(stubbed)} — the rule ran "
            "without them, so this verdict describes the rule as it behaves here, "
            "not inside its own environment"
        )
        if args.format == "json":
            warnings.append(note)
        else:

            def _c(text: str, code: str) -> str:
                return text if args.no_color else f"{code}{text}{report_mod.RESET}"

            print(
                "\n  "
                + _c("stubbed", report_mod.AMBER)
                + " "
                + ", ".join(stubbed)
                + "\n  "
                + _c(
                    "This machine does not have those modules, so they were "
                    "replaced with\n  placeholders that answer any call but cannot "
                    "compute. A rule that needs\n  them fails above rather than "
                    "scoring a placeholder. --strict-imports\n  refuses instead.",
                    report_mod.DIM,
                ),
                file=sys.stderr,
            )

    if args.format == "json":
        print(report_mod.render_json(rep, warnings))
    else:
        text = report_mod.render_table(rep, color=not args.no_color)
        if warnings:
            text += "\n" + "\n".join(f"  \u26a0\ufe0f  {w}" for w in warnings) + "\n"
        print(text)

    if args.keep_adapter:
        kept = _Path.cwd() / "assay_generated_adapter.py"
        kept.write_text(adapter.read_text(encoding="utf-8"), encoding="utf-8")
        print(f"  adapter kept at {kept}", file=sys.stderr)

    return rep.exit_code()


def cmd_rate(args: argparse.Namespace) -> int:
    from pathlib import Path as _Path

    from . import history as hist_mod
    from . import rate as rate_mod
    from . import scan as scan_mod
    from .live import ChainUnavailable, fetch_metagraph

    store = _Path(args.store).expanduser() if args.store else None

    netuids = list(dict.fromkeys(args.netuid or []))
    if not netuids:
        try:
            netuids = scan_mod.list_active_netuids(network=args.network, limit=args.top)
        except Exception as exc:
            print(f"assay: cannot list subnets: {exc}", file=sys.stderr)
            from .env import chain_hint

            print(f"  {chain_hint()}", file=sys.stderr)
            return 2

    if not netuids:
        print("assay: nothing to rate", file=sys.stderr)
        return 2

    ratings = []
    for netuid in netuids:
        try:
            snap = fetch_metagraph(netuid, network=args.network, use_cache=True)
        except ChainUnavailable as exc:
            print(f"assay: netuid {netuid} skipped — {exc}", file=sys.stderr)
            continue
        except Exception as exc:
            print(f"assay: netuid {netuid} skipped — {type(exc).__name__}", file=sys.stderr)
            continue
        profile = scan_mod.profile_from_snapshot(snap)
        tr = hist_mod.trend(netuid, store=store)
        ratings.append(rate_mod.rate(profile, trend=tr))
        if args.format == "table":
            print(f"  rated netuid {netuid}", file=sys.stderr, end="\r")

    if args.format == "table":
        print(" " * 32, file=sys.stderr, end="\r")

    if not ratings:
        print("assay: no subnets could be rated", file=sys.stderr)
        return 2

    ratings.sort(key=lambda r: r.structural, reverse=True)

    if args.format == "json":
        import json as _json

        if len(ratings) == 1:
            print(rate_mod.render_json(ratings[0]))
        else:
            print(_json.dumps([_json.loads(rate_mod.render_json(r)) for r in ratings], indent=2))
    elif args.format == "detail":
        for r in ratings:
            print(rate_mod.render(r, color=not args.no_color))
    else:
        print(rate_mod.render_table(ratings, color=not args.no_color))
    return 0


def cmd_history(args: argparse.Namespace) -> int:
    from pathlib import Path as _Path

    from . import history as hist_mod
    from .live import ChainUnavailable, fetch_metagraph

    store = _Path(args.store).expanduser() if args.store else None

    # ---- the CSV's own legend ---------------------------------------------
    # Static text, so it prints even when nothing has been recorded yet: a
    # reader holding a CSV from someone else's machine still needs to know what
    # the columns are.
    if args.csv_docs:
        import datetime as _dt

        text = hist_mod.render_csv_dictionary(_dt.date.today().isoformat())
        if args.out:
            out_path = _Path(args.out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(text, encoding="utf-8")
            print(f"wrote {out_path}", file=sys.stderr)
        else:
            print(text, end="")
        return 0

    # ---- record -----------------------------------------------------------
    partial_pass = False
    if args.record:
        if args.top and args.full_network:
            print(
                "assay: --full-network and --top choose the panel two ways; "
                "pick one",
                file=sys.stderr,
            )
            return 2
        netuids = list(args.netuid or [])
        # The registry size travels with the pass. It is the denominator of the
        # report's coverage claim, and it cannot be recovered afterwards: the
        # list this pass ranked is gone by the time the page is written, so the
        # page would have to guess the network's size from the panel's — which
        # is how "130 subnets" came to mean "the network" for four releases.
        network_subnets = 0
        if args.top or args.full_network:
            from . import scan as scan_mod

            try:
                listed = scan_mod.list_subnets(
                    network=args.network,
                    limit=None if args.full_network else args.top,
                )
            except Exception as exc:
                print(f"assay: cannot list subnets: {exc}", file=sys.stderr)
                from .env import chain_hint

                print(f"  {chain_hint()}", file=sys.stderr)
                return 2
            netuids += list(listed.netuids)
            network_subnets = listed.registered
        if not netuids:
            print(
                "assay: --record needs --netuid, --top or --full-network",
                file=sys.stderr,
            )
            return 2

        # Every success is written the moment it lands. The pass used to write
        # once, after the loop, so one read that never returned took the other 106
        # with it (2026-12-03). A partial pass is still worth keeping: it is 106
        # real observations, and the ones that failed are named below.
        written = 0
        too_recent: list[int] = []

        def keep(obs) -> None:
            nonlocal written
            if hist_mod.record([obs], store=store):
                written += 1
                print(f"  recorded netuid {obs.netuid}", file=sys.stderr)
            else:
                too_recent.append(obs.netuid)
                print(
                    f"  netuid {obs.netuid} already read in the last 30 minutes",
                    file=sys.stderr,
                )

        accepted, unread = hist_mod.collect_observations(
            netuids,
            network=args.network,
            on_observation=keep,
            network_subnets=network_subnets,
        )

        print(
            f"\n  {written} observation(s) appended from {len(dict.fromkeys(netuids))} subnet(s)"
            + (f"; {len(too_recent)} already read this half-hour" if too_recent else ""),
            file=sys.stderr,
        )
        if unread:
            # A planned partial pass reports itself. Silence here is how a report
            # ends up calling a 106-subnet panel "the network".
            for netuid, reason in sorted(unread.items()):
                print(f"  unread {netuid} — {reason}", file=sys.stderr)
            print(
                f"  {len(unread)} of {len(dict.fromkeys(netuids))} could not be read; "
                "everything else is recorded",
                file=sys.stderr,
            )
        partial_pass = bool(unread)


    # ---- read -------------------------------------------------------------
    if args.netuid:
        targets = list(dict.fromkeys(args.netuid))
    elif args.all:
        targets = hist_mod.available_netuids(store=store)
    else:
        targets = hist_mod.available_netuids(store=store)

    if not targets:
        print(
            "assay: no history recorded yet.\n"
            "  start with:  assay history --record --top 24",
            file=sys.stderr,
        )
        return 0 if args.record else 2

    trends = [t for t in (hist_mod.trend(n, store=store) for n in targets) if t is not None]
    # Subnets the trend layer refuses to rate. They are still in the store, so
    # the report has to account for them or its coverage figure is wrong by
    # exactly the omission it claims not to make.
    thin = hist_mod.unranked(store=store)

    if args.csv:
        # The export follows the query. `--netuid 28 --csv` used to write the
        # whole store, so a reader checking one subnet's trajectory got a file
        # in which that trajectory was 4 rows out of 122 and nothing said so.
        text = hist_mod.render_csv(
            store=store, netuids=list(args.netuid) if args.netuid else None
        )
        if args.out:
            out_path = Path(args.out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(text, encoding="utf-8")
            rows = text.count("\n") - 1
            scope = (
                f"netuids {', '.join(str(n) for n in dict.fromkeys(args.netuid))}"
                if args.netuid
                else f"{len(hist_mod.available_netuids(store=store))} subnets"
            )
            print(f"wrote {out_path} ({rows} observations, {scope})", file=sys.stderr)
        else:
            print(text, end="")
        return 0

    if not trends and not (args.report or args.html):
        held = [n for n in targets if hist_mod.load(n, store=store)]
        print(
            f"  {len(held)} subnet(s) have only one observation — a trend needs at least two.\n"
            "  run `assay history --record --full-network` again later, on a schedule:\n"
            "  a second pass is what turns one read into a series.",
            file=sys.stderr,
        )
        return 0

    if args.report or args.html:
        import datetime as _dt

        today = _dt.date.today().isoformat()
        as_page = bool(args.html)
        suffix = "html" if as_page else "md"

        # The default name is the one this project publishes and the site serves:
        # `reports/structure-<date>.md`. It used to be `reports/<date>.md`, which is
        # also the name of a report kept unedited as a historical record — so the
        # no-argument invocation overwrote the record it was supposed to sit beside.
        out = Path(args.out) if args.out else Path("reports") / f"structure-{today}.{suffix}"
        out.parent.mkdir(parents=True, exist_ok=True)

        # The panel is computed from the store, not from this invocation: what a
        # reader needs to know is which subnets the whole series covers and how
        # steadily, which no single run can say.
        panel_info = hist_mod.panel(store=store)

        # Which chain these rows came from, as far as the store records it. A
        # block height without the chain in front of it does not identify a
        # state, so the citation needs both or neither.
        chain_note = hist_mod.chain_summary(store=store)

        # The export is built before the page that cites it, because the citation
        # names the export's row count, its last block and -- the identifier that
        # survives the file being rewritten -- its sha256. A hash computed from
        # anything other than the bytes that get written would be a number about
        # a different file, which is the class of defect this whole project is
        # about. So the text is hashed once and written as bytes below.
        csv_name = f"series-{today}.csv"
        csv_text = hist_mod.render_csv(
            store=store, netuids=list(args.netuid) if args.netuid else None
        )
        csv_sha256 = _hashlib.sha256(csv_text.encode("utf-8")).hexdigest()

        # Local wall clock with its offset, plus the same instant in UTC: the
        # footer used to print `%Z`, which is empty on this machine, so the page
        # said "2026-12-02 08:21" with no timezone on a page whose every other
        # timestamp is UTC. A reader cannot place that, and a citation cannot use it.
        now_local = _dt.datetime.now().astimezone()
        generated_local = now_local.strftime("%Y-%m-%d %H:%M %z").strip()
        generated_utc = now_local.astimezone(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")

        cite, stamp = hist_mod.citation(
            version=__version__,
            csv_name=csv_name,
            csv_text=csv_text,
            csv_sha256=csv_sha256,
            generated_local=generated_local,
            generated_utc=generated_utc,
        )

        if as_page:
            from . import render_report as page_mod

            text = page_mod.render(
                trends,
                as_of=today,
                generated=generated_local,
                thin=thin,
                panel_info=panel_info,
                chain=chain_note,
                cite=cite,
                stamp=stamp,
            )
        else:
            text = hist_mod.render_report(
                list(trends),
                as_of=today,
                color=False,
                thin=thin,
                panel_info=panel_info,
                chain=chain_note,
                cite=cite,
                stamp=stamp,
            )

        out.write_text(text + "\n", encoding="utf-8")
        print(f"wrote {out}", file=sys.stderr)

        # The page cites its own export, so the export has to be there. One
        # invocation writes all three: a reader who copies the directory gets a
        # working link, and the scope follows the query the same way `--csv`
        # does, so a `--netuid 28` report is not backed by every subnet's rows.
        csv_out = out.parent / csv_name
        csv_out.write_bytes(csv_text.encode("utf-8"))
        legend_out = out.parent / f"series-{today}.columns.md"
        legend_out.write_text(hist_mod.render_csv_dictionary(today), encoding="utf-8")
        print(f"wrote {csv_out} and {legend_out} (sha256 {csv_sha256[:16]}…)", file=sys.stderr)

        # The export is dated by the run, not by the page's filename, because
        # that is the date the page's text prints and links. So a page written
        # with `--out structure-<some other date>.html` names an export whose
        # date is today's — which is correct and looks like a mistake. Say it,
        # rather than leave a reader to find it.
        named = out.stem.split("-", 1)[1] if out.stem.startswith("structure-") else ""
        if named and named != today:
            print(
                f"  note: the page is named for {named} but its export is dated "
                f"{today} — the run's date, which is what the page links. Rename "
                "the page to match if that is not what you meant.",
                file=sys.stderr,
            )
        # Exit 3 for "measured something, could not measure all of it". The
        # scheduled recorder logs it; a reader who runs it by hand sees it too.
        return 3 if partial_pass else 0

    if args.format == "json" and len(trends) == 1:
        print(hist_mod.render_trend_json(trends[0]))
    elif args.format == "json":
        import json as _json

        print(_json.dumps([_json.loads(hist_mod.render_trend_json(t)) for t in trends], indent=2))
    elif len(trends) == 1:
        print(hist_mod.render_trend(trends[0], color=not args.no_color))
    else:
        print(hist_mod.render_table(trends, color=not args.no_color))
    return 3 if partial_pass else 0


def cmd_live(args: argparse.Namespace) -> int:
    from . import live as live_mod

    try:
        if args.snapshot:
            snapshot = live_mod.load_snapshot(args.snapshot)
        else:
            snapshot = live_mod.fetch_metagraph(
                args.netuid,
                network=args.network,
                use_cache=True,
                max_age=float("inf") if args.cached else live_mod.CACHE_TTL_SECONDS,
            )
    except live_mod.ChainUnavailable as exc:
        print(f"assay: {exc}", file=sys.stderr)
        return 2
    except FileNotFoundError as exc:
        print(f"assay: {exc}", file=sys.stderr)
        return 2

    if args.save:
        import json

        Path(args.save).write_text(json.dumps(snapshot.to_dict()), encoding="utf-8")
        print(f"wrote snapshot to {args.save}", file=sys.stderr)

    if args.json:
        import json

        payload = {
            "netuid": snapshot.netuid,
            "network": snapshot.network,
            "block": snapshot.block,
            "name": snapshot.name,
            "symbol": snapshot.symbol,
            "price": snapshot.price,
            "miners": len(snapshot.miners),
            "validators": len(snapshot.validators),
            "incentive": snapshot.incentive_distribution(),
            "emission": snapshot.emission_distribution(),
        }
        print(json.dumps(payload, indent=2))
    else:
        print(live_mod.render_snapshot(snapshot, color=not args.no_color))
    return 0


def _report_from_adapter(args: argparse.Namespace) -> int:
    """Run an adapter and write the report the format asks for.

    The HTML and PDF paths run the whole library here rather than reading a
    saved JSON file: the report names the adapter's sha256, the suite version and
    the line it was judged against, and those belong to the bytes that ran.
    """
    import datetime as _dt

    path = Path(args.path)
    if args.format == "pdf" and not args.out:
        print(
            "assay: --format pdf writes binary output; name it with --out FILE",
            file=sys.stderr,
        )
        return 2
    try:
        digest = deliverables.sha256_file(path)
    except OSError as exc:
        print(f"assay: no such adapter: {path} ({exc})", file=sys.stderr)
        return 2
    try:
        load_mechanism(path)
    except Exception as exc:
        print(f"assay: cannot load mechanism: {exc}", file=sys.stderr)
        return 2

    try:
        scenarios = runner.ordered_scenarios(None, ALL_SCENARIOS)
    except KeyError as exc:  # pragma: no cover - the full library has no unknown names
        print(f"assay: {exc}", file=sys.stderr)
        return 2

    rep = runner.run_all(
        scenarios,
        lambda: load_mechanism(path),
        seed=args.seed,
        eval_sigma=args.sigma,
    )
    warnings = runner.sanity_check(rep)
    now = _dt.datetime.now(_dt.timezone.utc)
    generated_utc = now.strftime("%Y-%m-%dT%H:%M:%SZ")

    if args.format in ("html", "pdf"):
        text = deliverables.render_html_report(
            rep,
            adapter=str(path),
            adapter_sha256=digest,
            source=deliverables.adapter_source(path),
            generated_utc=generated_utc,
            population=(
                "synthetic — each scenario builds its miners from the seed; "
                "no chain read"
            ),
            reproduction=deliverables.reproduction_command(
                str(path),
                fmt=args.format,
                out=args.out,
                seed=args.seed,
                sigma=args.sigma,
            ),
            warnings=warnings,
        )
    elif args.format == "json":
        text = report_mod.render_json(rep, warnings)
    elif args.format == "markdown":
        text = report_mod.render_markdown(rep, warnings)
    else:
        text = report_mod.render_table(rep, color=not args.no_color)
        if warnings:
            text += "\n" + "\n".join(f"  ⚠️  {w}" for w in warnings) + "\n"

    if args.format == "pdf":
        try:
            payload = deliverables.render_pdf(text)
        except deliverables.PdfUnavailable as exc:
            print(f"assay: {exc}", file=sys.stderr)
            return 2
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(payload)
        print(f"wrote {out}", file=sys.stderr)
    elif args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"wrote {out}", file=sys.stderr)
    else:
        print(text)
    return rep.exit_code()


def cmd_report(args: argparse.Namespace) -> int:
    import json

    from .types import Report as ProbeReport

    path = Path(args.path)
    # A saved report is a JSON file; anything else is an adapter to run. The
    # suffix is the dispatch because a JSON report and a mechanism are both
    # files a caller points at, and the existing command's callers all name
    # their saved reports `.json`.
    if not str(path).endswith(".json"):
        return _report_from_adapter(args)
    if args.format in ("html", "pdf"):
        print(
            "assay: HTML/PDF reports are generated from an adapter, not from a "
            "saved JSON report — point the command at the adapter .py",
            file=sys.stderr,
        )
        return 2

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        print(f"assay: no such report: {path}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"assay: {path} is not valid JSON: {exc}", file=sys.stderr)
        return 2

    try:
        rep = ProbeReport.from_dict(payload)
    except Exception as exc:
        print(f"assay: {path} does not look like an assay report: {exc}", file=sys.stderr)
        return 2

    warnings = payload.get("warnings") or []
    if args.format == "json":
        text = report_mod.render_json(rep, warnings)
    elif args.format == "markdown":
        text = report_mod.render_markdown(rep, warnings)
    else:
        text = report_mod.render_table(rep, color=not args.no_color)

    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"wrote {args.out}", file=sys.stderr)
    else:
        print(text)
    return rep.exit_code()


def cmd_export(args: argparse.Namespace) -> int:
    try:
        result = deliverables.export_readings(
            since=args.since,
            until=args.until,
            netuid=args.netuid,
            fmt=args.format,
            out_dir=args.out,
            store=Path(args.store).expanduser() if args.store else None,
        )
    except deliverables.DeliverableError as exc:
        print(f"assay: {exc}", file=sys.stderr)
        return 2
    print(
        f"wrote {result.path} ({result.rows} rows) and {result.sums} "
        f"(sha256 {result.sha256[:16]}…)",
        file=sys.stderr,
    )
    if result.rows == 0:
        print(
            "  note: no recorded read falls in this window — missing reads are "
            "absent rows, not zeros.",
            file=sys.stderr,
        )
    return 0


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



def _reads_clause(*, payout: str | None, capacity: str | None) -> str:
    """Which chain reads a board's columns came from, in one clause.

    A health row joins two passes — a scan for what was paid and a registry read
    for the slots, burn and age — and they are separate files that can be days
    apart. A single date over both columns would be a claim about a read nobody
    took, so each is named, and one that was not recorded says so instead of
    inheriting the other's date.
    """
    parts = []
    if payout:
        parts.append(f"payout through {payout}")
    if capacity:
        parts.append(f"capacity {capacity}")
    return " · ".join(parts) or "reads not recorded in this payload"


def _board_clause(shown: int, board: int) -> str:
    """`130 subnets read`, or `1 of 130 subnets read` when a filter cut it.

    "read" and not "the network": the board is the netuid set the registry pass
    returned, and no health payload records how many subnets the chain listed
    beside it — so the count is a numerator and is worded as one.
    """
    if shown == board:
        return f"{board} subnet{'' if board == 1 else 's'} read"
    return f"{shown} of {board} subnets read"


def _health_json(
    states: list,
    *,
    counts: dict[str, int],
    payout: str | None,
    capacity: str | None,
    network_total: float,
) -> str:
    """The `-f json` export: every column as a number, and the two read dates.

    `network_total_tao` and every row's `share_of_network` are measured over the
    whole board, not over the rows a filter left. With `--netuid 82` the two were
    summed over one row, so the export printed `share_of_network: 1.0` — a single
    subnet holding all of the network's miner emission. `counts` was always
    network-wide; the denominator is now too.
    """
    payload = {
        "as_of_scan": payout,
        # `as_of_registry` is the date the free-slots, burn and age columns were
        # read. Null in a payload written before 0.9.51 recorded it.
        "as_of_registry": capacity,
        "counts": counts,
        "network_total_tao": round(network_total, 2),
        "subnets": [
            {
                "netuid": s.netuid,
                "name": s.name,
                "stage": s.stage.value if s.stage else None,
                "state": s.state.value,
                "free_slots": s.free_slots,
                "max_slots": s.max_slots,
                "registered": s.registered,
                "paid_miners": s.paid_miners,
                "top1_share": s.top1_share,
                "emission": s.emission,
                "burn_tao": s.burn_tao,
                "age_days": round(s.age_days, 1) if s.age_days is not None else None,
                "sampled": s.sampled,
                "enterable": s.is_enterable,
                # Payout in TAO. `emission` above is alpha-denominated and
                # is not comparable across subnets; these are what reached
                # miners in the epoch read, and what that is per paid UID.
                "miner_tao": round(s.miner_emission_tao, 4)
                if s.miner_emission_tao is not None
                else None,
                "per_miner_tao": round(s.per_paid_miner_tao, 4)
                if s.per_paid_miner_tao is not None
                else None,
                "alpha_price": s.alpha_price_tao,
                "share_of_network": round((s.miner_emission_tao or 0.0) / network_total, 4)
                if network_total
                else None,
                # What the owner published, from `SubtensorModule.Identities`.
                "github_repo": s.github_repo,
                "subnet_url": s.subnet_url,
                "about": s.about,
            }
            for s in states
        ],
    }
    return json.dumps(payload, indent=1)


def _health_markdown(
    states: list,
    *,
    payout: str | None,
    capacity: str | None,
    board: int,
) -> str:
    """The table as markdown, under a line naming the reads it came from.

    The table alone was a wall of numbers with no date and no population, which
    is exactly the kind of thing this project refuses to publish: a reader who
    pastes it into a pull request inherits a claim about a moment nobody can
    identify. The caption is the command's own, so the exported bytes carry it.
    """
    from .health import STAGE_LABELS

    caption = (
        f"**assay health** · {_board_clause(len(states), board)} · "
        f"{_reads_clause(payout=payout, capacity=capacity)}"
    )
    head = (
        "| subnet | stage | free | paid | top-1 | burn (TAO) | age (d) |\n"
        "|---|---|---|---|---|---|---|\n"
    )
    rows = [
        "| SN{n} {name} | {stage} | {free} | {paid} | {top1} | {burn} | {age} |".format(
            n=s.netuid,
            name=s.name,
            stage=STAGE_LABELS.get(s.stage, "?") if s.stage else "?",
            free=s.free_slots if s.free_slots is not None else "—",
            paid=s.paid_miners if s.paid_miners is not None else "—",
            top1=f"{s.top1_share:.0%}" if s.top1_share is not None else "—",
            burn=f"{s.burn_tao:.4f}" if s.burn_tao is not None else "—",
            age=f"{s.age_days:.0f}" if s.age_days is not None else "—",
        )
        for s in states
    ]
    return caption + "\n\n" + head + "\n".join(rows)


def _health_table(
    states: list,
    *,
    counts: dict[str, int],
    payout: str | None,
    capacity: str | None,
    board: int,
) -> str:
    """The terminal board, with the reads it came from under the summary."""
    from .health import STAGE_LABELS, explain_stage

    summary = ", ".join(
        f"{name} {n}" for name, n in sorted(counts.items(), key=lambda kv: -kv[1])
    )
    lines = [
        f"assay health  ·  {_board_clause(len(states), board)}  ·  {summary}",
        f"  reads: {_reads_clause(payout=payout, capacity=capacity)}",
        "",
        f"  {'subnet':<26} {'stage':<14} {'free':>6} {'paid':>5} {'top-1':>6} {'burn':>10} {'age':>6}",
        "  " + "-" * 84,
    ]
    for s in states:
        stage = STAGE_LABELS.get(s.stage, "?") if s.stage else "?"
        top1 = f"{s.top1_share:.0%}" if s.top1_share is not None else "—"
        burn = f"{s.burn_tao:.4f}" if s.burn_tao is not None else "—"
        age = f"{s.age_days:.0f}d" if s.age_days is not None else "—"
        free = s.free_slots if s.free_slots is not None else "—"
        paid = s.paid_miners if s.paid_miners is not None else "—"
        lines.append(
            f"  {'SN' + str(s.netuid) + ' ' + s.name[:20]:<26} {stage:<14} "
            f"{str(free):>6} {str(paid):>5} {top1:>6} {burn:>10} {age:>6}"
        )
    if len(states) == 1 and states[0].stage is not None:
        lines += ["", "  " + explain_stage(states[0].stage)]
    return "\n".join(lines)


def cmd_health(args: argparse.Namespace) -> int:
    """What a new miner faces, one row per subnet.

    Every column is a chain read; the stage is a reading of those columns, not a
    score, and the thresholds that produce it are named in `assay.health`. A
    subnet appears even when it cannot be entered, because "full but paying" and
    "nobody paid" are different answers to the same question.

    `--snapshot` reads a saved `-f json` export instead of the two files in
    `data/`, which is how a board stays reproducible on a machine with no chain
    and no checkouts of yesterday's scan.
    """
    from . import registry as registry_mod

    if args.snapshot and args.format == "json":
        # Not a rendering question: the snapshot *is* the JSON export, and
        # re-emitting it would either copy the file or restate it under a
        # different denominator. Refusing is the honest answer.
        print(
            "assay: a snapshot is already an `assay health -f json` export; "
            "pass --format table or markdown to render it",
            file=sys.stderr,
        )
        return 2

    if args.snapshot:
        try:
            all_states, counts, payout_day, capacity_day = registry_mod.load_health_payload(
                Path(args.snapshot)
            )
        except FileNotFoundError:
            print(f"assay: no such snapshot: {args.snapshot}", file=sys.stderr)
            return 2
        except (json.JSONDecodeError, ValueError) as exc:
            print(
                f"assay: {args.snapshot} cannot be rendered as a health board: {exc}",
                file=sys.stderr,
            )
            return 2
    else:
        all_states = registry_mod.build()
        counts = registry_mod.stage_counts(all_states)
        payout_day = registry_mod.load_scan()[1]
        capacity_day = all_states[0].capacity_sampled if all_states else None

    # The board is the stage histogram's own total: it is recorded for the whole
    # board even when `--netuid` left one row, which is exactly the case where
    # counting the rows would report a network of one. A histogram smaller than
    # the rows cannot be the board, so it is not allowed to make the ratio
    # nonsense.
    board = max(sum(counts.values()), len(all_states)) if counts else len(all_states)
    states = all_states
    if args.netuid is not None:
        states = [s for s in states if s.netuid == args.netuid]
    if args.stage:
        states = [s for s in states if s.stage is not None and s.stage.value == args.stage]
    if args.only_enterable:
        states = [s for s in states if s.is_enterable]

    if not states:
        print("no subnet matched", file=sys.stderr)
        return 2

    # The denominator is the whole board, not the rows a filter left: `counts`
    # was always network-wide, and a share computed off the filtered list made
    # `--netuid 82 -f json` claim 100% of the network's miner emission.
    network_total = sum(s.miner_emission_tao or 0.0 for s in all_states)

    if args.format == "json":
        text = _health_json(
            states,
            counts=counts,
            payout=payout_day,
            capacity=capacity_day,
            network_total=network_total,
        )
    elif args.format == "markdown":
        text = _health_markdown(
            states, payout=payout_day, capacity=capacity_day, board=board
        )
    else:
        text = _health_table(
            states,
            counts=counts,
            payout=payout_day,
            capacity=capacity_day,
            board=board,
        )

    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text)
    return 0


def cmd_share(args: argparse.Namespace) -> int:
    """Render one Record JSON as a static page.

    The record is the input and the page is the output; nothing is fetched and
    nothing is measured here. A record that cannot be believed is refused with
    the field that failed, because a page rendered from a half-decoded record
    is a page with a quiet hole in it.
    """
    from . import share as share_mod

    try:
        bundle = share_mod.load(Path(args.record))
    except share_mod.ShareError as exc:
        print(f"assay: {exc}", file=sys.stderr)
        return 2

    name = share_mod.output_name(bundle.record)
    if args.fragment:
        name = name[: -len(".html")] + ".fragment.html"
    out = Path(args.out) if args.out else Path("share") / name
    if out.is_dir():
        out = out / name
    try:
        share_mod.write(bundle.views, out, fragment=args.fragment, record=bundle.record)
    except (OSError, share_mod.ShareError) as exc:
        print(f"assay: cannot write {out}: {exc}", file=sys.stderr)
        return 2
    print(f"wrote {out}")
    return 0


def _entry_tui_class(AssayTui: type) -> type:
    """Bind the shell to a real writable Session when a workspace opens."""

    class EntryTui(AssayTui):  # type: ignore[misc,valid-type]
        def _load_workspace(self, path: str) -> None:
            old = getattr(self, "session", None)
            if old is not None:
                old.close()
            from .session import Session, SessionError

            try:
                self.session = Session.open(Path(path), journal=True)
            except (SessionError, OSError) as exc:
                self.session = None
                sentence = getattr(exc, "sentence", str(exc))
                self.notice("open", sentence)
                return
            self.subnets = [
                record.payload
                for record in self.session.records
                if record.kind == "subnet"
            ]
            super()._load_workspace(path)

        def _trust_result(self, result: str | None) -> None:
            super()._trust_result(result)
            if self.workspace_path:
                self._load_workspace(self.workspace_path)

        def on_unmount(self) -> None:
            session = getattr(self, "session", None)
            if session is not None:
                session.close()
            super().on_unmount()

    return EntryTui


def cmd_rule(args: argparse.Namespace) -> int:
    if args.rule_command != "test":
        print(f"assay: unknown rule command: {args.rule_command}", file=sys.stderr)
        return 2
    run_args = argparse.Namespace(
        mechanism=args.mechanism,
        scenario=None,
        format="json" if args.json else "table",
        out=None,
        seed=args.seed,
        sigma=args.sigma,
        no_color=args.no_color,
        netuid=None,
        network="finney",
        honest_count=32,
        no_adversaries=False,
        snapshot=None,
        cached=False,
        suggest=False,
        diff=None,
    )
    return cmd_run(run_args)


def cmd_open(args: argparse.Namespace) -> int:
    from .session import Session, SessionError

    path = Path(args.path).expanduser()
    if not path.exists() or not path.is_dir():
        print(f"assay: not a workspace directory: {path}", file=sys.stderr)
        return 2
    try:
        session = Session.open(path, journal=True)
    except SessionError as exc:
        print(f"assay: {exc.sentence}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"assay: cannot open {path}: {exc}", file=sys.stderr)
        return 2
    print(f"opened {path} · session {session.session_id}")
    session.close()
    return 0


def cmd_resume(args: argparse.Namespace) -> int:
    from .session import Session, SessionError

    path = Path(args.path).expanduser()
    session = None
    try:
        session = Session.reopen(path)
        if args.session_id:
            session.resume(args.session_id)
    except (SessionError, OSError) as exc:
        if session is not None:
            session.close()
        sentence = getattr(exc, "sentence", str(exc))
        print(f"assay: {sentence}", file=sys.stderr)
        return 2
    state = session.state
    subnet = f"SN{state.subnet.netuid}" if state.subnet else "no subnet"
    rule = state.rule.rule_id if state.rule else "no rule"
    last = state.last_run.captured_at if state.last_run else "no run"
    print(
        f"workspace {state.workspace.root} · session {state.workspace.session_id}\n"
        f"{subnet} · {rule} · {last} · {len(state.records)} record(s)"
    )
    session.close()
    return 0


def main(argv: list[str] | None = None) -> int:
    args_in = list(sys.argv[1:] if argv is None else argv)
    if args_in[:1] == ["ext"]:
        from .ext.cli import main as ext_main

        return ext_main(args_in[1:])
    if args_in[:2] == ["--mode", "rpc"]:
        from .rpc import serve

        return serve()
    if not args_in:
        if sys.stdin.isatty() and sys.stdout.isatty():
            try:
                from .tui import AssayTui
            except ImportError:
                print(
                    "assay: the interactive shell needs the tui extra; "
                    "pip install 'assay[tui]'",
                    file=sys.stderr,
                )
                return 2
            EntryTui = _entry_tui_class(AssayTui)
            EntryTui().run()
            return 0
        print(
            "assay: no command and no TTY — run `assay --help`",
            file=sys.stderr,
        )
        return 2
    parser = build_parser()
    args = parser.parse_args(args_in)
    from .commands import registry as command_registry

    spec = command_registry.get(args.command)
    if spec is not None and spec.handler is not None:
        return spec.handler(args)
    handlers = {
        "run": cmd_run,
        "consensus": cmd_consensus,
        "list": cmd_list,
        "live": cmd_live,
        "history": cmd_history,
        "rate": cmd_rate,
        "check": cmd_check,
        "scan": cmd_scan,
        "health": cmd_health,
        "fidelity": cmd_fidelity,
        "conformance": cmd_conformance,
        "gate": cmd_gate,
        "report": cmd_report,
        "export": cmd_export,
        "share": cmd_share,
        "init": cmd_init,
        "rule": cmd_rule,
        "open": cmd_open,
        "resume": cmd_resume,
    }
    return handlers[args.command](args)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
