"""Publish the pre-registration: the claims, their attestation, and their state.

`docs/prereg/` is the source. This writes `site/lib/prereg.json` for the
Pre-registered tests page, with one line per claim:

* `open` while the result window has not closed;
* `met`, `not_met` or `not_evaluable` after evaluation.

The page shows every claim, including a miss; this file therefore carries the
decision rule and the attestation, not just a headline. `--check` derives from
the committed files and never fetches; with no site clone it says so and exits 0.
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import pre_registration as P  # noqa: E402

CLAIMS = ROOT / "prereg" / "claims.json"
ATTESTATIONS = ROOT / "prereg" / "attestations.json"
RESULTS = ROOT / "prereg" / "results.json"
REGISTRY = ROOT / "adapters" / "registry.json"
SITE = ROOT.parent / "site" / "lib" / "prereg.json"


def site_path() -> pathlib.Path | None:
    override = os.environ.get("ASSAY_PREREG_JSON")
    if override:
        path = pathlib.Path(override)
        if not path.parent.is_dir():
            raise FileNotFoundError(f"ASSAY_PREREG_JSON points into a missing directory: {path.parent}")
        return path
    for name in ("site", "assay-site"):
        candidate = ROOT.parent / name / "lib" / "prereg.json"
        if candidate.parent.is_dir():
            return candidate
    return None


def build() -> dict:
    claims = json.loads(CLAIMS.read_text(encoding="utf-8"))
    attestations = json.loads(ATTESTATIONS.read_text(encoding="utf-8"))
    results = json.loads(RESULTS.read_text(encoding="utf-8"))
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    P.validate_claims(claims)
    P.validate_attestations(claims, attestations)
    P.validate_results(results, claims, registry=registry)

    by_result = {result["id"]: result for result in results.get("results", [])}
    out_claims = []
    counts = {"total": len(claims["claims"]), "met": 0, "not_met": 0,
              "not_evaluable": 0, "open": 0}
    for claim in claims["claims"]:
        result = by_result.get(claim["id"])
        status = result["verdict"] if result else "open"
        counts[status] += 1
        out_claims.append({
            **claim,
            "status": status,
            "result": result,
            "attestation": attestations["attestations"][claim["id"]],
        })
    return {
        "schema_version": claims["schema_version"],
        "title": claims["title"],
        "scope": claims["scope"],
        "disclaimer": claims["disclaimer"],
        "counts": counts,
        "claims": out_claims,
        "results": results.get("results", []),
    }


def render() -> str:
    return json.dumps(build(), indent=2, ensure_ascii=False) + "\n"


def check(*, site: pathlib.Path | None = None) -> int:
    text = render()
    target = site if site is not None else site_path()
    if target is None:
        print("skipped: site not cloned at ../site or ../assay-site")
        return 0
    if not target.exists():
        print(f"{target} is missing — run `make prereg-site`", file=sys.stderr)
        return 1
    if target.read_text(encoding="utf-8") != text:
        print(f"{target} is stale — run `make prereg-site`", file=sys.stderr)
        return 1
    print("pre-registration page payload matches the committed claims")
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    if args.check:
        return check()
    target = site_path()
    if target is None:
        print("no site clone; nothing written (the claims are in prereg/)")
        return 0
    target.write_text(render(), encoding="utf-8")
    print(f"wrote {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
