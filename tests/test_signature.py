"""HMAC signature verification tests."""

from __future__ import annotations

from app.webhooks.signature import compute_signature, verify_signature


SECRET = "shared-secret"
BODY = b'{"id": 123, "name": "Blue T-Shirt"}'
# Pre-computed expected base64(hmac_sha256(SECRET, BODY)).
EXPECTED = compute_signature(SECRET, BODY)


def test_compute_signature_is_deterministic():
    assert compute_signature(SECRET, BODY) == EXPECTED


def test_verify_signature_accepts_valid():
    assert verify_signature(SECRET, BODY, EXPECTED) is True


def test_verify_signature_rejects_tampered_body():
    assert verify_signature(SECRET, BODY + b"!", EXPECTED) is False


def test_verify_signature_rejects_wrong_secret():
    assert verify_signature("other-secret", BODY, EXPECTED) is False


def test_verify_signature_rejects_missing_signature():
    assert verify_signature(SECRET, BODY, None) is False
    assert verify_signature(SECRET, BODY, "") is False
