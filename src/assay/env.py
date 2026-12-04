"""Build an isolated environment from a repository's declared dependencies.

`assay check` used to answer every missing dependency with a stub: a placeholder
module that answers any attribute and refuses arithmetic. That was the right
default — it never fabricates a verdict — but it cost the tool its most useful
claim, because the answer to "can you judge this subnet" was almost always
"no".

The barrier was measured on SN22, the first third-party subnet this tool judged:
seven pip packages and a Python version, no GPU, no `torch`. Nothing about it is
conceptual. It is a build step, and this module is that build step.

Three rules hold this together:

  * **Nothing is installed without being asked for.** Building an environment
    runs a repository's own install metadata, which is arbitrary code. It happens
    only under `--install`, and the plan is printed before it runs.
  * **Nothing touches the caller's interpreter.** Each repository gets its own
    venv under `~/.cache/assay/envs/`, keyed by the path and by the content of
    its dependency files. Change a requirement, get a new environment; the old
    one is left alone rather than mutated.
  * **A failed build is reported as a failure.** The point of all this is to
    stop saying "could not import" — so a build that fails must name the package
    that broke and the interpreter it wanted, not quietly fall back to stubs.
"""
from __future__ import annotations

import hashlib
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

CACHE_ROOT = Path(os.environ.get("ASSAY_ENV_HOME") or Path.home() / ".cache" / "assay" / "envs")

#: Dependency declarations, in the order we trust them. The first file that
#: exists and yields at least one requirement wins; we do not merge files, since
#: a repo with both `requirements.txt` and `pyproject.toml` usually means the
#: latter is packaging metadata and the former is the pinned environment.
DECLARATIONS = ("requirements.txt", "requirements-dev.txt", "pyproject.toml")

MARKER = ".assay-ready"


@dataclass
class Plan:
    """What would be installed, and where. Printed before anything runs."""

    repo: Path
    source: Path | None
    requirements: list[str]
    digest: str
    env_dir: Path
    python_wanted: str | None = None
    notes: list[str] = field(default_factory=list)

    @property
    def empty(self) -> bool:
        return not self.requirements

    def describe(self) -> str:
        lines = [f"environment for {self.repo}"]
        if self.source is not None:
            lines.append(f"  declarations  {self.source.name}")
        lines.append(f"  packages      {len(self.requirements)}")
        for name in self.requirements[:12]:
            lines.append(f"    {name}")
        if len(self.requirements) > 12:
            lines.append(f"    … and {len(self.requirements) - 12} more")
        if self.python_wanted:
            lines.append(f"  requires      {self.python_wanted}")
        lines.append(f"  location      {self.env_dir}")
        lines.extend(f"  note          {note}" for note in self.notes)
        return "\n".join(lines)


def _hash(paths: list[Path], extra: str = "") -> str:
    digest = hashlib.sha256()
    for path in paths:
        digest.update(path.name.encode())
        try:
            digest.update(path.read_bytes())
        except OSError:
            digest.update(b"<unreadable>")
    digest.update(extra.encode())
    return digest.hexdigest()[:16]


def _read_requirements(path: Path) -> list[str]:
    """Lines a `pip install -r` would read, with comments and options removed.

    Options are dropped rather than forwarded: `--index-url` and `-f` in a
    repository's requirements file point at wherever its author builds, and
    honouring them would make this tool an uncontrolled fetcher.
    """
    out: list[str] = []
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return out
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or line.startswith("-"):
            continue
        out.append(line)
    return out


def _read_pyproject(path: Path) -> tuple[list[str], str | None]:
    """`[project] dependencies` and `requires-python`, or nothing.

    tomllib is 3.11+, and this package supports 3.10. On 3.10 the file is read
    with a narrow regex over the `dependencies = [...]` array, which is enough
    for the shape almost every subnet writes. A file we cannot read yields no
    requirements and a note, never a guess.
    """
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return [], None

    wanted = None
    match = re.search(r'requires-python\s*=\s*["\']([^"\']+)["\']', text)
    if match:
        wanted = match.group(1)

    try:
        import tomllib  # type: ignore[import-not-found]
    except ModuleNotFoundError:
        tomllib = None  # type: ignore[assignment]

    if tomllib is not None:
        try:
            data = tomllib.loads(text)
        except Exception:
            data = None
        if isinstance(data, dict):
            project = data.get("project") or {}
            deps = project.get("dependencies")
            if isinstance(deps, list):
                return [str(d) for d in deps if str(d).strip()], wanted
            poetry = ((data.get("tool") or {}).get("poetry") or {}).get("dependencies")
            if isinstance(poetry, dict):
                return [k for k in poetry if k.lower() != "python"], wanted
            return [], wanted

    block = re.search(r"^dependencies\s*=\s*\[(.*?)\]", text, re.S | re.M)
    if block:
        return re.findall(r'["\']([^"\']+)["\']', block.group(1)), wanted
    return [], wanted


#: Directories a dependency scan never descends into. A `pyproject.toml` under
#: `tests/` or `.venv/` describes something that is not this project.
SKIP_DIRS = frozenset(
    {".git", ".venv", "venv", "node_modules", "__pycache__", ".tox", ".mypy_cache",
     "tests", "test", "docs", "examples", ".github", "build", "dist"}
)

MAX_DEPTH = 4

#: A requirement is a local workspace package, not something pip can fetch. Its
#: name is in the set below, so it is dropped with a note rather than failing the
#: install halfway through.
_NAME = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")


def _requirement_name(spec: str) -> str:
    match = _NAME.match(spec)
    return (match.group(1) if match else spec).lower().replace("_", "-")


def _declarations(repo: Path) -> list[Path]:
    """Dependency files, root first, then nested ones, shallowest first."""
    found: list[tuple[int, Path]] = []
    for name in DECLARATIONS:
        path = repo / name
        if path.is_file():
            found.append((0, path))

    for depth in range(1, MAX_DEPTH + 1):
        pattern = "/".join(["*"] * depth)
        for path in sorted(repo.glob(f"{pattern}/{Path(DECLARATIONS[0]).name}")):
            if any(part in SKIP_DIRS for part in path.relative_to(repo).parts):
                continue
            found.append((depth, path))
        for path in sorted(repo.glob(f"{pattern}/pyproject.toml")):
            if any(part in SKIP_DIRS for part in path.relative_to(repo).parts):
                continue
            if (depth, path) not in found:
                found.append((depth, path))

    seen: set[Path] = set()
    ordered: list[Path] = []
    for _depth, path in sorted(found, key=lambda pair: (pair[0], str(pair[1]))):
        if path in seen:
            continue
        seen.add(path)
        ordered.append(path)
    return ordered


def _local_names(files: list[Path]) -> set[str]:
    """Names of packages this repository defines itself.

    A uv/hacth workspace lists siblings by bare name — `dependencies = ["common"]`
    — which pip would try to fetch from an index and fail on. Dropping them is
    what makes a monorepo installable at all.
    """
    names: set[str] = set()
    for path in files:
        if path.name != "pyproject.toml":
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        match = re.search(r'^\s*name\s*=\s*["\']([^"\']+)["\']', text, re.M)
        if match:
            names.add(match.group(1).lower().replace("_", "-"))
    names.add("self")
    return names


def plan(repo: Path, *, cache_root: Path | None = None) -> Plan:
    """Work out what this repository needs. Does not install anything."""
    repo = repo.resolve()
    root = cache_root or CACHE_ROOT
    notes: list[str] = []

    declarations = _declarations(repo)

    # A root file that declares dependencies wins outright: a repo with both a
    # pinned `requirements.txt` and packaging metadata means the former is the
    # environment. Only when the root declares nothing do the nested member
    # projects get read, which is how a workspace is meant to be installed.
    chosen: list[Path] = []
    requirements: list[str] = []
    python_wanted: str | None = None

    for path in declarations:
        if path.parent != repo:
            continue
        found = (
            _read_requirements(path)
            if path.name.endswith(".txt")
            else _read_pyproject(path)[0]
        )
        if path.name == "pyproject.toml":
            python_wanted = _read_pyproject(path)[1] or python_wanted
        if found:
            chosen = [path]
            requirements = found
            break

    if not requirements:
        merged: list[str] = []
        seen_specs: set[str] = set()
        for path in declarations:
            found, wanted = (
                (_read_requirements(path), None)
                if path.name.endswith(".txt")
                else _read_pyproject(path)
            )
            if wanted and not python_wanted:
                python_wanted = wanted
            for spec in found:
                if spec not in seen_specs:
                    seen_specs.add(spec)
                    merged.append(spec)
            if found:
                chosen.append(path)
        requirements = merged

    if requirements:
        local = _local_names(declarations)
        kept = [spec for spec in requirements if _requirement_name(spec) not in local]
        dropped = len(requirements) - len(kept)
        if dropped:
            notes.append(
                f"{dropped} requirement(s) name packages this repository builds "
                "itself; they are not on an index and were skipped"
            )
        requirements = kept
        if len(chosen) > 1:
            notes.append(
                "merged from " + ", ".join(str(p.relative_to(repo)) for p in chosen)
            )

    if not requirements:
        if declarations:
            notes.append(
                f"{declarations[0].name} declares no installable dependencies — if the "
                "rule needs a package, `assay check` will say which one"
            )
        else:
            notes.append(
                "no dependency file found — if the rule needs a package, "
                "`assay check` will say which one"
            )

    if python_wanted:
        # Environments are built with the interpreter running assay. When the
        # repository asks for a newer one, say so here: the install still runs,
        # but a failure afterwards is going to be about the interpreter and the
        # reader should know that before reading a verdict.
        floor = re.search(r">=\s*(\d+)\.(\d+)", python_wanted)
        if floor:
            wanted = (int(floor.group(1)), int(floor.group(2)))
            if sys.version_info[:2] < wanted:
                notes.append(
                    f"this repository asks for python {python_wanted}, and assay is "
                    f"running {sys.version_info.major}.{sys.version_info.minor}"
                )

    source = chosen[0] if chosen else None
    # Keyed by location as well as content. Two subnets both cloned as `subnet`
    # with identical requirements must not share a tree: one of them may need an
    # editable install, or resolve a pin against its own vendored copy, and the
    # second would silently inherit the first's answer.
    extra = f"{python_wanted or ''}\x00{repo}"
    digest = _hash(chosen, extra)
    env_dir = root / f"{repo.name}-{digest}"

    return Plan(
        repo=repo,
        source=source,
        requirements=requirements,
        digest=digest,
        env_dir=env_dir,
        python_wanted=python_wanted,
        notes=notes,
    )


def interpreter(env_dir: Path) -> Path:
    """The python inside a built environment."""
    return env_dir / ("Scripts" if os.name == "nt" else "bin") / (
        "python.exe" if os.name == "nt" else "python"
    )


def is_ready(plan_: Plan) -> bool:
    """A built environment whose marker still matches the declarations."""
    marker = plan_.env_dir / MARKER
    if not marker.is_file() or not interpreter(plan_.env_dir).is_file():
        return False
    try:
        return marker.read_text(encoding="utf-8").strip() == plan_.digest
    except OSError:
        return False


@dataclass
class Build:
    """The outcome of a build. `ok` is the only thing callers should branch on."""

    ok: bool
    env_dir: Path | None
    detail: str
    reused: bool = False
    #: Requirements that could not be installed. Recorded, never fatal: an
    #: environment missing one declared package can still read the rule, and the
    #: self-check reports whatever is genuinely missing at import time.
    skipped: list[str] = field(default_factory=list)

    @property
    def python(self) -> Path | None:
        return interpreter(self.env_dir) if self.env_dir else None


def build(
    plan_: Plan,
    *,
    timeout: float = 1800.0,
    on_line=None,
) -> Build:
    """Create the venv and install the plan's requirements into it.

    Idempotent: a plan whose environment is already built and whose digest still
    matches returns immediately. A build failure leaves the environment without a
    marker, so the next run retries instead of trusting a half-installed tree.
    """
    if is_ready(plan_):
        return Build(True, plan_.env_dir, "already built", reused=True)

    plan_.env_dir.parent.mkdir(parents=True, exist_ok=True)
    if plan_.env_dir.exists():
        # A previous attempt left something here. Rebuilding from scratch is
        # cheaper to reason about than repairing an unknown partial state.
        import shutil

        shutil.rmtree(plan_.env_dir, ignore_errors=True)

    def run(args: list[str], what: str) -> tuple[bool, str]:
        try:
            proc = subprocess.run(
                args,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            return False, f"{what} timed out after {timeout:.0f}s"
        except OSError as exc:
            return False, f"{what} could not start: {exc}"
        if proc.returncode != 0:
            tail = (proc.stderr or proc.stdout or "").strip().splitlines()
            return False, tail[-1] if tail else f"{what} failed"
        if on_line:
            for line in (proc.stdout or "").splitlines():
                if line.strip():
                    on_line(line.strip())
        return True, ""

    ok, detail = run([sys.executable, "-m", "venv", str(plan_.env_dir)], "creating the environment")
    if not ok:
        return Build(False, None, detail)

    python = interpreter(plan_.env_dir)
    if not python.is_file():
        return Build(False, None, "the environment was created without an interpreter")

    skipped: list[str] = []
    if plan_.requirements:
        # Installed from a file we write, not from the repository's own: the list
        # may be merged across several workspace members, and the repository's
        # file may carry `--index-url` or `-f` options that would make this tool
        # fetch from wherever its author builds.
        import tempfile

        def install(specs: list[str], label: str) -> tuple[bool, str]:
            if not specs:
                return True, ""
            with tempfile.NamedTemporaryFile(
                "w", suffix=".txt", delete=False, encoding="utf-8"
            ) as handle:
                handle.write("\n".join(specs) + "\n")
                temp = handle.name
            try:
                return run(
                    [
                        str(python), "-m", "pip", "install",
                        "--disable-pip-version-check", "--no-input", "-q",
                        "-r", temp,
                    ],
                    label,
                )
            finally:
                try:
                    os.unlink(temp)
                except OSError:
                    pass

        # Two tiers, because one bad dependency must not cost the whole
        # environment. SOMA declares 134 requirements and one of them —
        # a benchmark harness fetched from git — fails to build its wheel. The
        # first version installed all-or-nothing, so that single failure left a
        # virtualenv containing nothing but pip, and the rule under test was
        # reported as unimportable for a reason that had nothing to do with it.
        #
        # Plain index requirements go in as one batch. Anything fetched from a
        # URL or a VCS goes in one at a time, so a failure is isolated to the
        # package that caused it and is recorded rather than fatal.
        plain = [r for r in plan_.requirements if "://" not in r and not r.startswith("git+")]
        remote = [r for r in plan_.requirements if r not in plain]

        ok, detail = install(plain, "installing dependencies")
        if not ok:
            return Build(False, plan_.env_dir, detail)

        for spec in remote:
            ok, detail = install([spec], f"installing {spec}")
            if not ok:
                skipped.append(spec)

    (plan_.env_dir / MARKER).write_text(plan_.digest, encoding="utf-8")
    return Build(
        True,
        plan_.env_dir,
        "built" if not skipped else f"built without {len(skipped)} package(s)",
        skipped=skipped,
    )


def search_path(env_dir: Path) -> list[Path]:
    """Every directory in the environment that could hold importable modules.

    Prepended to a subprocess's `PYTHONPATH` rather than activated, so the
    caller's interpreter is untouched and a stale `activate` script cannot leak
    into anything.
    """
    base = env_dir / ("Lib" if os.name == "nt" else "lib")
    found: list[Path] = []
    if base.is_dir():
        for child in sorted(base.iterdir()):
            site = child / "site-packages"
            if site.is_dir():
                found.append(site)
    return found


def pythonpath(env_dir: Path | None, *extra: Path | str) -> str:
    """A PYTHONPATH value: the given directories, then the environment's."""
    parts = [str(p) for p in extra if p]
    if env_dir is not None:
        parts.extend(str(p) for p in search_path(env_dir))
    return os.pathsep.join(parts)


def chain_hint() -> str:
    """The sentence every command prints when `bittensor` is missing.

    `assay conformance` already did this well — it says what is skipped, why, and
    the exact install line. `scan` and `check` said only "No module named
    'bittensor'", which tells a first-time reader what broke and nothing about
    what to do; `tests/test_chain_hint.py` pins that all three now agree.
    """
    return "install the chain extra:  pip install 'assay-bittensor[chain]'"
