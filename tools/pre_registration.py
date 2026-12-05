"""Pre-registered tests: claims committed before their outcome window closes.

This is not a forecast. A claim here is a statement about what this project will
measure, fixed in a file (with a hash and a commit) before the window closes, and
published with its result — including a miss and an `not_evaluable`.

The validator enforces the order that makes pre-registration mean anything:

* `registered_at <= window.from` (a claim registered mid-window is not
  pre-registered; the file does not allow that form);
* `evaluated_at >= window.to`;
* the attestation hash is computed over the claim without `revised` and without
  any self-hash; editing a field after registration breaks the hash;
* revisions are appended with date, reason and the old value;
* an adapter that is stale or unverified forces `not_evaluable`, not a hit.

`python tools/pre_registration.py --check` runs in CI.
"""

from __future__ import annotations

import argparse
import hashlib
import subprocess
import json
import pathlib
import re
import sys
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parents[1]
CLAIMS = ROOT / "prereg" / "claims.json"
ATTESTATIONS = ROOT / "prereg" / "attestations.json"
RESULTS = ROOT / "prereg" / "results.json"
REGISTRY = ROOT / "adapters" / "registry.json"

SCHEMA_VERSION = "prereg/1"
VERDICTS = ("met", "not_met", "not_evaluable")
BANNED = (
    "predict",
    "forecast",
    "alpha",
    "expected return",
    "price target",
    "signal",
    "edge",
    "we told you so",
    "proven",
    "validated",
    "accuracy",
)
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


class PreRegistrationError(ValueError):
    pass


def _parse(stamp: str, field: str) -> datetime:
    if not isinstance(stamp, str) or not _DATE.match(stamp):
        raise PreRegistrationError(f"{field} must be UTC ISO-8601 (got {stamp!r})")
    return datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def canonical(claim: dict) -> str:
    """The claim as registered: no `revised`, no hash of itself."""
    body = {key: value for key, value in claim.items() if key not in ("revised", "registration_sha256")}
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def attestation(claim: dict) -> str:
    return hashlib.sha256(canonical(claim).encode("utf-8")).hexdigest()


def _banned_in(text: str, where: str) -> None:
    lowered = text.lower()
    for word in BANNED:
        if word in lowered:
            raise PreRegistrationError(f"banned word {word!r} in {where}")


def _check_source(claim: dict) -> None:
    source = claim.get("source") or {}
    kind = source.get("kind")
    if kind == "dataset":
        files = source.get("files") or []
        if len(files) < 1:
            raise PreRegistrationError(f"{claim['id']}: dataset source has no files")
        for item in files:
            path = ROOT / item["path"]
            if not path.is_file():
                raise PreRegistrationError(f"{claim['id']}: {item['path']} does not exist")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest != item.get("sha256"):
                raise PreRegistrationError(f"{claim['id']}: {item['path']} sha256 does not match")
    elif kind == "rule_changes":
        for key in ("registry", "jsonl"):
            if not (ROOT / source.get(key, "")).is_file():
                raise PreRegistrationError(f"{claim['id']}: source.{key} is missing")
        registry = json.loads((ROOT / source["registry"]).read_text(encoding="utf-8"))
        by_id = {adapter["id"]: adapter for adapter in registry["adapters"]}
        for bound in source.get("adapters") or []:
            actual = by_id.get(bound.get("id"))
            if actual is None:
                raise PreRegistrationError(f"{claim['id']}: unknown adapter {bound.get('id')!r}")
            if bound.get("adapter_sha256") != actual.get("adapter_sha256"):
                raise PreRegistrationError(f"{claim['id']}: {bound['id']} adapter_sha256 does not match")
            if bound.get("source_commit") != actual["source"]["commit"]:
                raise PreRegistrationError(f"{claim['id']}: {bound['id']} source_commit does not match")
    else:
        raise PreRegistrationError(f"{claim['id']}: source.kind must be dataset or rule_changes")


def validate_claims(doc: dict, *, root: pathlib.Path = ROOT) -> None:
    if doc.get("schema_version") != SCHEMA_VERSION:
        raise PreRegistrationError("wrong schema_version")
    for key in ("title", "disclaimer", "claims"):
        if key not in doc:
            raise PreRegistrationError(f"claims file is missing {key}")
    # The disclaimer must use the words it disclaims ("not a forecast"); scan
    # the claims, not the sentence that denies them.
    if "not a forecast" not in doc["disclaimer"].lower() and "not a prediction" not in doc["disclaimer"].lower():
        raise PreRegistrationError("the disclaimer must say this is not a forecast")
    seen: set[str] = set()
    for claim in doc["claims"]:
        for key in ("id", "registered_at", "claim", "metric", "threshold", "window",
                    "population", "derivation", "source", "decision_rule", "owner", "revised"):
            if key not in claim:
                raise PreRegistrationError(f"{claim.get('id')!r}: missing {key}")
        if claim["id"] in seen:
            raise PreRegistrationError(f"duplicate claim id {claim['id']!r}")
        seen.add(claim["id"])
        registered = _parse(claim["registered_at"], "registered_at")
        start = _parse(claim["window"]["from"], "window.from")
        end = _parse(claim["window"]["to"], "window.to")
        if not start <= end:
            raise PreRegistrationError(f"{claim['id']}: window.from is after window.to")
        if registered > start:
            raise PreRegistrationError(
                f"{claim['id']}: registered_at is after window.from; that is not a pre-registration"
            )
        for key in ("met", "not_met", "not_evaluable"):
            if not claim["decision_rule"].get(key):
                raise PreRegistrationError(f"{claim['id']}: decision_rule.{key} is empty")
        for key in ("claim", "metric", "population", "derivation"):
            _banned_in(str(claim[key]), f"{claim['id']}.{key}")
        _banned_in(json.dumps(claim["decision_rule"], ensure_ascii=False), f"{claim['id']}.decision_rule")
        for revision in claim["revised"]:
            for key in ("at", "reason", "old"):
                if key not in revision:
                    raise PreRegistrationError(f"{claim['id']}: revision is missing {key}")
            _parse(revision["at"], "revision.at")
        _check_source(claim)


def _commit_contains(commit: str, path: str = "prereg/claims.json") -> bool:
    try:
        done = subprocess.run(
            ["git", "cat-file", "-e", f"{commit}:{path}"],
            cwd=ROOT, capture_output=True, text=True, timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return done.returncode == 0


def validate_attestations(doc: dict, attestations: dict) -> None:
    mapping = attestations.get("attestations") or {}
    for claim in doc["claims"]:
        entry = mapping.get(claim["id"])
        if entry is None:
            raise PreRegistrationError(f"{claim['id']}: no attestation")
        if entry.get("registration_sha256") != attestation(claim):
            raise PreRegistrationError(
                f"{claim['id']}: registration_sha256 does not match the claim; a field moved after registration"
            )
        if entry.get("registered_at") != claim["registered_at"]:
            raise PreRegistrationError(f"{claim['id']}: attestation registered_at differs")
        commit = entry.get("registration_commit")
        if not commit:
            raise PreRegistrationError(f"{claim['id']}: attestation has no registration_commit")
        if not _commit_contains(commit):
            raise PreRegistrationError(
                f"{claim['id']}: registration_commit {commit[:12]}… does not contain prereg/claims.json"
            )


def validate_results(doc: dict, claims: dict, *, registry: dict | None = None) -> None:
    if doc.get("schema_version") != SCHEMA_VERSION:
        raise PreRegistrationError("wrong results schema_version")
    by_id = {claim["id"]: claim for claim in claims["claims"]}
    seen: set[str] = set()
    for result in doc.get("results", []):
        claim = by_id.get(result.get("id"))
        if claim is None:
            raise PreRegistrationError(f"result for unknown claim {result.get('id')!r}")
        if result["id"] in seen:
            raise PreRegistrationError(f"{result['id']}: a second result; append a `revised` result instead")
        seen.add(result["id"])
        if result.get("verdict") not in VERDICTS:
            raise PreRegistrationError(f"{result['id']}: verdict must be one of {VERDICTS}")
        registered = _parse(claim["registered_at"], "registered_at")
        end = _parse(claim["window"]["to"], "window.to")
        evaluated = _parse(result.get("evaluated_at", ""), "evaluated_at")
        if evaluated < end or evaluated < registered:
            raise PreRegistrationError(f"{result['id']}: evaluated before the window closed")
        if not result.get("reason"):
            raise PreRegistrationError(f"{result['id']}: result has no reason")
        if not result.get("data"):
            raise PreRegistrationError(f"{result['id']}: result has no data link")
        if claim["source"]["kind"] == "rule_changes" and registry is not None:
            by_adapter = {a["id"]: a for a in registry["adapters"]}
            for bound in claim["source"].get("adapters") or []:
                actual = by_adapter.get(bound["id"])
                if actual is None:
                    continue
                moved = (
                    actual.get("adapter_sha256") != bound.get("adapter_sha256")
                    or actual["source"].get("commit") != bound.get("source_commit")
                )
                if moved and result["verdict"] != "not_evaluable":
                    raise PreRegistrationError(
                        f"{result['id']}: adapter {bound['id']} moved; verdict must be not_evaluable"
                    )
        for key in ("reason",):
            _banned_in(str(result.get(key, "")), f"{result['id']}.{key}")


def check(*, claims: pathlib.Path = CLAIMS, attestations: pathlib.Path = ATTESTATIONS,
          results: pathlib.Path = RESULTS) -> int:
    doc = json.loads(claims.read_text(encoding="utf-8"))
    validate_claims(doc)
    validate_attestations(doc, json.loads(attestations.read_text(encoding="utf-8")))
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    validate_results(json.loads(results.read_text(encoding="utf-8")), doc, registry=registry)
    print(
        f"pre-registration: {len(doc['claims'])} claims, "
        f"{len(json.loads(results.read_text(encoding='utf-8'))['results'])} results; "
        "attestations match"
    )
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    if args.check:
        return check()
    print("usage: python tools/pre_registration.py --check", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
