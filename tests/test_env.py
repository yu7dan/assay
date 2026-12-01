"""Tests for the environment builder.

The builder exists for one reason: `assay check` used to answer a missing
dependency with a placeholder, which meant the most useful question — can this
subnet be judged at all — was answered "no" almost every time. These tests pin
the parts that are easy to get subtly wrong: which files are read, what is
dropped, and when a build is considered done.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

from assay import env


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


# --------------------------------------------------------------------------
# reading declarations
# --------------------------------------------------------------------------


def test_requirements_txt_is_read_and_comments_dropped(tmp_path):
    write(
        tmp_path / "requirements.txt",
        "# pinned for the validator\n"
        "numpy==2.2.6\n"
        "\n"
        "pyarrow>=21  # parquet, for the upload\n",
    )
    plan = env.plan(tmp_path)
    assert plan.requirements == ["numpy==2.2.6", "pyarrow>=21"]
    assert plan.source == tmp_path / "requirements.txt"


def test_index_options_are_dropped_not_forwarded(tmp_path):
    """Honouring a repository's --index-url would make this tool fetch from
    wherever its author builds. The option is dropped, not passed through."""
    write(
        tmp_path / "requirements.txt",
        "--index-url https://example.invalid/simple\n"
        "--find-links ./wheels\n"
        "-r other.txt\n"
        "requests==2.32.0\n",
    )
    assert env.plan(tmp_path).requirements == ["requests==2.32.0"]


def test_a_root_file_wins_over_nested_ones(tmp_path):
    write(tmp_path / "requirements.txt", "numpy==2.2.6\n")
    write(tmp_path / "src" / "pkg" / "pyproject.toml", '[project]\ndependencies = ["torch"]\n')
    plan = env.plan(tmp_path)
    assert plan.requirements == ["numpy==2.2.6"]
    assert "torch" not in plan.requirements


def test_an_empty_root_falls_back_to_workspace_members(tmp_path):
    """A uv workspace root declares nothing and lists its members. Reading only
    the root reports 'no dependencies' for a repository that has plenty."""
    write(
        tmp_path / "pyproject.toml",
        '[project]\nname = "apex"\ndependencies = []\n'
        'requires-python = ">=3.12"\n'
        '[tool.uv.workspace]\nmembers = ["shared/*", "src/*"]\n',
    )
    write(
        tmp_path / "shared" / "common" / "pyproject.toml",
        '[project]\nname = "common"\ndependencies = ["loguru>=0.7.3", "pydantic>=2.11.3"]\n',
    )
    plan = env.plan(tmp_path)
    assert "loguru>=0.7.3" in plan.requirements
    assert "pydantic>=2.11.3" in plan.requirements
    assert plan.python_wanted == ">=3.12"


def test_members_that_name_each_other_are_not_fetched(tmp_path):
    """`dependencies = ["common"]` is a workspace sibling, not a package on an
    index. Installing it would fail halfway through the build."""
    write(
        tmp_path / "pyproject.toml",
        '[project]\nname = "root"\ndependencies = []\n',
    )
    write(
        tmp_path / "src" / "validator" / "pyproject.toml",
        '[project]\nname = "validator"\ndependencies = ["aiohttp>=3.9", "common", "bittensor==10.4.0"]\n',
    )
    write(
        tmp_path / "shared" / "common" / "pyproject.toml",
        '[project]\nname = "common"\ndependencies = ["loguru>=0.7.3"]\n',
    )
    plan = env.plan(tmp_path)
    assert "common" not in plan.requirements
    assert "aiohttp>=3.9" in plan.requirements
    assert "bittensor==10.4.0" in plan.requirements
    assert any("builds itself" in note for note in plan.notes)


def test_tests_and_venvs_are_never_scanned(tmp_path):
    write(tmp_path / "pyproject.toml", '[project]\nname = "r"\ndependencies = []\n')
    write(tmp_path / "tests" / "pyproject.toml", '[project]\ndependencies = ["pytest-xdist"]\n')
    write(tmp_path / ".venv" / "pyproject.toml", '[project]\ndependencies = ["leftover"]\n')
    plan = env.plan(tmp_path)
    assert "pytest-xdist" not in plan.requirements
    assert "leftover" not in plan.requirements


def test_no_declaration_file_says_so_instead_of_guessing(tmp_path):
    plan = env.plan(tmp_path)
    assert plan.requirements == []
    assert plan.empty
    assert any("no dependency file found" in note for note in plan.notes)


def test_a_newer_python_requirement_is_named_before_the_build(tmp_path):
    write(
        tmp_path / "pyproject.toml",
        '[project]\nname = "r"\ndependencies = ["x"]\nrequires-python = ">=9.9"\n',
    )
    plan = env.plan(tmp_path)
    assert plan.python_wanted == ">=9.9"
    assert any("9.9" in note for note in plan.notes)


# --------------------------------------------------------------------------
# the cache key
# --------------------------------------------------------------------------


def test_changing_a_requirement_changes_the_environment(tmp_path):
    """An environment is keyed by the content of its declarations, so a bumped
    pin builds somewhere new instead of mutating a tree pip already resolved."""
    path = write(tmp_path / "requirements.txt", "numpy==2.2.6\n")
    first = env.plan(tmp_path).env_dir
    path.write_text("numpy==2.3.0\n", encoding="utf-8")
    assert env.plan(tmp_path).env_dir != first


def test_the_same_declarations_reuse_the_environment(tmp_path):
    write(tmp_path / "requirements.txt", "numpy==2.2.6\n")
    assert env.plan(tmp_path).env_dir == env.plan(tmp_path).env_dir


def test_two_repositories_at_the_same_path_do_not_collide(tmp_path):
    """Keyed by name, not only by path: the same directory checked out twice at
    different paths must not share a half-built tree."""
    a = tmp_path / "one" / "subnet"
    b = tmp_path / "two" / "subnet"
    for root in (a, b):
        write(root / "requirements.txt", "numpy==2.2.6\n")
    assert env.plan(a).env_dir != env.plan(b).env_dir


# --------------------------------------------------------------------------
# readiness
# --------------------------------------------------------------------------


def test_an_unbuilt_plan_is_not_ready(tmp_path):
    write(tmp_path / "requirements.txt", "numpy==2.2.6\n")
    assert not env.is_ready(env.plan(tmp_path, cache_root=tmp_path / "envs"))


def test_a_built_marker_without_interpreter_is_not_ready(tmp_path):
    """A half-built environment — marker written, interpreter gone — must not be
    trusted. The next run rebuilds it."""
    write(tmp_path / "requirements.txt", "numpy==2.2.6\n")
    plan = env.plan(tmp_path, cache_root=tmp_path / "envs")
    plan.env_dir.mkdir(parents=True, exist_ok=True)
    (plan.env_dir / env.MARKER).write_text(plan.digest, encoding="utf-8")
    assert not env.is_ready(plan)


def test_a_stale_marker_is_not_ready(tmp_path):
    write(tmp_path / "requirements.txt", "numpy==2.2.6\n")
    plan = env.plan(tmp_path, cache_root=tmp_path / "envs")
    plan.env_dir.mkdir(parents=True, exist_ok=True)
    (plan.env_dir / env.MARKER).write_text("something else", encoding="utf-8")
    assert not env.is_ready(plan)


# --------------------------------------------------------------------------
# interpreter and paths
# --------------------------------------------------------------------------


def test_interpreter_path_matches_the_platform(tmp_path):
    path = env.interpreter(tmp_path)
    assert path.name.startswith("python")
    assert path.parent.name in {"bin", "Scripts"}


def test_search_path_finds_site_packages(tmp_path):
    site = tmp_path / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}" / "site-packages"
    site.mkdir(parents=True)
    found = env.search_path(tmp_path)
    if sys.platform == "win32":
        pytest.skip("layout differs on Windows")
    assert site in found


def test_pythonpath_keeps_callers_first(tmp_path):
    """The caller's directories must come before the environment's: the adapter
    imports `assay`, and the installed `assay` in an environment must never
    shadow the one that generated the adapter."""
    site = tmp_path / "lib" / "python3.12" / "site-packages"
    site.mkdir(parents=True)
    joined = env.pythonpath(tmp_path, "/first")
    assert joined.split(env.os.pathsep)[0] == "/first"


def test_pythonpath_without_an_environment_is_just_the_extras():
    assert env.pythonpath(None, "/a", "/b") == f"/a{env.os.pathsep}/b"


# --------------------------------------------------------------------------
# a failing dependency must not cost the whole environment
# --------------------------------------------------------------------------


def test_a_url_requirement_is_separated_from_index_requirements(tmp_path):
    """SOMA declares 134 requirements and one benchmark harness fetched from git
    fails to build its wheel. Installing all-or-nothing left a virtualenv
    containing nothing but pip, and the rule was then reported unimportable for a
    reason that had nothing to do with the rule."""
    write(
        tmp_path / "requirements.txt",
        "numpy==2.2.6\n"
        "git+https://github.com/someone/tool.git@main\n"
        "pyarrow>=21\n",
    )
    plan = env.plan(tmp_path)
    plain = [r for r in plan.requirements if "://" not in r]
    remote = [r for r in plan.requirements if "://" in r]
    assert plain == ["numpy==2.2.6", "pyarrow>=21"]
    assert remote == ["git+https://github.com/someone/tool.git@main"]


def test_a_fresh_build_has_no_skips():
    assert env.Build(True, None, "built").skipped == []


def test_a_skipped_package_is_recorded_not_swallowed():
    build = env.Build(True, None, "built without 1 package(s)", skipped=["git+x"])
    assert build.ok
    assert build.skipped == ["git+x"]
    assert "without 1" in build.detail
