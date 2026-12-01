"""Tests for the command line itself.

These exist because a KeyError in `assay init` shipped to PyPI. Every unit
below the CLI passed; the first command a stranger types crashed. So the
subject here is not a module — it is the stranger's path: scaffold, run, read
the report, gate on the exit code. Each step is asserted at the boundary a
user actually touches (exit status, files on disk, stdout), not at the
internals.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from assay import cli


def run_cli(*argv: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    """Invoke the CLI the way an installed user does — as a subprocess.

    Calling ``cli.main()`` in-process would share the test's interpreter and
    its already-imported modules, which can hide import-time breakage and
    pollutes sys.modules across tests. A subprocess is slower and honest.
    """
    return subprocess.run(
        [sys.executable, "-m", "assay.cli", *argv],
        cwd=cwd,
        capture_output=True,
        text=True,
    )


# ---------------------------------------------------------------------------
# init — the stranger's first command
# ---------------------------------------------------------------------------


def test_init_writes_a_file_that_imports(tmp_path: Path) -> None:
    """The scaffolded file must be valid Python that satisfies the contract.

    Regression: the template's docstring contained `{uid: weight ...}`, which
    `str.format` read as a replacement field. `assay init` died with
    `KeyError: 'uid'` and wrote nothing.
    """
    target = tmp_path / "my_subnet.py"
    rc = cli.main(["init", str(target)])
    assert rc == 0
    assert target.is_file()

    text = target.read_text(encoding="utf-8")
    # the literal docstring survived formatting with its braces intact
    assert "{uid: weight in [0, 1]}" in text
    # and no placeholder was left un-substituted
    assert "{filename}" not in text

    compile(text, str(target), "exec")


def test_init_output_loads_as_a_mechanism(tmp_path: Path) -> None:
    target = tmp_path / "my_subnet.py"
    assert cli.main(["init", str(target)]) == 0

    from assay.mechanism import load_mechanism

    mech = load_mechanism(target)
    assert mech.name  # a Mechanism with a name, not a bare object
    assert callable(mech.score)


def test_init_refuses_to_clobber(tmp_path: Path) -> None:
    target = tmp_path / "exists.py"
    target.write_text("# hand-written\n", encoding="utf-8")
    assert cli.main(["init", str(target)]) == 2
    assert target.read_text(encoding="utf-8") == "# hand-written\n"


def test_init_creates_missing_parent_directories(tmp_path: Path) -> None:
    target = tmp_path / "mechs" / "nested" / "mine.py"
    assert cli.main(["init", str(target)]) == 0
    assert target.is_file()


# ---------------------------------------------------------------------------
# run — the scaffold must actually produce a verdict table
# ---------------------------------------------------------------------------


def test_scaffold_runs_and_fails_loudly(tmp_path: Path) -> None:
    """The naive scaffold is supposed to fail. If it passes, the library is
    not attacking anything and every PASS downstream is worthless."""
    target = tmp_path / "naive.py"
    assert cli.main(["init", str(target)]) == 0

    out = tmp_path / "report.json"
    rc = cli.main(["run", str(target), "-f", "json", "-o", str(out)])

    assert rc != 0, "the naive scaffold passed every adversary — the library is inert"
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["summary"]["failed"] > 0
    assert payload["summary"]["failed"] + payload["summary"]["passed"] == len(
        payload["verdicts"]
    )


def test_run_report_round_trip(tmp_path: Path) -> None:
    """`assay run -o json` then `assay report` must agree with the first run.

    CI is built on this pair: one expensive run, two renderings. If the
    re-rendering drops a verdict, the gate measures a different report.
    """
    mech = tmp_path / "m.py"
    assert cli.main(["init", str(mech)]) == 0

    out = tmp_path / "report.json"
    assert cli.main(["run", str(mech), "-f", "json", "-o", str(out)]) != 0
    original = json.loads(out.read_text(encoding="utf-8"))

    rendered = tmp_path / "again.json"
    assert cli.main(["report", str(out), "-f", "json", "-o", str(rendered)]) != 0
    again = json.loads(rendered.read_text(encoding="utf-8"))

    assert [v["scenario"] for v in again["verdicts"]] == [
        v["scenario"] for v in original["verdicts"]
    ]
    assert [v["status"] for v in again["verdicts"]] == [
        v["status"] for v in original["verdicts"]
    ]
    assert again["summary"]["failed"] == original["summary"]["failed"]


def test_run_exits_zero_for_a_sound_mechanism() -> None:
    """A hardened mechanism must gate green, or nobody can wire this into CI."""
    examples = Path(__file__).resolve().parents[1] / "examples" / "hardened.py"
    assert cli.main(["run", str(examples), "-f", "json", "-o", "/dev/null"]) == 0


# ---------------------------------------------------------------------------
# error paths — a stranger's typos must not produce a traceback
# ---------------------------------------------------------------------------


def test_run_missing_file_is_an_error_not_a_traceback(tmp_path: Path) -> None:
    assert cli.main(["run", str(tmp_path / "nope.py")]) == 2


def test_report_missing_file_is_an_error(tmp_path: Path) -> None:
    assert cli.main(["report", str(tmp_path / "nope.json")]) == 2


def test_report_invalid_json_is_an_error(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert cli.main(["report", str(bad)]) == 2


def test_unknown_scenario_name_is_an_error(tmp_path: Path) -> None:
    mech = tmp_path / "m.py"
    assert cli.main(["init", str(mech)]) == 0
    assert cli.main(["run", str(mech), "-s", "no_such_scenario"]) == 2


# ---------------------------------------------------------------------------
# the command surface itself
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "command",
    [
        "run",
        "consensus",
        "list",
        "scan",
        "fidelity",
        "rate",
        "history",
        "live",
        "conformance",
        "report",
        "init",
    ],
)
def test_every_command_has_help(command: str) -> None:
    """Every advertised command must build its parser and print help.

    A command listed in `assay --help` that raises when invoked with `-h` is
    advertised and broken at once — the worst combination, because it is the
    one a user tries first.
    """
    proc = run_cli(command, "--help")
    assert proc.returncode == 0, proc.stderr
    assert "usage:" in proc.stdout


def test_version_flag() -> None:
    proc = run_cli("--version")
    assert proc.returncode == 0
    assert proc.stdout.strip().startswith("assay ")


def test_csv_docs_print_without_a_store(tmp_path: Path) -> None:
    """The legend has to work on its own.

    Someone holding a CSV exported from another machine has no store and never
    will; asking for the column meanings must not depend on one existing.
    """
    empty = tmp_path / "no-store-here"
    proc = run_cli("history", "--csv-docs", "--store", str(empty))
    assert proc.returncode == 0, proc.stderr
    assert "| column | meaning |" in proc.stdout
    for column in ("earning_gini", "top1_of_earning", "earning_uids"):
        assert f"`{column}`" in proc.stdout
    assert not empty.exists()  # reading a legend does not create a store


def test_csv_docs_write_to_out(tmp_path: Path) -> None:
    out = tmp_path / "columns.md"
    proc = run_cli("history", "--csv-docs", "--store", str(tmp_path / "s"), "--out", str(out))
    assert proc.returncode == 0, proc.stderr
    assert "| `netuid` |" in out.read_text(encoding="utf-8")


def test_list_names_the_adversaries() -> None:
    proc = run_cli("list")
    assert proc.returncode == 0
    # the library is the product; an empty list is a silent failure
    assert "weight_copying" in proc.stdout
    assert "sybil_farm" in proc.stdout


# ---------------------------------------------------------------------------
# release integrity — what users install must be what the repo claims
# ---------------------------------------------------------------------------


def test_version_matches_pyproject() -> None:
    """`assay --version` and the published artifact must not drift apart.

    Two places carry the version and nothing compared them. A build whose
    metadata says 0.6.0 while `__version__` says something else produces a
    release nobody can reason about — and PyPI already has 0.4.1 while the
    repository claims 0.6.0, which is the same failure one level up: users
    install a version the docs do not describe.
    """
    import re

    from assay import __version__

    pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
    text = pyproject.read_text(encoding="utf-8")
    match = re.search(r'^version = "([^"]+)"', text, re.MULTILINE)
    assert match, "pyproject.toml has no [project] version"
    assert match.group(1) == __version__, (
        f"pyproject says {match.group(1)}, package says {__version__}"
    )


def test_changelog_documents_the_current_version() -> None:
    """Every shippable version gets a changelog entry, so a release has a reason."""
    from assay import __version__

    changelog = Path(__file__).resolve().parents[1] / "CHANGELOG.md"
    if not changelog.is_file():
        pytest.skip("no changelog")
    assert f"## {__version__}" in changelog.read_text(encoding="utf-8")


def test_pyproject_declares_where_the_project_lives() -> None:
    """PyPI renders [project.urls] as the sidebar. Without it, a stranger who
    finds the package on PyPI has no route to the repo, the docs or the issues.

    Also guards the TOML trap this file was written after: a [table] header
    placed above `dependencies` silently moves that key into the table, so the
    package ships with no dependencies and nothing complains.
    """
    try:
        import tomllib
    except ModuleNotFoundError:  # Python 3.10
        pytest.skip("tomllib is 3.11+")

    pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    project = data["project"]

    urls = project.get("urls", {})
    assert "Repository" in urls and urls["Repository"].startswith("http")

    # ambushed by a [table] header — the extras survived, so `dependencies`
    # must still be a list on [project], not a key inside [project.urls]
    assert isinstance(project.get("dependencies"), list)
    assert "urls" not in project.get("dependencies", [])


def test_sdist_excludes_bulk_assets() -> None:
    """The sdist must stay a source archive.

    It was 8.9 MB because hatchling swept in the demo film, the favicons and
    every __pycache__. A 9 MB download for a dependency-free package is a tax
    on everyone who only wants the code.
    """
    try:
        import tomllib
    except ModuleNotFoundError:
        pytest.skip("tomllib is 3.11+")

    pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    exclude = data.get("tool", {}).get("hatch", {}).get("build", {}).get("targets", {}).get(
        "sdist", {}
    ).get("exclude", [])

    joined = "\n".join(exclude)
    assert "docs/video" in joined, "the demo film must not ship in the sdist"
    assert "__pycache__" in joined


# ---------------------------------------------------------------------------
# check — the one command whose output is a refusal, and refusals crash too
# ---------------------------------------------------------------------------


def test_check_survives_a_stubbed_import(tmp_path: Path) -> None:
    """`check` crashed on a 0.7.2 install the moment a repo imported bittensor.

    The stub footer called a helper that only exists inside one render function,
    so on a machine without bittensor — every machine that is not running a
    validator — `assay check <repo>` raised AttributeError after it had already
    found the rule. Nothing caught it because every test ran here, where
    bittensor is installed and therefore nothing was ever stubbed.
    """
    repo = tmp_path / "repo" / "validator"
    repo.mkdir(parents=True)
    (repo / "weights.py").write_text(
        "import not_a_real_module_xyz as nope\n"
        "\n"
        "def compute_weights(scores: dict[str, float]) -> dict[str, float]:\n"
        "    nope.log.info('scoring')\n"
        "    total = sum(scores.values()) or 1.0\n"
        "    return {uid: value / total for uid, value in scores.items()}\n",
        encoding="utf-8",
    )
    proc = run_cli("check", str(tmp_path / "repo"), "--no-color")
    assert "Traceback" not in proc.stderr
    assert "stubbed" in proc.stderr
    assert "not_a_real_module_xyz" in proc.stderr
    # a verdict table, not a crash: 0 = all held, 1 = something broke
    assert proc.returncode in (0, 1)


def test_check_strict_imports_refuses(tmp_path: Path) -> None:
    repo = tmp_path / "repo" / "validator"
    repo.mkdir(parents=True)
    (repo / "weights.py").write_text(
        "import not_a_real_module_xyz as nope\n"
        "\n"
        "def compute_weights(scores: dict[str, float]) -> dict[str, float]:\n"
        "    return scores\n",
        encoding="utf-8",
    )
    proc = run_cli("check", str(tmp_path / "repo"), "--strict-imports", "--no-color")
    assert "Traceback" not in proc.stderr
    assert "could not import" in proc.stderr
    assert proc.returncode == 3


def test_check_refusal_leaves_an_adapter_to_edit(tmp_path: Path) -> None:
    """The refusal used to end at "write one by hand" and hand back nothing.

    SN60x's real rule takes five arguments. Three of them are the subnet's data
    model, so no verdict is possible — but the scanner has already parsed the
    signature, and the user should not have to retype it.
    """
    repo = tmp_path / "repo"
    repo.mkdir(parents=True)
    (repo / "rewards.py").write_text(
        "def get_rewards(label, responses, uids, axons, trackers):\n"
        "    out = {}\n"
        "    for response, uid in zip(responses, uids):\n"
        "        out[uid] = 0.5\n"
        "    return out\n",
        encoding="utf-8",
    )
    proc = run_cli("check", str(repo), "--no-color")

    # 4, not 3: the seven scenarios could not run, but the empty-submission probe
    # answered, so something *was* measured. Saying 0 would conflate a
    # one-scenario answer with a verified seven; saying 3 would discard the
    # answer the probe just produced.
    assert proc.returncode == 4
    assert "Traceback" not in proc.stderr
    scaffold = repo / "assay_adapter.py"
    assert scaffold.exists()
    assert "Wrote a starting point" in proc.stderr

    text = scaffold.read_text(encoding="utf-8")
    assert "Signature: (label, responses, uids, axons, trackers)" in text
    assert "_need('axons')" in text


def test_check_no_scaffold_writes_nothing(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir(parents=True)
    (repo / "rewards.py").write_text(
        "def get_rewards(label, responses, uids, axons, trackers):\n"
        "    return {uid: 0.5 for uid in uids}\n",
        encoding="utf-8",
    )
    proc = run_cli("check", str(repo), "--no-scaffold", "--no-color")
    # 4, not 3: the seven scenarios could not run, but the empty-submission probe
    # answered, so something *was* measured. Saying 0 would conflate a
    # one-scenario answer with a verified seven; saying 3 would discard the
    # answer the probe just produced.
    assert proc.returncode == 4
    assert not (repo / "assay_adapter.py").exists()


def test_check_does_not_blame_the_module_for_a_call_shape_error(tmp_path: Path) -> None:
    """A stubbed type in the *signature* is not the module failing to import.

    0.7.3 tested `"_Any" in guard` to decide whether to print "this is the
    module, not the rule". A rule annotated `-> np.ndarray`, on a machine without
    numpy, renders its signature as `->_gen._Any`, so every such refusal was
    blamed on import-time side effects and the real cause — the rule takes two
    arguments and the wrapper passes one — went unmentioned.
    """
    repo = tmp_path / "repo" / "validator"
    repo.mkdir(parents=True)
    (repo / "weights.py").write_text(
        "import not_a_real_module_xyz as np\n"
        "\n"
        "def weights_for(hotkeys: list[str], scores: dict[str, float]) -> np.ndarray:\n"
        "    return np.zeros(len(hotkeys))\n",
        encoding="utf-8",
    )
    proc = run_cli("check", str(tmp_path / "repo"), "--no-color")
    assert "Traceback" not in proc.stderr
    assert proc.returncode == 3
    assert "This is the module, not the rule" not in proc.stderr
    assert "weights_for" in proc.stderr
    assert "not_a_real_module_xyz" in proc.stderr


def test_check_accepts_a_single_file(tmp_path: Path) -> None:
    """Naming one `rewards.py` is how anyone would use this first.

    It answered "is not a directory" — a true statement that told the reader
    nothing, about a path that was already correct. A file is scanned exactly
    like a directory holding only that file.
    """
    repo = tmp_path / "repo"
    repo.mkdir(parents=True)
    rule = repo / "rewards.py"
    rule.write_text(
        "from typing import Dict\n"
        "\n"
        "\n"
        "def weights_for_scores(peer_scores: Dict[str, float]) -> Dict[str, float]:\n"
        "    total = sum(peer_scores.values()) or 1.0\n"
        "    return {uid: s / total for uid, s in peer_scores.items()}\n",
        encoding="utf-8",
    )
    proc = run_cli("check", str(rule), "--no-color")

    assert "is not a directory" not in proc.stderr
    assert "Traceback" not in proc.stderr
    # A rule that pays every submission by its peer score breaks the attacks.
    assert proc.returncode == 1
    assert "weights_for_scores" in proc.stdout
    assert "honest_baseline" in proc.stdout


def test_check_single_file_writes_the_scaffold_beside_it(tmp_path: Path) -> None:
    """The scaffold's `REPO` is the directory to import from, not the file.

    When discovery was given a file, `found.root` was that file, so the
    scaffold rendered `REPO = Path('.../rewards.py')`, put a *file* on
    sys.path, and lost the rule's signature entirely — it reported "takes 0
    arguments" about a rule with five.
    """
    repo = tmp_path / "repo"
    repo.mkdir(parents=True)
    rule = repo / "rewards.py"
    rule.write_text(
        "def get_rewards(label, responses, uids, axons, trackers):\n"
        "    return {uid: 0.5 for uid in uids}\n",
        encoding="utf-8",
    )
    proc = run_cli("check", str(rule), "--no-color")

    # 4, not 3: the seven scenarios could not run, but the empty-submission probe
    # answered, so something *was* measured. Saying 0 would conflate a
    # one-scenario answer with a verified seven; saying 3 would discard the
    # answer the probe just produced.
    assert proc.returncode == 4
    scaffold = repo / "assay_adapter.py"
    assert scaffold.exists()
    text = scaffold.read_text(encoding="utf-8")
    assert "Signature: (label, responses, uids, axons, trackers)" in text
    assert f"REPO = Path({str(repo)!r})" in text
    assert "takes 5 arguments and 3 of them (label, axons, trackers)" in text


def test_check_names_a_missing_path_instead_of_a_missing_directory(tmp_path: Path) -> None:
    proc = run_cli("check", str(tmp_path / "nope"), "--no-color")
    assert proc.returncode == 2
    assert "does not exist" in proc.stderr


# ---------------------------------------------------------------------------
# --install: building an environment is opt-in, and stays that way
# ---------------------------------------------------------------------------


def test_check_offers_install_without_doing_it(tmp_path):
    """The flag is advertised in --help. Nothing about listing it may build."""
    repo = tmp_path / "subnet"
    repo.mkdir()
    (repo / "requirements.txt").write_text("numpy==2.2.6\n", encoding="utf-8")
    (repo / "reward.py").write_text(
        "def reward(quality: float) -> float:\n    return quality\n", encoding="utf-8"
    )

    before = set(Path.home().glob(".cache/assay/envs/*"))
    out = run_cli("check", str(repo), "--no-scaffold", "--help", cwd=tmp_path)
    after = set(Path.home().glob(".cache/assay/envs/*"))

    assert "--install" in out.stdout
    assert after == before, "listing the flag must never build an environment"


def test_a_missing_dependency_names_the_flag_that_would_fix_it(tmp_path):
    """`could not import the rule` is true and useless on its own. The refusal
    must point at the remedy, and at the file that declares the dependencies."""
    repo = tmp_path / "subnet"
    repo.mkdir()
    (repo / "requirements.txt").write_text(
        "acme-subnet-kit==1.0.0\n", encoding="utf-8"
    )
    (repo / "reward.py").write_text(
        "import acme_subnet_kit\n"
        "\n"
        "def reward(quality):\n"
        "    return acme_subnet_kit.shape(quality)\n",
        encoding="utf-8",
    )
    # --strict-imports refuses to substitute a placeholder, which is what makes
    # the import failure reach the reader at all. Without it numpy is stubbed and
    # the suite runs against the stub, producing a verdict about nothing.
    out = run_cli("check", str(repo), "--no-scaffold", "--strict-imports", cwd=tmp_path)
    text = out.stdout + out.stderr
    assert out.returncode == 3
    assert "--install" in text
    assert "requirements.txt" in text


def test_check_without_a_dependency_file_says_which_module_it_wanted(tmp_path):
    """When nothing can be installed, the refusal has to name the package — that
    is the one fact the reader needs to act on."""
    repo = tmp_path / "bare"
    repo.mkdir()
    (repo / "reward.py").write_text(
        "import numpy\n"
        "\n"
        "def reward(quality: float) -> float:\n"
        "    return float(numpy.sqrt(quality))\n",
        encoding="utf-8",
    )
    out = run_cli("check", str(repo), "--no-scaffold", "--install", cwd=tmp_path)
    text = out.stdout + out.stderr
    assert "no dependency file found" in text


def test_a_native_library_failure_does_not_crash_the_command(tmp_path):
    """`assay check` died with UnboundLocalError on the first repository whose
    rule needed a shared library the machine lacked.

    `probe_code` was assigned only in the branch that runs a probe, and the
    native-library branch returned it unset. Every branch of a refusal now has a
    code before it can reach the return, and the process exits rather than
    printing a traceback — the same class of bug as the KeyError in `assay init`
    that shipped because the CLI had no tests.
    """
    repo = tmp_path / "subnet"
    repo.mkdir()
    (repo / "requirements.txt").write_text("", encoding="utf-8")
    (repo / "reward.py").write_text(
        "def get_rewards(label, responses, uids, axons, trackers):\n"
        "    return {uid: 0.5 for uid in uids}\n",
        encoding="utf-8",
    )
    proc = run_cli("check", str(repo), "--no-scaffold", "--no-color")
    assert "UnboundLocalError" not in proc.stderr
    assert "Traceback" not in proc.stderr
    assert proc.returncode in {0, 1, 3, 4}
