"""Tests for resolving a subnet's repository from the chain.

The point of this module is that it only accepts one source — what the subnet
published on chain — and every way of not having that source is a refusal with
a reason. A guessed repository produces a verdict about code that is not the
mechanism, which is worse than no verdict at all.
"""
from __future__ import annotations

import io
import tarfile
from pathlib import Path

import pytest

from assay import repo as R


# ---------------------------------------------------------------------------
# parsing
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "url,expected",
    [
        ("https://github.com/DaniLabsAI/subnet", ("DaniLabsAI", "subnet")),
        ("https://github.com/DaniLabsAI/subnet/", ("DaniLabsAI", "subnet")),
        ("https://github.com/DaniLabsAI/subnet.git", ("DaniLabsAI", "subnet")),
        ("http://www.github.com/a/b", ("a", "b")),
    ],
)
def test_it_reads_a_github_url(url, expected):
    assert R.parse_github(url) == expected


@pytest.mark.parametrize(
    "url", ["", "   ", "https://gitlab.com/a/b", "github.com/a/b", "https://github.com/only-owner"]
)
def test_it_refuses_what_it_cannot_fetch(url):
    """A refusal names the reason. Silently cloning something else would attach
    this tool's verdict to code the subnet never claimed."""
    with pytest.raises(R.RepoUnavailable):
        R.parse_github(url)


# ---------------------------------------------------------------------------
# identity
# ---------------------------------------------------------------------------


def test_no_identity_is_a_reason_not_a_guess(monkeypatch):
    monkeypatch.setattr(R, "identity", lambda *a, **k: {})
    with pytest.raises(R.RepoUnavailable) as exc:
        R.repo_url(2)
    assert "has not published an on-chain identity" in str(exc.value)


def test_an_identity_without_a_repo_field_refuses(monkeypatch):
    monkeypatch.setattr(R, "identity", lambda *a, **k: {"subnet_name": "DaniLabs", "subnet_url": "https://danilabs.ai/"})
    with pytest.raises(R.RepoUnavailable) as exc:
        R.repo_url(2)
    assert "no github_repo" in str(exc.value)


def test_it_returns_the_url_the_subnet_published(monkeypatch):
    monkeypatch.setattr(
        R, "identity",
        lambda *a, **k: {"github_repo": "https://github.com/DaniLabsAI/subnet", "subnet_name": "DaniLabs"},
    )
    assert R.repo_url(2) == ("https://github.com/DaniLabsAI/subnet", "DaniLabs")


def test_a_published_non_github_url_is_refused_at_resolution(monkeypatch):
    monkeypatch.setattr(R, "identity", lambda *a, **k: {"github_repo": "https://gitlab.com/x/y"})
    with pytest.raises(R.RepoUnavailable):
        R.repo_url(9)


# ---------------------------------------------------------------------------
# unpacking
# ---------------------------------------------------------------------------


def tarball(path: Path, members: dict[str, bytes]) -> Path:
    with tarfile.open(path, "w:gz") as archive:
        for name, payload in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(payload)
            archive.addfile(info, io.BytesIO(payload))
    return path


def test_it_unpacks_a_normal_tree(tmp_path):
    src = tarball(tmp_path / "ok.tar.gz", {"sn2-main/README.md": b"hi", "sn2-main/src/x.py": b"pass"})
    dest = tmp_path / "out"
    dest.mkdir()
    with tarfile.open(src) as archive:
        R._safe_extract(archive, dest)
    assert (dest / "sn2-main" / "src" / "x.py").read_bytes() == b"pass"


def test_it_refuses_a_member_that_escapes_the_target(tmp_path):
    """A third-party tarball is untrusted input."""
    src = tarball(tmp_path / "evil.tar.gz", {"../../escaped.txt": b"no"})
    dest = tmp_path / "out"
    dest.mkdir()
    with tarfile.open(src) as archive:
        with pytest.raises(R.RepoUnavailable) as exc:
            R._safe_extract(archive, dest)
    assert "outside the target" in str(exc.value)
    assert not (tmp_path / "escaped.txt").exists()


def test_it_refuses_a_link_member(tmp_path):
    src = tmp_path / "link.tar.gz"
    with tarfile.open(src, "w:gz") as archive:
        info = tarfile.TarInfo("sn2-main/link")
        info.type = tarfile.SYMTYPE
        info.linkname = "/etc/passwd"
        archive.addfile(info)
    dest = tmp_path / "out"
    dest.mkdir()
    with tarfile.open(src) as archive:
        with pytest.raises(R.RepoUnavailable) as exc:
            R._safe_extract(archive, dest)
    assert "link" in str(exc.value)


# ---------------------------------------------------------------------------
# fetch caching
# ---------------------------------------------------------------------------


def test_a_repository_already_on_disk_is_not_refetched(tmp_path, monkeypatch):
    """`check --netuid 2` twice should not download twice."""
    import urllib.request

    dest = tmp_path / "DaniLabsAI-subnet"
    dest.mkdir()
    (dest / "pyproject.toml").write_text("[project]\n", encoding="utf-8")

    def explode(*a, **k):  # pragma: no cover - asserts by being called
        raise AssertionError("network was used for a cached repository")

    monkeypatch.setattr(urllib.request, "urlopen", explode)
    assert R.fetch("https://github.com/DaniLabsAI/subnet", cache=tmp_path) == dest


def test_a_download_failure_is_a_refusal_with_the_reason(tmp_path, monkeypatch):
    import urllib.request

    def fail(*a, **k):
        raise OSError("connection reset")

    monkeypatch.setattr(urllib.request, "urlopen", fail)
    with pytest.raises(R.RepoUnavailable) as exc:
        R.fetch("https://github.com/a/b", cache=tmp_path)
    assert "could not download" in str(exc.value)
    assert "main" in str(exc.value) and "master" in str(exc.value)


def test_a_netuid_that_does_not_exist_says_so(monkeypatch):
    """The chain returns nothing for a netuid that is not there. That is a fact
    about the network, and it should read as one rather than as an AttributeError
    about None."""
    import sys
    import types

    fake = types.ModuleType("bittensor")

    class Subnets:
        def metagraph(self, netuid):
            return None

    class Subtensor:
        def __init__(self, network="finney"):
            self.subnets = Subnets()

    fake.Subtensor = Subtensor
    monkeypatch.setitem(sys.modules, "bittensor", fake)

    with pytest.raises(R.RepoUnavailable) as exc:
        R.repo_url(9999)
    assert "does not exist on finney" in str(exc.value)
