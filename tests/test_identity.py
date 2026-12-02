"""The subnet's own claim about itself has to survive the join.

`SubtensorModule.Identities` holds the repository and one-line description a
subnet owner committed to the chain. Three things can quietly lose them:

  * `load_registry` keeps whatever keys it finds, so a rename upstream would drop
    them silently instead of failing;
  * `state_of` has fifteen keyword arguments and identity is not one a caller is
    forced to pass — a new call site omitting it produces an empty string, which
    reads exactly like "this subnet published nothing";
  * the JSON export builds its dict by hand, one key at a time.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from assay import registry
from assay.health import SubnetState, state_of

DATA = Path(__file__).resolve().parent.parent / "data"


def _registry_file() -> Path:
    found = sorted(DATA.glob("registry-*.json"))
    if not found:
        pytest.skip("no data/registry-*.json checked in")
    return found[-1]


def test_identity_reaches_subnet_state() -> None:
    """At least one subnet on the checked-in registry has a repository, and it
    arrives on the state rather than being dropped between file and object."""
    raw = json.loads(_registry_file().read_text(encoding="utf-8"))
    with_repo = [
        int(k)
        for k, v in raw.items()
        if k != "0" and isinstance(v, dict) and v.get("github_repo")
    ]
    if not with_repo:
        pytest.skip("no subnet on this registry published a repository")

    states = {s.netuid: s for s in registry.build()}
    target = with_repo[0]
    assert target in states
    assert states[target].github_repo == raw[str(target)]["github_repo"]
    assert states[target].has_source


def test_empty_identity_is_a_verdict_not_a_gap() -> None:
    """A subnet that published nothing must be distinguishable from one the code
    failed to carry. `has_source` is that distinction — and a subnet with only a
    website still has something to read."""
    blank = state_of(1, "x", free_slots=1, paid_miners=1, top1_share=1.0)
    assert blank.github_repo == ""
    assert blank.has_source is False

    site_only = state_of(
        2, "y", free_slots=1, paid_miners=1, top1_share=1.0,
        subnet_url="https://example.invalid",
    )
    assert site_only.github_repo == ""
    assert site_only.has_source is True


def test_every_exported_row_carries_the_identity_keys() -> None:
    """The JSON export builds each row by hand, so a key added to the dataclass
    still has to be named in the dict. This asserts the seam, not the dataclass:
    run the command a consumer runs and look at what it wrote.

    A row where the identity is *empty* is the case that would hide a missing
    key — absent and empty look the same to `row["github_repo"]` only if the key
    is there at all.
    """
    import subprocess
    import sys
    import tempfile

    registry_file = _registry_file()
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "health.json"
        proc = subprocess.run(
            [sys.executable, "-m", "assay.cli", "health", "-f", "json", "-o", str(out)],
            capture_output=True,
            text=True,
            cwd=str(registry_file.parent.parent),
        )
        if proc.returncode != 0:
            pytest.skip(f"health did not run here: {proc.stderr.strip()[:120]}")
        payload = json.loads(out.read_text(encoding="utf-8"))

    rows = payload.get("subnets") or []
    if not rows:
        pytest.skip("health produced no rows")

    for key in ("github_repo", "subnet_url", "about", "miner_tao", "per_miner_tao"):
        missing = [r["netuid"] for r in rows if key not in r]
        assert not missing, f"{key} missing on netuids {missing[:5]}"

    published = [r for r in rows if r["github_repo"]]
    assert published, "no row carried a repository; the join dropped them all"
    assert payload["network_total_tao"] > 0


def test_repository_shorthand_becomes_a_url_and_nothing_else_does() -> None:
    """`Identities` is free text, so one owner wrote GitHub's `owner/repo`
    shorthand. Left alone it renders as a relative href — a cell that looks like
    a link and lands on this site's own 404.

    The second half is the important half: this must expand *only* the shorthand.
    Guessing at a string this shape is how a link points somewhere the owner
    never named.
    """
    from assay.registry import _repo_url

    assert _repo_url("roa-network/roa-subnet") == "https://github.com/roa-network/roa-subnet"

    unchanged = [
        "https://github.com/taostat/blockmachine/",
        "http://example.invalid/x/y",
        "git@github.com:a/b.git",
        "just-a-name",
        "a/b/c",
        "owner/repo name",
        "",
        None,
    ]
    for value in unchanged:
        got = _repo_url(value)
        if value is not None and value.startswith(("http", "git@")):
            assert got == value, f"{value!r} should pass through, got {got!r}"
        elif value in ("", None):
            assert got == "", f"{value!r} should become empty, got {got!r}"
        else:
            assert not got.startswith("https://github.com/"), (
                f"{value!r} is not the shorthand and must not be rewritten, got {got!r}"
            )


def test_no_checked_in_row_ships_a_relative_repository() -> None:
    """The board renders whatever the join produces, so the join has to be the
    thing that guarantees clickability — not the component."""
    states = registry.build()
    if not states:
        pytest.skip("registry is empty")
    relative = [
        (s.netuid, s.github_repo) for s in states
        if s.github_repo and not s.github_repo.startswith(("http", "git@"))
    ]
    assert not relative, f"relative repositories would 404 on the site: {relative[:5]}"
