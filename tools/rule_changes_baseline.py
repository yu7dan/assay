"""One-time (and on-demand) refresh of `adapters/registry.json`.

This is the only part of the rule-change log that touches the network. It is
never run by tests or CI; a person runs it, reviews the fetched sources against
the adapters, and commits the result.

    python tools/rule_changes_baseline.py --dry-run
    python tools/rule_changes_baseline.py --confirm-transcription

`--confirm-transcription` is a human assertion: "I compared each adapter with
the file just fetched, and the params still express that rule." Without it the
tool writes the source hashes/state but leaves `transcribed_from_source_sha256`
alone, so an unreviewed refresh cannot make an adapter comparable by accident.

The fetch order is: resolve the repository's HEAD commit first, then read every
file at that commit. Reading a moving branch and stamping a later commit would
pair bytes from one revision with the hash of another.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "adapters" / "registry.json"

sys.path.insert(0, str(ROOT / "tools"))
from rule_changes import classify_http  # noqa: E402

#: adapter id -> (repo, branch, archived, [(upstream path, label)])
SOURCES = {
    "subnet_template": (
        "RaoFoundation/bittensor-subnet-template", "master", True,
        [("template/validator/reward.py", "template/validator/reward.py")],
    ),
    "sn34_generator_pay": (
        "BitMind-AI/bitmind-subnet", "main", False,
        [("gas/evaluation/rewards.py", "gas/evaluation/rewards.py"),
         ("gas/koth_weights.py", "gas/koth_weights.py")],
    ),
    "sn22_paid_volume": (
        "desearch-ai/subnet-22", "main", False,
        [("neurons/validators/weights.py", "neurons/validators/weights.py"),
         ("neurons/validators/validator.py", "neurons/validators/validator.py"),
         ("neurons/validators/scoring.py", "neurons/validators/scoring.py")],
    ),
    "sn44_score_vision": (
        "Score-technologies/score-vision", "main", False,
        [("validator/evaluation/calculate_score.py", "validator/evaluation/calculate_score.py"),
         ("validator/evaluation/set_weights.py", "validator/evaluation/set_weights.py"),
         ("validator/config.py", "validator/config.py")],
    ),
}


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _get(repo: str, ref: str, path: str) -> tuple[int, bytes]:
    url = f"https://raw.githubusercontent.com/{repo}/{ref}/{path}"
    try:
        with urllib.request.urlopen(url, timeout=30) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, b""
    except Exception:  # noqa: BLE001 — a network failure is a state, not a crash
        return 0, b""


def _head(repo: str) -> str | None:
    try:
        out = subprocess.run(
            ["git", "-c", "http.version=HTTP/1.1", "ls-remote", f"https://github.com/{repo}", "HEAD"],
            capture_output=True, text=True, timeout=60,
        ).stdout
    except Exception:  # noqa: BLE001
        return None
    return out.split()[0] if out.split() else None


def combined(files: list[tuple[str, bytes]]) -> str:
    """Unambiguous by construction: length-prefix the label and the bytes.

    Plain `label + blob` concatenation lets two different file lists collide at
    the boundary; the length prefix makes each part self-delimiting.
    """
    digest = hashlib.sha256()
    for label, blob in files:
        encoded = label.encode()
        digest.update(len(encoded).to_bytes(8, "big"))
        digest.update(encoded)
        digest.update(len(blob).to_bytes(8, "big"))
        digest.update(blob)
    return digest.hexdigest()


def refresh(registry: dict, *, confirm: bool, dry_run: bool) -> dict:
    by_id = {adapter["id"]: adapter for adapter in registry["adapters"]}
    stamp = now_iso()
    for adapter_id, (repo, branch, archived, files) in SOURCES.items():
        adapter = by_id[adapter_id]
        source = adapter["source"]
        source["archived"] = archived
        # Resolve the revision first, then read every file at it.
        commit = _head(repo)
        if commit is None:
            # No commit means no reproducible baseline; fail closed rather than
            # write an "ok" row whose bytes came from a moving branch.
            source["state"] = "fetch_failed"
            source["checked_at"] = stamp
            print(f"{adapter_id}: HEAD unresolved; state=fetch_failed")
            continue
        ref = commit
        fetched: list[tuple[str, bytes]] = []
        failure_state: str | None = None
        statuses: list[int] = []
        for upstream, label in files:
            status, blob = _get(repo, ref, upstream)
            statuses.append(status)
            if status != 200:
                # A failed read cannot confirm the repository is still archived.
                failure_state = classify_http(status)
                break
            fetched.append((label, blob))
        source["checked_at"] = stamp
        if failure_state is not None:
            # Keep the last successful read: a failed refresh is not "unchanged".
            source["state"] = failure_state
            print(f"{adapter_id}: fetch failed {statuses}; state={failure_state}")
            continue
        digest = combined(fetched)
        source["sha256"] = digest
        source["commit"] = commit
        source["ref"] = branch
        source["state"] = "archived" if archived else "ok"
        source["last_success_at"] = stamp
        if confirm:
            adapter["transcribed_from_source_sha256"] = digest
            adapter["reviewed_at"] = stamp
        print(f"{adapter_id}: {digest} state={source['state']} commit={commit}")

    if dry_run:
        print("dry run: nothing written")
        return registry
    REGISTRY.write_text(json.dumps(registry, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {REGISTRY}")
    return registry


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--confirm-transcription", action="store_true")
    parser.add_argument("--registry", type=pathlib.Path, default=REGISTRY)
    args = parser.parse_args(argv)
    registry = json.loads(args.registry.read_text(encoding="utf-8"))
    refresh(registry, confirm=args.confirm_transcription, dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
