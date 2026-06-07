"""Verify an ingested receipt JSON blob."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

try:
    from drashta.hasher import hash_step_dict, merkle_root_from_hashes
except ImportError:  # Lambda zip layout
    from hasher import hash_step_dict, merkle_root_from_hashes


def verify_receipt(receipt: dict, *, kms_client=None) -> dict:
    """
    Recompute hashes and optionally verify the KMS signature.

    Returns a verification summary suitable for API responses.
    """
    steps: List[dict] = receipt.get("steps") or []
    chain_ok = _verify_chain_links(steps)
    hashes_ok = _verify_step_hashes(steps)
    computed_root = merkle_root_from_hashes([s.get("hash") for s in steps if s.get("hash")])
    stored_root = receipt.get("merkle_root")
    merkle_ok = computed_root == stored_root if stored_root else computed_root is None

    signature_ok: Optional[bool] = None
    signature = receipt.get("kms_signature")
    kms_key_id = receipt.get("kms_key_id")
    if signature and kms_key_id and stored_root and kms_client is not None:
        signature_ok = _verify_kms_signature(
            kms_client, kms_key_id, stored_root, signature
        )
    elif signature and stored_root:
        signature_ok = None  # no client — skip

    overall = chain_ok and hashes_ok and merkle_ok
    if signature_ok is False:
        overall = False

    return {
        "chain_ok": chain_ok,
        "hashes_ok": hashes_ok,
        "merkle_ok": merkle_ok,
        "signature_ok": signature_ok,
        "overall": overall,
        "computed_merkle_root": computed_root,
    }


def _verify_chain_links(steps: List[dict]) -> bool:
    if not steps:
        return True
    if steps[0].get("prev_hash") is not None:
        return False
    for i in range(1, len(steps)):
        if steps[i].get("prev_hash") != steps[i - 1].get("hash"):
            return False
    return True


def _verify_step_hashes(steps: List[dict]) -> bool:
    for step in steps:
        expected = step.get("hash")
        if not expected:
            return False
        actual = hash_step_dict(step)
        if actual != expected:
            return False
    return True


def _verify_kms_signature(kms_client, key_id: str, merkle_root: str, signature_hex: str) -> bool:
    try:
        resp = kms_client.verify(
            KeyId=key_id,
            Message=merkle_root.encode(),
            MessageType="RAW",
            Signature=bytes.fromhex(signature_hex),
            SigningAlgorithm="RSASSA_PKCS1_V1_5_SHA_256",
        )
        return bool(resp.get("SignatureValid"))
    except Exception:
        return False
