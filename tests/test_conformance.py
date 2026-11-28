"""btauth/1 conformance tests.

These are the only tests in the repo with an external oracle: the v11 docs pin
an ed25519 signature, so a passing test means the bytes are right, not that we
agree with ourselves.
"""

from __future__ import annotations

import pytest

from assay import conformance as c


def test_body_hash_matches_published_vector():
    check = c.check_body_hash()
    assert check.status == "PASS", check.detail


def test_payload_layout_has_no_trailing_newline():
    payload = c.golden_payload()
    assert not payload.endswith(b"\n")
    check = c.check_payload_layout()
    assert check.status == "PASS", check.detail


def test_payload_field_order_and_encoding():
    lines = c.golden_payload().decode().split("\n")
    assert lines[0] == "btauth/1"
    assert lines[1] == "ed25519"
    assert lines[2] == "POST"           # method is uppercased
    assert lines[3] == c.GOLDEN_PATH
    assert lines[4] == c.GOLDEN_BODY_SHA256   # lowercase hex
    assert lines[5] == str(c.GOLDEN_NONCE)   # plain decimal, string-safe for JS
    assert lines[6] == c.ALICE_ED
    assert lines[7] == c.BOB_SR
    assert len(lines) == 8


def test_nonce_is_too_large_for_js_number():
    """The documented JS footgun: this value must never be parsed as a float."""
    assert c.GOLDEN_NONCE > 2**53


def test_ed25519_golden_signature_is_byte_exact():
    check = c.check_ed25519_signature()
    if check.status == "SKIP":
        pytest.skip(check.detail)
    assert check.status == "PASS", check.detail


def test_sr25519_roundtrip():
    check = c.check_sr25519_roundtrip()
    if check.status == "SKIP":
        pytest.skip(check.detail)
    assert check.status == "PASS", check.detail


def test_rejects_substituted_body():
    check = c.check_rejects_tampering()
    if check.status == "SKIP":
        pytest.skip(check.detail)
    assert check.status == "PASS", check.detail


def test_rejects_wrong_receiver():
    check = c.check_wrong_receiver()
    if check.status == "SKIP":
        pytest.skip(check.detail)
    assert check.status == "PASS", check.detail


def test_none_receiver_is_empty_string():
    payload = c.build_payload(
        scheme="ed25519",
        method="GET",
        path="/",
        body=b"",
        nonce_ns=1,
        sender_ss58=c.ALICE_ED,
        receiver_ss58=None,
    )
    assert payload.decode().endswith(f"{c.ALICE_ED}\n")
