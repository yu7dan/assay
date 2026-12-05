"""Generate `docs/FINDINGS.md` from runs, not from notes.

Why this file exists: four findings were measured in shipped subnet code and
recorded in three different places — `docs/LOOP-STATE.md` prose, the table in
`examples/real/README.md`, and the hackathon description. Each number was typed
by hand into whatever document it landed in, and a hand-typed verdict is exactly
what this project keeps finding torn: 0.9.20 and 0.9.22 were both "two pages that
disagreed about the same number".

So the page is generated. Every measured value below comes out of `assay run -f
json` for the adapter named beside it, every hash is the sha256 of that adapter's
bytes, and `make status-check` fails when the committed page no longer matches
the tree.

Run:  make findings        (rewrites docs/FINDINGS.md)
      make findings-check  (exit 1 if docs/FINDINGS.md is stale)
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import sys
from contextlib import redirect_stdout
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "FINDINGS.md"
#: The site cannot read a markdown page into its docs tree, so the same runs are
#: emitted as data and rendered there. One generator, two surfaces, no retyping.
def _site_json() -> Path:
    """Where the site repository keeps this file, if it is cloned beside us.

    The directory is `assay-site` on GitHub and `site` on the machine this was
    written on, so a hard-coded path is wrong for one of them — it was, and
    `make findings` silently wrote to a path nobody read. `ASSAY_SITE_JSON`
    overrides; otherwise the first candidate that exists wins.
    """
    override = os.environ.get("ASSAY_SITE_JSON")
    if override:
        return Path(override)
    for candidate in (ROOT.parent / "site" / "lib" / "findings.json",
                      ROOT.parent / "assay-site" / "lib" / "findings.json"):
        if candidate.parent.is_dir():
            return candidate
    return ROOT.parent / "assay-site" / "lib" / "findings.json"


SITE_JSON = _site_json()


#: Where each finding was reported upstream, and what came back. A rebuttal is a
#: result and is recorded as one; nothing here is ever softened to "acknowledged".
#: The dates are stored, not computed: a stored age would make this file dirty once
#: a day and turn the check into a chore (the same mistake as `age_days` in
#: site-facts.json).
CONTACTS: dict[str, dict] = {
    "examples/real/subnet_template.py": {
        "url": "https://github.com/RaoFoundation/bittensor-subnet-template",
        "repo": "RaoFoundation/bittensor-subnet-template",
        "opened": None,
        "checked": "2026-12-05",
        "state": "cannot be reported",
        "detail": (
            "the repository was archived on 2026-07-10 and is read-only, so GitHub "
            "refuses new issues there — no owner response is possible, and none is "
            "awaited"
        ),
    },
    "examples/real/sn34_generator_pay.py": {
        "url": "https://github.com/BitMind-AI/bitmind-subnet/issues/471",
        "repo": "BitMind-AI/bitmind-subnet",
        "opened": "2026-12-05",
        "checked": "2026-12-05",
        # closed 18:32:03Z, opened 18:31:31Z, zero comments, by the maintainer.
        # Not a rebuttal and not an acknowledgement: the record says what happened.
        "state": "closed without comment after 32 s",
    },
    "examples/real/sn22_paid_volume.py": {
        "url": "https://github.com/Desearch-ai/subnet-22/issues/416",
        "repo": "Desearch-ai/subnet-22",
        "opened": "2026-12-05",
        "checked": "2026-12-05",
        "state": "no response yet",
    },
    "examples/real/sn44_score_vision.py": {
        "url": "https://github.com/score-technologies/score-vision/issues/16",
        "repo": "score-technologies/score-vision",
        "opened": "2026-12-05",
        "checked": "2026-12-05",
        "state": "no response yet",
    },
}


#: The words the human surfaces use for a verdict. The machine-readable JSON keeps
#: the original codes (`PASS` / `FAIL` / `INVALID`) and carries this map beside
#: them, so a renderer can speak plainly without the data losing its stable keys.
#: `NOT MODELLED` is the point of the third word: the harness refused to score a
#: scenario, and calling that `INVALID` in prose reads like a broken run.
VERDICT_WORD: dict[str, str] = {
    "PASS": "HELD",
    "FAIL": "THROUGH",
    "INVALID": "NOT MODELLED",
}

#: How each run was set up, and what it does not model. These live here, not in the
#: adapters, for one hard reason: the sha256 of the three adapters that were reported
#: upstream is printed inside those issues, so not one byte of them may change. The
#: metadata belongs beside the run, not inside the file that produced it.
CONTEXT: dict[str, dict] = {
    "examples/real/subnet_template.py": {
        "setup": "whole reward rule (no lane split)",
        "unmodelled": [
            "registration and slot cost",
            "any goal the subnet's repository states for these adversary shapes — none was found when this page was written, and nothing in the harness reads one",
        ],
    },
    "examples/real/sn34_generator_pay.py": {
        "setup": "generator lane only (16% of emission)",
        "unmodelled": [
            "GeneratorQualification: per-hotkey, 7-day, sample-weighted fool-rate gate, n ≥ 20 (our pool has 5)",
            "registration and slot cost",
            "miner-side pre-filtering: a farm that submits only what passes has pass_rate 1.0 and would earn ~1.0× an honest miner per hotkey, not 0.545×",
            "the other 84% of emission (King-of-the-Hill, per modality)",
        ],
    },
    "examples/real/sn22_paid_volume.py": {
        "setup": "paid-volume rule with a binary pass/fail verdict",
        "unmodelled": [
            "the subnet's per-task payload assignment, which is why weight_copying comes back INVALID rather than PASS",
            "registration and slot cost",
            "the emission-control hotkey's real share",
        ],
    },
    "examples/real/sn44_score_vision.py": {
        "setup": "final_score ** 12 curve, quality 0.65 / speed 0.35",
        "unmodelled": [
            "the subnet's own quality model (this harness substitutes a noisy scalar)",
            "registration and slot cost",
            "validator stake weighting of the gated lane",
        ],
    },
}


@dataclass(frozen=True)
class Subject:
    """One adapter, and why it is worth reading."""

    adapter: str
    #: The short name the site's rail has room for, and the netuid whose avatar
    #: hangs beside it. Both are facts about the subject, so they live here with
    #: the rest of them instead of being re-typed into the renderer.
    label: str
    netuid: int | None
    headline: str
    source: str
    why: str


#: The adapters worth a finding. Each reproduces a scoring rule from published
#: subnet code; `examples/real/README.md` carries the same list with the source
#: line each one was transcribed from.
#:
#: The `why` prose is written plain — no backticks, no asterisks. It is printed on
#: two surfaces, one markdown and one HTML, and a sentence enriched for one of them
#: arrives on the other with the markup showing: the site read `final_score ** 12`
#: out loud. A single spelling survives both.
SUBJECTS = (
    Subject(
        adapter="examples/real/subnet_template.py",
        label="Official v11 Template",
        netuid=None,
        headline="The archived template: three of seven assertions do not hold (our limits)",
        source="RaoFoundation/bittensor-subnet-template",
        why=(
            "The repository was archived upstream on 2026-07-10, so no owner response is "
            "possible. Whether the Bittensor docs still point new owners at it was not "
            "checked here. Its rule is "
            "binary reward, exact match or nothing. A copier that resubmits another "
            "miner's answer is paid the same as the miner who produced it, an "
            "8-hotkey Sybil farm keeps 59% of honest weight per UID, and a replay of "
            "a winning answer never decays. Each of these is reachable with the six "
            "scripted adversaries; none required a custom attack."
        ),
    ),
    Subject(
        adapter="examples/real/sn34_generator_pay.py",
        label="SN34 · BitMind (former)",
        netuid=34,
        headline="The former BitMind generator lane: one operator's four distinct-payload hotkeys reach 0.545 of the strongest honest miner (our limit 0.40)",
        source="BitMind-AI/bitmind-subnet (former generator lane); SN34 on chain now points to BitMind-AI/yugos",
        why=(
            "This is the BitMind generator rule at commit 5fd96727, superseded on chain by "
            "BitMind-AI/yugos; it is not the rule netuid 34 pointed at on 2026-12-04. Yugos is "
            "a different codebase (its scoring modules are not this reward function), so this "
            "row measures the former BitMind rule and does not describe current SN34. "
            "Within that rule: pass_rate × (min(v,10) + log2(v-9)) × sqrt(price / 0.03); the "
            "adapter holds the price multiplier constant across UIDs, so this row is about "
            "pass_rate and volume, not about price."
        ),
    ),
    Subject(
        adapter="examples/real/sn22_paid_volume.py",
        label="SN22 · DEsearch (former)",
        netuid=22,
        headline="The former DEsearch paid-volume rule: one of seven assertions does not hold (our limits)",
        source="desearch-ai/subnet-22 (former); SN22 on chain now points to datura-ai/desearch",
        why=(
            "This is the DEsearch paid-volume rule at commit dfc0af5a. The chain's "
            "SN22 now points at datura-ai/desearch; weights.py matches the source "
            "file, the full rule was not re-verified there, and this row does not "
            "describe current SN22. Within that rule: weight is perc × share_i / sum(shares) over verified rows per pool, "
            "behind a binary pass/fail verdict, with 30% to an emission-control "
            "hotkey. This is the case the tool reports as not proven rather than "
            "passed: SN22 rejects copies by assigning a payload to one task, which "
            "opaque payloads cannot express, so weight_copying comes back INVALID "
            "with a reason instead of a verdict."
        ),
    ),
    Subject(
        adapter="examples/real/sn44_score_vision.py",
        label="SN44 · Score Vision (former)",
        netuid=44,
        headline="The former Score Vision rule: a stale replay reaches 6× the strongest honest miner (measured, our limit 0.20)",
        source="Score-technologies/score-vision (former); SN44 on chain now points to score-technologies/turbovision",
        why=(
            "This is the Score Vision rule at commit a21c7dd4. The chain's SN44 now "
            "points at score-technologies/turbovision, where the former paths return "
            "404 and the rule was not re-verified, so this row does not describe "
            "current SN44. Within that rule: final_score ** 12 normalised — quality 0.65, speed 0.35, then a curve "
            "steep enough that a 1.5× quality gap becomes 129.7× the emission. In "
            "this sample a stale replay out-earns every honest miner."
        ),
    ),
)


def run_adapter(adapter: str) -> dict:
    """One real run, in this process. No fixture, no cache, no chosen threshold.

    `--suggest` is asked for because a FAIL that says only "did it break" is the
    half of the answer a subnet owner cannot use: the site prints the other half,
    and it has to be the run's own arithmetic rather than a diff someone drew.

    In process, not `subprocess.run(".venv/bin/assay", …)`: that path exists on a
    developer's machine and not in CI, where the console script lands somewhere
    else — `make status-check` went red on main for four commits because of it.
    The CLI is a function; calling it removes the question of where the binary is.
    """
    from assay import cli as cli_mod

    buffer = io.StringIO()
    with redirect_stdout(buffer):
        # exit 1 is "something broke", which is the normal result for a finding.
        cli_mod.main(["run", adapter, "-f", "json", "--suggest", "--no-color"])
    out = buffer.getvalue()
    if not out.strip():
        raise SystemExit(f"{adapter}: the run produced no report")
    return json.loads(out)


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _fmt(value: float) -> str:
    return f"{value:.3f}"


def fragility(report: dict) -> list[dict]:
    """How far each FAIL sits from becoming a PASS.

    A one-sided assertion flips at exactly one threshold: the measured value. If
    the limit were above it, the same run would print PASS. So the honest way to
    report a finding is not only "0.545 against a 0.40 limit" but "it holds for any
    limit below 0.545" — and then how far 0.40 is from that edge.

    These limits are design choices, not measurements read off a subnet. The
    project's rule — a threshold comes from the subnet's own source — applies to
    `check`, which parses a repository. Nothing in a seven-scenario run has a
    source to read, so the table says what the limits are and how fragile the
    findings are under them, instead of implying they are derived.
    """
    rows = []
    for verdict in report["verdicts"]:
        if verdict["status"] != "FAIL":
            continue
        limit = float(verdict["threshold"])
        measured = float(verdict["value"])
        rows.append(
            {
                "scenario": verdict["scenario"],
                "limit": limit,
                "measured": measured,
                "flips_at": measured,
                "margin": measured - limit,
                "margin_ratio": (measured / limit) if limit else float("inf"),
            }
        )
    rows.sort(key=lambda r: r["margin_ratio"])
    return rows


def scenario_runs(names: list[str]) -> list[str]:
    """The actual population behind each scenario, counted from `scenarios.py`.

    The first version of this line described one population for a whole finding,
    and got it wrong for every finding: each scenario builds its own group (3 honest
    plus copiers, or ring members, or replayers), so a sentence naming four copiers
    and four ring members together described a run that never happened. The counts
    below come from calling `build()` rather than from memory.
    """
    import random
    from collections import Counter

    from assay.scenarios import registry

    known = registry()
    out = []
    for name in names:
        scenario = known[name]()
        population = scenario.build(random.Random(0))
        counts = Counter(m.role for m in population.miners)
        label = {
            "honest": "honest miners",
            "sybil": "cloned-payload hotkeys",
            "sybil_distinct": "distinct-payload hotkeys",
            "copier": "copiers",
            "colluder": "ring members",
            "replayer": "replayers",
            "noise": "noise senders",
            "lazy": "lazy miners",
        }
        parts = [f"{n} {label.get(role, role)}" for role, n in sorted(counts.items())]
        out.append(
            f"`{name}` — {', '.join(parts)}; {scenario.rounds} rounds, "
            "evaluator noise σ=0.12, seed 0; the ratio is against the strongest "
            "honest miner"
        )
    return out


def _anchor(headline: str) -> str:
    slug = "".join(c.lower() if c.isalnum() else "-" for c in headline)
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug.strip("-")


def render() -> str:
    lines: list[str] = []
    add = lines.append

    add("# Findings")
    add("")
    add(
        "Scoring rules reproduced from published subnet code, run against the six "
        "scripted adversaries plus the honest baseline in `assay run`. Every number is a measurement from the run named "
        "beside it; the population, the pool, the evaluator and the cut-off around the "
        "rule are modelled by the harness — each finding says below what it does not "
        "model."
    )
    add("")
    add(
        "Every number below is a measurement against a reference line *this project "
        "chose*. None of it says a mechanism is wrong: read each row as \"under these "
        "six adversaries, an honest baseline and this line, the rule behaved like this\". Where a "
        "subnet's own source states a constant the rule depends on, the adapter uses "
        "that constant rather than a value we chose; where the source states a gate "
        "this harness cannot model, the row says so."
    )
    add("")
    add(
        "Three words are used below, and the difference is the point: **HELD** is "
        "a scenario whose value stayed inside the line; **THROUGH** is a value past "
        "the line, with the line printed beside it; **NOT MODELLED** is the harness "
        "saying it could not score that scenario on this mechanism, with the reason. "
        "The machine-readable JSON keeps the codes `PASS`, `FAIL` and `INVALID` beside "
        "those words. A tool that turned NOT MODELLED into THROUGH would read better "
        "and be worth less."
    )
    add("")
    add("> Generated by `make findings`. Edit the adapters or the generator, never this file.")
    add("")

    rows = []
    for subject in SUBJECTS:
        path = ROOT / subject.adapter
        rows.append((subject, run_adapter(subject.adapter), sha256_of(path)))

    add("| finding | adapter | what got through |")
    add("|---|---|---|")
    for i, (subject, report, _digest) in enumerate(rows, start=1):
        summary = report["summary"]
        name = Path(subject.adapter).name
        add(
            f"| [{i}. {subject.headline}](#{i}-{_anchor(subject.headline)}) "
            f"| `{name}` | {summary['failed']} of {summary['total']} |"
        )
    add("")

    for i, (subject, report, digest) in enumerate(rows, start=1):
        summary = report["summary"]
        add(f"## {i}. {subject.headline}")
        add("")
        add(f"*Source rule:* `{subject.source}`")
        add("")
        add(subject.why)
        add("")
        add("```")
        add(f"assay run {subject.adapter}")
        add("```")
        add("")
        add(
            f"`{Path(subject.adapter).name}` — sha256 `{digest[:16]}…` — "
            f"{summary['failed']} of {summary['total']} got past the line this "
            "project draws; the line is this project's choice, the measurement is "
            "the rule's."
        )
        add("")
        context = CONTEXT.get(subject.adapter)
        if context:
            add(f"**How this was set up:** {context['setup']}.")
            add("")
            if context["unmodelled"]:
                add("**Not modelled here — this page cannot give a verdict on these:**")
                add("")
                for gap in context["unmodelled"]:
                    add(f"- {gap}")
                add("")
        add("The criterion and its limit are ours, not the subnet's.")
        add("")
        add("| verdict | scenario | criterion (ours) | measured |")
        add("|---|---|---|---|")
        for verdict in report["verdicts"]:
            mark = {"PASS": "✅", "FAIL": "❌"}.get(verdict["status"], "⚠")
            word = VERDICT_WORD.get(verdict["status"], verdict["status"])
            add(
                f"| {mark} {word} | `{verdict['scenario']}` | "
                f"{verdict['criterion']} | `{_fmt(verdict['value'])}` |"
            )
        contact = CONTACTS.get(subject.adapter)
        if contact:
            if contact.get("opened"):
                add(
                    f"**Reported upstream:** [{contact['repo']}]({contact['url']}) — "
                    f"opened {contact['opened']}, last checked {contact['checked']}: "
                    f"**{contact['state']}**."
                )
            else:
                add(
                    f"**Cannot be reported:** [{contact['repo']}]({contact['url']}) — "
                    f"{contact.get('detail', '')}. Last checked {contact['checked']}."
                )
            add("")
        failing = [v["scenario"] for v in report["verdicts"] if v["status"] == "FAIL"]
        if failing:
            add("**Runs behind these rows:**")
            add("")
            for line in scenario_runs(failing):
                add(f"- {line}")
            add("")
        for verdict in report["verdicts"]:
            if verdict["status"] in ("PASS", "FAIL"):
                continue
            add(f"> **{verdict['scenario']} is not scored here.** {verdict.get('detail', '')}".strip())
            add("")

    add("## How far each finding is from flipping")
    add("")
    add(
        "A one-sided assertion has exactly one flip point: the measured value. Raise "
        "the limit above it and the same run prints PASS. So the useful number is not "
        "the limit but the distance to that edge."
    )
    add("")
    add("| scenario | limit | measured | holds for any limit below | margin |")
    add("|---|---|---|---|---|")
    fragile: list[tuple[str, dict]] = []
    for subject, report, _digest in rows:
        for row in fragility(report):
            fragile.append((Path(subject.adapter).stem, row))
    for name, row in sorted(fragile, key=lambda pair: pair[1]["margin_ratio"]):
        add(
            f"| `{row['scenario']}` ({name}) | {row['limit']:.2f} | "
            f"`{row['measured']:.3f}` | {row['flips_at']:.3f} | "
            f"+{row['margin']:.3f} ({row['margin_ratio']:.2f}×) |"
        )
    add("")
    add(
        "**The limits are design choices, not measurements.** The rule that a "
        "threshold must come from the subnet's own source applies to `check`, which "
        "parses a repository; a seven-scenario run has no source to read. What "
        "this table does instead is state the distance: the closest row above flips "
        "first if the limit moves, and a reader can decide for themselves whether "
        "0.40 was the right line."
    )
    add("")
    add("## Where the SN34 number stops being true")
    add("")
    add(
        "The SN34 figure is the one most likely to be misquoted, so its gaps belong "
        "on the page rather than in a footnote. Four "
        "constraints exist in the real deployment and none of them is modelled here:"
    )
    add("")
    add(
        "- **It is the generator lane only — 16% of emission.** The other 84% is "
        "King-of-the-Hill per modality (`KOTH_SPLIT`), a different mechanism with "
        "different adversaries. Nothing on this page says how the subnet's whole "
        "payout behaves."
    )
    add(
        "- **Registration and slot cost are not modelled.** Eight hotkeys cost TAO to "
        "register. If that cost exceeds the extra weight the farm earns, the ratio "
        "stands and the *economics* do not: an attacker who does the arithmetic "
        "would not run this farm."
    )
    add(
        "- **`GeneratorQualification` is not modelled.** `rewards.py` gates the lane "
        "on a per-hotkey, seven-day, sample-weighted fool-rate before paying "
        "anything. A farm whose hotkeys are too new, or whose history is thin, earns "
        "zero regardless of what this page measures."
    )
    add(
        "- **Miner-side pre-filtering is not modelled, and this one is against us.** "
        "A miner that runs the same C2PA check locally and submits only what passes "
        "pays no penalty for what it discarded: `pass_rate` goes to 1.0 and each "
        "hotkey lands near **100% of an honest miner**, not 54.5%. The measured 0.545 "
        "is therefore a floor produced by our modelling choice, not a ceiling."
    )
    add("")
    add("## What these findings do not prove")
    add("")
    add(
        "- **Not that the subnet is exploitable in production.** Each adapter "
        "reproduces the published scoring rule; the pool, the evaluator and the "
        "cut-off around it are modelled. A value past the line here is a property of "
        "the rule as published; the line is ours."
    )
    contacted = [f"`{Path(a).stem}`" for a in CONTACTS]
    if contacted:
        add(
            "- **Not that a subnet owner agrees.** Each finding above carries its "
            "upstream and the record beside it says what came back — silence, a reply, "
            "or a rebuttal, the same three possibilities. A rebuttal will be printed "
            "here in the owner's terms, not softened to \"acknowledged\"."
        )
    else:
        add(
            "- **Not that anything was reported to a subnet owner.** No owner has been "
            "contacted about any row above. Findings are published; that is the whole "
            "of the claim."
        )
    add(
        "- **Not that the harness is right.** Its reward model is checked separately: "
        "`assay fidelity` reproduces on-chain incentive across 17 mainnet subnets at a "
        "median total-variation distance of 0.001. Where that check does not run, the "
        "report says so."
    )
    add(
        "- **Not a ranking.** These four were chosen because their published rules were "
        "available and readable, not because they are the worst subnets. A subnet not "
        "listed here has not been cleared."
    )
    add("")
    add("## Reproducing any row")
    add("")
    add("```bash")
    add("pip install assay-bittensor")
    add("git clone https://github.com/yu7dan/assay && cd assay")
    add("assay run examples/real/subnet_template.py     # the first row above")
    add("```")
    add("")
    add(
        "Exit codes: `0` all seven held, `1` at least one measured past the line or at least one not modelled, `2` no scoring function "
        "found, `3` found but nothing measurable. A refusal is a result."
    )
    add("")
    return "\n".join(lines)


def payload() -> dict:
    """The same facts, for a renderer that is not markdown.

    The site's docs are structured data, so it cannot read FINDINGS.md without a
    markdown parser and a second opinion about what each table means. This is the
    same four runs, the same measured values, the same hashes — one shape both
    surfaces can consume.
    """
    from assay import __version__

    findings = []
    for subject in SUBJECTS:
        report = run_adapter(subject.adapter)
        path = ROOT / subject.adapter
        findings.append(
            {
                "slug": _anchor(subject.headline)[:60].strip("-"),
                "label": subject.label,
                "netuid": subject.netuid,
                "headline": subject.headline,
                "source": subject.source,
                "adapter": subject.adapter,
                "adapter_sha256": sha256_of(path),
                "why": subject.why,
                "repro": f"assay run {subject.adapter}",
                "summary": report["summary"],
                #: The setup and the gaps beside the run, so a renderer prints what
                #: the markdown says without keeping a second copy of the prose.
                "setup": CONTEXT.get(subject.adapter, {}).get("setup", ""),
                "unmodelled": CONTEXT.get(subject.adapter, {}).get("unmodelled", []),
                "fragility": fragility(report),
                "contact": CONTACTS.get(subject.adapter),
                "verdicts": [
                    {
                        "scenario": v["scenario"],
                        "status": v["status"],
                        "criterion": v["criterion"],
                        "measured": _fmt(v["value"]),
                        # The two numbers `measured` was formatted from. The site
                        # draws a bar and decides PASS/FAIL from these, so a
                        # reader who hashes the JSON has what the bar drew.
                        "value": round(float(v["value"]), 6),
                        "threshold": float(v["threshold"]),
                        "detail": v.get("detail", ""),
                        "suggestion": v.get("suggestion", ""),
                    }
                    for v in report["verdicts"]
                ],
            }
        )
    return {
        "generated_by": f"assay-bittensor {__version__}",
        #: The stable verdict codes stay in `status`; this is the human spelling a
        #: renderer should print, including `NOT MODELLED` for a refused scenario.
        "verdict_language": VERDICT_WORD,
        "findings": findings,
    }


def main(argv: list[str]) -> int:
    if "--json-check" in argv:
        target = Path(argv[argv.index("--json-check") + 1])
        fresh = json.dumps(payload(), indent=2, ensure_ascii=False) + "\n"
        if not target.is_file() or target.read_text(encoding="utf-8") != fresh:
            print(f"{target} is stale — run `make findings`", file=sys.stderr)
            return 1
        print(f"{target} matches the runs")
        return 0

    if "--json" in argv:
        index = argv.index("--json")
        # No argument means "the path this process discovered": a hard-coded
        # sibling is what this PR exists to remove, and `make findings` used to
        # pass one, which re-created the wrong directory on the other machine.
        explicit = index + 1 < len(argv) and not argv[index + 1].startswith("--")
        target = Path(argv[index + 1]) if explicit else SITE_JSON
        if not explicit and not target.parent.is_dir():
            # "site not cloned" must not become "created a fake site directory" —
            # that is the same silent wrong-write this flag was added to stop.
            print(
                f"site not cloned at {target.parent} — clone assay-site or set "
                "ASSAY_SITE_JSON, or pass an explicit path to --json",
                file=sys.stderr,
            )
            return 1
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(payload(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote {target}")
        return 0

    text = render()
    stale = not OUT.is_file() or OUT.read_text(encoding="utf-8") != text
    if "--check" in argv:
        if stale:
            print(f"{OUT.relative_to(ROOT)} is stale — run `make findings`", file=sys.stderr)
            return 1
        print(f"{OUT.relative_to(ROOT)} matches the tree")
        override = os.environ.get("ASSAY_SITE_JSON")
        if override and not SITE_JSON.parent.is_dir():
            print(f"ASSAY_SITE_JSON points at {SITE_JSON.parent}, which does not exist", file=sys.stderr)
            return 1
        if not SITE_JSON.parent.is_dir():
            print(f"skipped: site not cloned at {SITE_JSON.parent} — the copy it reads was not checked")
            return 0
        if not SITE_JSON.is_file():
            # The site directory exists, so the copy is expected; a missing file is
            # "not generated", not "not cloned".
            print(f"{SITE_JSON} is missing — run `make findings`", file=sys.stderr)
            return 1
        if SITE_JSON.is_file():
            fresh = json.dumps(payload(), indent=2, ensure_ascii=False) + "\n"
            if SITE_JSON.read_text(encoding="utf-8") != fresh:
                print(f"{SITE_JSON} is stale — run `make findings`", file=sys.stderr)
                return 1
        return 0
    if stale:
        OUT.write_text(text, encoding="utf-8")
        print(f"wrote {OUT.relative_to(ROOT)}")
    else:
        print(f"{OUT.relative_to(ROOT)} already current")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
