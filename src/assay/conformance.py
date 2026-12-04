"""btauth/1 conformance — the only part of this tool with an objective oracle.

The v11 docs publish golden test vectors with a pinned ed25519 signature. That
means correctness here is not a matter of opinion: the bytes either match or
they don't. Everything in this module is derived from those published vectors.

Reference: https://www.bittensor.com/docs/guides/signed-requests
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

PROTOCOL = "btauth/1"

# --- published golden vectors ------------------------------------------------
ALICE_SR = "5GrwvaEF5zXb26Fz9rcQpDWS57CtERHpNehXCPcNoHGKutQY"
ALICE_ED = "5FA9nQDVg267DEd8m1ZypXLBnvN7SFxYwV7ndqSYGiN9TTpu"
BOB_SR = "5FHneW46xGXgs5mUiveU4sbTyGBzmstUspZC92UhjJM694ty"
GOLDEN_NONCE = 1_752_076_800_000_000_000
GOLDEN_BODY = b'{"prompt": "hello"}'
GOLDEN_PATH = "/generate?stream=false"
GOLDEN_METHOD = "POST"
GOLDEN_BODY_SHA256 = "341c57448e531310fbbe83f44cea2a5e838bd9e8a6b82b269f01d0dbbc23c3cc"
GOLDEN_ED_SIGNATURE = (
    "1a6b631988bf1f7ea093ab9d5acf61f05c316d0b0e428b24b487b75a5f6ee0e1a56a26918fdf871b6c"
    "f09437e6588023a4ce423cf622621b2a7feee17612f704"
)

HEADERS = {
    "version": "X-Bittensor-Version",
    "crypto": "X-Bittensor-Crypto",
    "hotkey": "X-Bittensor-Hotkey",
    "nonce": "X-Bittensor-Nonce",
    "signature": "X-Bittensor-Signature",
    "receiver": "X-Bittensor-Receiver",
}


@dataclass(frozen=True, slots=True)
class Check:
    name: str
    status: str          # PASS / FAIL / SKIP
    detail: str = ""


def build_payload(
    *,
    scheme: str,
    method: str,
    path: str,
    body: bytes,
    nonce_ns: int,
    sender_ss58: str,
    receiver_ss58: str | None,
) -> bytes:
    """Construct the exact btauth/1 payload.

    Rules from the spec: sha256 of the raw body, lowercase hex, uppercase
    method, no trailing newline, nanosecond nonce as a plain decimal string.
    """
    digest = hashlib.sha256(body).hexdigest()
    parts = [
        PROTOCOL,
        scheme,
        method.upper(),
        path,
        digest,
        str(nonce_ns),
        sender_ss58,
        receiver_ss58 or "",
    ]
    return "\n".join(parts).encode()


def golden_payload(scheme: str = "ed25519", sender: str = ALICE_ED) -> bytes:
    return build_payload(
        scheme=scheme,
        method=GOLDEN_METHOD,
        path=GOLDEN_PATH,
        body=GOLDEN_BODY,
        nonce_ns=GOLDEN_NONCE,
        sender_ss58=sender,
        receiver_ss58=BOB_SR,
    )


# --- checks ------------------------------------------------------------------


def check_body_hash() -> Check:
    got = hashlib.sha256(GOLDEN_BODY).hexdigest()
    if got == GOLDEN_BODY_SHA256:
        return Check("body sha256", "PASS", got[:16] + "…")
    return Check("body sha256", "FAIL", f"got {got} want {GOLDEN_BODY_SHA256}")


def check_payload_layout() -> Check:
    expected = (
        f"{PROTOCOL}\ned25519\nPOST\n{GOLDEN_PATH}\n{GOLDEN_BODY_SHA256}\n"
        f"{GOLDEN_NONCE}\n{ALICE_ED}\n{BOB_SR}"
    ).encode()
    got = golden_payload()
    if got == expected:
        return Check("payload layout", "PASS", f"{len(got)} bytes, no trailing newline")
    return Check("payload layout", "FAIL", repr(got[:120]))


def check_ed25519_signature() -> Check:
    """Deterministic, so the bytes are pinned by the docs. This is the hard check."""
    try:
        import bittensor.sp_core as sp
    except Exception as exc:  # pragma: no cover - depends on optional dep
        return Check("ed25519 golden signature", "SKIP", f"bittensor not installed ({exc})")

    try:
        kp = sp.Keypair.create_from_uri("//Alice", crypto_type=sp.CRYPTO_ED25519)
    except Exception as exc:  # pragma: no cover
        return Check("ed25519 golden signature", "SKIP", f"cannot derive //Alice ({exc})")

    # `stubs` stands in for a missing bittensor so the rest of the tool can be
    # exercised offline; everything it returns is an `_Any` whose repr says so.
    # Without this branch the golden-vector check compares "<stub ...>" against
    # the published address and reports FAIL — an environment problem promoted to
    # a verdict, and it turned CI red on every commit that installed `. [dev]`
    # without the chain extra.
    if not isinstance(kp.ss58_address, str) or kp.ss58_address.startswith("<stub "):
        return Check(
            "ed25519 golden signature",
            "SKIP",
            "bittensor is stubbed in this environment — install the chain extra "
            "(`pip install assay-bittensor[chain]`) to verify against the vectors",
        )

    if kp.ss58_address != ALICE_ED:
        return Check(
            "ed25519 address derivation",
            "FAIL",
            f"got {kp.ss58_address} want {ALICE_ED}",
        )

    sig = kp.sign(golden_payload()).hex()
    if sig == GOLDEN_ED_SIGNATURE:
        return Check("ed25519 golden signature", "PASS", "byte-for-byte match")
    return Check(
        "ed25519 golden signature",
        "FAIL",
        f"got 0x{sig[:24]}… want 0x{GOLDEN_ED_SIGNATURE[:24]}…",
    )


def check_sr25519_roundtrip() -> Check:
    """sr25519 is randomised, so we verify a self-produced signature instead."""
    try:
        import bittensor.sp_core as sp
    except Exception as exc:  # pragma: no cover
        return Check("sr25519 roundtrip", "SKIP", f"bittensor not installed ({exc})")

    try:
        kp = sp.Keypair.create_from_uri("//Alice")
        payload = golden_payload(scheme="sr25519", sender=ALICE_SR)
        sig = kp.sign(payload)
        ok = sp.verify(payload, sig, ALICE_SR, sp.CRYPTO_SR25519)
    except Exception as exc:  # pragma: no cover
        return Check("sr25519 roundtrip", "FAIL", str(exc))

    # Same rule as the ed25519 check above: a stubbed backend cannot sign or
    # verify, and an environment that cannot verify is a SKIP, not a failure.
    if not isinstance(kp.ss58_address, str) or kp.ss58_address.startswith("<stub "):
        return Check(
            "sr25519 roundtrip",
            "SKIP",
            "bittensor is stubbed in this environment — install the chain extra "
            "(`pip install assay-bittensor[chain]`) to sign and verify",
        )

    if kp.ss58_address != ALICE_SR:
        return Check("sr25519 address derivation", "FAIL", f"got {kp.ss58_address}")
    if ok:
        return Check("sr25519 roundtrip", "PASS", "sign → verify")
    return Check("sr25519 roundtrip", "FAIL", "signature did not verify")


def check_rejects_tampering() -> Check:
    """A verifier that accepts a substituted body is worse than no verifier.

    The payload carries sha256(body), not the body, so the attack is: sign for
    body A, then present the signature alongside body B. The verifier must
    recompute the digest and fail.
    """
    try:
        import bittensor.sp_core as sp
    except Exception as exc:  # pragma: no cover
        return Check("tamper rejection", "SKIP", f"bittensor not installed ({exc})")

    kp = sp.Keypair.create_from_uri("//Alice", crypto_type=sp.CRYPTO_ED25519)
    signed_payload = golden_payload()
    sig = kp.sign(signed_payload)

    other_body = b'{"prompt": "HELLO"}'
    if hashlib.sha256(other_body).hexdigest() == GOLDEN_BODY_SHA256:  # pragma: no cover
        return Check("tamper rejection", "FAIL", "fixture bodies collide")
    payload_for_other_body = build_payload(
        scheme="ed25519",
        method=GOLDEN_METHOD,
        path=GOLDEN_PATH,
        body=other_body,
        nonce_ns=GOLDEN_NONCE,
        sender_ss58=ALICE_ED,
        receiver_ss58=BOB_SR,
    )

    if sp.verify(payload_for_other_body, sig, ALICE_ED, sp.CRYPTO_ED25519):
        return Check("tamper rejection", "FAIL", "signature validated a different body")
    return Check("tamper rejection", "PASS", "substituted body rejected")


def check_wrong_receiver() -> Check:
    """Receiver binding is what stops a signed request being replayed at
    a different miner."""
    try:
        import bittensor.sp_core as sp
    except Exception as exc:  # pragma: no cover
        return Check("receiver binding", "SKIP", f"bittensor not installed ({exc})")

    kp = sp.Keypair.create_from_uri("//Alice", crypto_type=sp.CRYPTO_ED25519)
    payload_for_bob = golden_payload()
    sig = kp.sign(payload_for_bob)

    other = "5GrwvaEF5zXb26Fz9rcQpDWS57CtERHpNehXCPcNoHGKutQY"
    payload_for_other = build_payload(
        scheme="ed25519",
        method=GOLDEN_METHOD,
        path=GOLDEN_PATH,
        body=GOLDEN_BODY,
        nonce_ns=GOLDEN_NONCE,
        sender_ss58=ALICE_ED,
        receiver_ss58=other,
    )
    if sp.verify(payload_for_other, sig, ALICE_ED, sp.CRYPTO_ED25519):
        return Check("receiver binding", "FAIL", "signature valid for the wrong receiver")
    return Check("receiver binding", "PASS", "receiver is part of the signed payload")


def run_conformance() -> list[Check]:
    return [
        check_body_hash(),
        check_payload_layout(),
        check_ed25519_signature(),
        check_sr25519_roundtrip(),
        check_rejects_tampering(),
        check_wrong_receiver(),
    ]


def render(checks: list[Check], *, color: bool = True) -> str:
    GREEN = "\033[32m"
    RED = "\033[31m"
    YELLOW = "\033[33m"
    DIM = "\033[2m"
    RESET = "\033[0m"

    def paint(t: str, c: str) -> str:
        return f"{c}{t}{RESET}" if color else t

    lines = ["", "  btauth/1 conformance  ·  golden vectors from docs.learnbittensor.org", "  " + "─" * 78]
    for c in checks:
        badge = {
            "PASS": paint("PASS", GREEN),
            "FAIL": paint("FAIL", RED),
            "SKIP": paint("SKIP", DIM),
        }[c.status]
        lines.append(f"  {badge}  {c.name:<28} {paint(c.detail, DIM)}")
    lines.append("  " + "─" * 78)
    bad = [c for c in checks if c.status == "FAIL"]
    skipped = [c for c in checks if c.status == "SKIP"]
    passed = [c for c in checks if c.status == "PASS"]

    if bad:
        lines.append(paint(f"  {len(bad)} check(s) failed", RED))
    if skipped:
        # Saying "all checks held" while most of them never ran is a false
        # claim. The signature checks are the substance of this module, so a
        # SKIP there is not a pass — it is no coverage at all.
        lines.append(
            paint(
                f"  {len(passed)} passed, {len(skipped)} skipped — "
                f"NOT verified",
                YELLOW,
            )
        )
        lines.append("")
        lines.append(
            paint(
                "  the skipped checks are the signature verifications; install the",
                DIM,
            )
        )
        lines.append(paint("  optional dependency to run them:", DIM))
        lines.append(paint("    pip install 'assay-bittensor[chain]'", DIM))
    elif not bad:
        lines.append(paint(f"  all {len(passed)} checks held", GREEN))
    lines.append("")
    return "\n".join(lines)
