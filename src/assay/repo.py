"""Find a subnet's repository, from the one source that cannot be wrong about it.

`assay scan` and `assay history` say which netuid looks wrong. `assay check`
needs source code for that netuid. Between the two there was a manual step —
search the web, guess the org, clone the wrong fork — and a guessed repository
produces a verdict about somebody else's code, which is worse than no verdict.

A subnet that wants to be found publishes its URL on chain, in
``SubtensorModule.SubnetIdentitiesV2``: ``github_repo``, ``subnet_url``,
``subnet_name``. That is the subnet's own claim, signed by its owner's coldkey,
and it is the only source this module will accept. Not a search engine, not a
registry someone else maintains.

WHAT THIS REFUSES TO DO
-----------------------

Resolve a repository that the subnet did not publish. An identity row with no
``github_repo`` is a refusal with a reason, not an invitation to guess from a
subnet name: `danilabs` scores well against a search, and a wrong repository
would produce a confident verdict on code that is not the mechanism.
"""

from __future__ import annotations

import re
import shutil
import tarfile
import tempfile
from pathlib import Path

#: Where a resolved repository is unpacked, so a second `check` does not refetch.
DEFAULT_REPO_CACHE = Path.home() / ".cache" / "assay" / "repos"

#: Only GitHub, because the fetch below is a GitHub tarball URL. Anything else
#: resolves but cannot be fetched, and saying so is better than a git clone that
#: pretends to be the same thing.
_GITHUB_RE = re.compile(
    r"^https?://(?:www\.)?github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?$"
)


class RepoUnavailable(Exception):
    """No repository could be established from the chain, and the reason is the result."""


def parse_github(url: str) -> tuple[str, str]:
    """``(owner, name)`` from a GitHub URL, or RepoUnavailable with the reason."""
    if not isinstance(url, str) or not url.strip():
        raise RepoUnavailable("the subnet publishes no repository URL")
    m = _GITHUB_RE.match(url.strip())
    if not m:
        raise RepoUnavailable(
            f"the published URL is not a GitHub repository: {url.strip()} — "
            "this tool fetches GitHub tarballs only, so it says so rather than cloning something else"
        )
    return m.group(1), m.group(2)


def identity(netuid: int, *, network: str = "finney") -> dict[str, str]:
    """The subnet's on-chain identity row, as a plain dict.

    Read, never interpreted. Every value is whatever the subnet published.
    """
    try:
        import bittensor as bt
    except Exception as exc:  # pragma: no cover - optional dependency
        raise RepoUnavailable(f"bittensor is not installed ({exc})") from exc

    try:
        sub = bt.Subtensor(network=network)
        mg = sub.subnets.metagraph(netuid=netuid)
    except Exception as exc:
        raise RepoUnavailable(
            f"could not read identity for netuid {netuid}: {type(exc).__name__}: {exc}"
        ) from exc

    if mg is None:
        # The chain returns nothing for a netuid that does not exist. That is a
        # fact about the network, and it reads better than an AttributeError.
        raise RepoUnavailable(f"netuid {netuid} does not exist on {network}")

    raw = getattr(mg, "identity", None)

    if not isinstance(raw, dict) or not raw:
        raise RepoUnavailable(
            f"netuid {netuid} has not published an on-chain identity, so its "
            "repository cannot be established from the chain"
        )
    return {str(k): str(v) for k, v in raw.items() if v}


def repo_url(netuid: int, *, network: str = "finney") -> tuple[str, str]:
    """``(url, subnet_name)`` from the chain identity. Raises RepoUnavailable."""
    ident = identity(netuid, network=network)
    if not ident:
        raise RepoUnavailable(
            f"netuid {netuid} has not published an on-chain identity, so its "
            "repository cannot be established from the chain"
        )
    url = ident.get("github_repo", "")
    if not url:
        raise RepoUnavailable(
            f"netuid {netuid} publishes an identity but no github_repo field — "
            "the chain is the only source this tool accepts, so it stops here"
        )
    parse_github(url)  # validate before returning: a bad URL is a refusal, not a late failure
    return url, ident.get("subnet_name", "")


def _safe_extract(archive: tarfile.TarFile, dest: Path) -> None:
    """Extract, refusing absolute paths and `..`.

    A tarball from a third party is untrusted input. `extractall` writes wherever
    a member says, including outside `dest`.
    """
    dest = dest.resolve()
    for member in archive.getmembers():
        target = (dest / member.name).resolve()
        if not str(target).startswith(str(dest) + "/") and target != dest:
            raise RepoUnavailable(f"refusing an archive member outside the target: {member.name}")
        if member.issym() or member.islnk():
            raise RepoUnavailable(f"refusing a link in the archive: {member.name}")
    try:
        archive.extractall(dest, filter="data")  # py3.12+: reject devices, absolute paths, odd metadata
    except TypeError:  # pragma: no cover - older Python
        archive.extractall(dest)


def fetch(url: str, *, cache: Path | None = None, timeout: float = 180.0) -> Path:
    """Download and unpack a GitHub repository, returning the directory to check.

    A tarball over HTTPS, not `git clone`: the network this runs on stalls on git
    protocol far more often than on a single GET, and a partial clone is a
    confusing failure while a failed GET is a clear one.
    """
    owner, name = parse_github(url)
    cache = cache or DEFAULT_REPO_CACHE
    dest = cache / f"{owner}-{name}"
    if dest.is_dir() and any(dest.iterdir()):
        return dest

    import urllib.error
    import urllib.request

    cache.mkdir(parents=True, exist_ok=True)
    archive_path: Path | None = None
    problems: list[str] = []
    for branch in ("main", "master"):
        tarball = f"https://codeload.github.com/{owner}/{name}/tar.gz/refs/heads/{branch}"
        try:
            with urllib.request.urlopen(tarball, timeout=timeout) as response:
                payload = response.read()
        except urllib.error.HTTPError as exc:
            problems.append(f"{branch}: HTTP {exc.code}")
            continue
        except Exception as exc:
            problems.append(f"{branch}: {type(exc).__name__}: {exc}")
            continue
        staging = Path(tempfile.mkdtemp(prefix=f"assay-{name}-", dir=cache))
        archive_path = staging / "repo.tar.gz"
        archive_path.write_bytes(payload)
        try:
            with tarfile.open(archive_path, "r:gz") as archive:
                _safe_extract(archive, staging)
        except RepoUnavailable:
            shutil.rmtree(staging, ignore_errors=True)
            raise
        except Exception as exc:
            shutil.rmtree(staging, ignore_errors=True)
            raise RepoUnavailable(f"could not unpack {url}: {type(exc).__name__}: {exc}") from exc

        roots = [p for p in staging.iterdir() if p.is_dir() and not p.name.startswith("assay-")]
        if len(roots) != 1:
            shutil.rmtree(staging, ignore_errors=True)
            raise RepoUnavailable(f"{url} did not unpack to a single directory")
        if dest.exists():
            shutil.rmtree(dest, ignore_errors=True)
        shutil.move(str(roots[0]), str(dest))
        shutil.rmtree(staging, ignore_errors=True)
        return dest

    raise RepoUnavailable(
        f"could not download {url} ({'; '.join(problems) or 'no branch tried'}). "
        "A repository that will not download is a refusal, not a finding about the subnet"
    )
