"""Reconcile the registry's source repo with the chain's own `github_repo`.

A finding names the repository the rule was transcribed from. The chain names a
repository too, in `data/health-*.json`. When the two disagree, the page may be
describing a repository the subnet no longer points at — which is exactly what
happened to SN34 (BitMind → Yugos).

Drift is not automatically an error to hide: a repository can be renamed, and
the rule can be byte-identical under the new name. So the registry may carry a
`provenance` block (`status: renamed|drifted`, `chain_repo`, `detail`); a
documented drift passes with a printed note, an undocumented one exits non-zero.

    python tools/provenance_check.py --check
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "adapters" / "registry.json"
HEALTH_GLOB = "data/health-*.json"
KNOWN = ("renamed", "drifted")


def repo_of(url: str | None) -> str:
    """`owner/name` from a GitHub URL or a bare `owner/name`."""
    if not url:
        return ""
    value = re.sub(r"^(?:https?://|ssh://)", "", url.strip())
    value = re.sub(r"^git@([^:]+):", r"\1/", value)
    value = re.sub(r"\.git$", "", value)
    value = re.sub(r"^github\.com/", "", value)
    return "/".join(value.strip("/").split("/")[:2]).lower()


def newest_health() -> pathlib.Path | None:
    files = sorted((ROOT / "data").glob("health-*.json"))
    return files[-1] if files else None


def load_health(path: pathlib.Path | None = None) -> dict[int, dict]:
    path = path or newest_health()
    if path is None:
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    rows = payload.get("subnets") if isinstance(payload, dict) else payload
    return {int(row["netuid"]): row for row in rows or [] if "netuid" in row}


def reconcile(registry: dict, health: dict[int, dict]) -> tuple[list[dict], list[dict]]:
    documented: list[dict] = []
    undocumented: list[dict] = []
    for adapter in registry.get("adapters", []):
        netuid = adapter.get("netuid")
        if netuid is None:
            continue
        row = health.get(int(netuid))
        if row is None:
            undocumented.append({"id": adapter["id"], "netuid": netuid, "reason": "no health row"})
            continue
        chain = repo_of(row.get("github_repo"))
        source = repo_of((adapter.get("source") or {}).get("repo"))
        if not chain:
            undocumented.append({"id": adapter["id"], "netuid": netuid, "reason": "health row has no github_repo"})
            continue
        if source == chain:
            continue
        prov = adapter.get("provenance") or {}
        if (prov.get("status") in KNOWN
                and repo_of(prov.get("chain_repo")) == chain
                and repo_of(prov.get("former_repo")) == source):
            documented.append({
                "id": adapter["id"], "netuid": netuid,
                "status": prov["status"], "source": source, "chain": chain,
                "detail": prov.get("detail", ""),
            })
        else:
            undocumented.append({
                "id": adapter["id"], "netuid": netuid,
                "source": source, "chain": chain,
                "reason": "undocumented drift",
            })
    return documented, undocumented


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="non-zero on undocumented drift")
    parser.add_argument("--registry", type=pathlib.Path, default=REGISTRY)
    args = parser.parse_args(argv)
    registry = json.loads(args.registry.read_text(encoding="utf-8"))
    health = load_health()
    documented, undocumented = reconcile(registry, health)
    for item in documented:
        print(f"documented {item['status']}: {item['id']} (SN{item['netuid']}) "
              f"{item['source']} → {item['chain']}")
    for item in undocumented:
        print(f"DRIFT: {item['id']} (SN{item['netuid']}) "
              f"{item.get('source', '—')} vs {item.get('chain', '—')} — {item['reason']}",
              file=sys.stderr)
    if undocumented:
        return 1
    print(f"provenance: {len(documented)} documented drift(s), 0 undocumented")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
