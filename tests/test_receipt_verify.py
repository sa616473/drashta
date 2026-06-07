"""Tests for server-side receipt verification."""

from drashta.hasher import hash_step_dict, merkle_root_from_hashes
from drashta.receipt_engine.verify import verify_receipt


def _make_step(tool, prev_hash=None, **kwargs):
    step = {
        "id": "abc12345",
        "tool": tool,
        "started_at": 1717000000.0,
        "inputs": kwargs.get("inputs", {}),
        "output": kwargs.get("output", {"hash": "deadbeef", "type": "dict"}),
        "duration_ms": 10,
        "prev_hash": prev_hash,
    }
    if "error" in kwargs:
        step["error"] = kwargs["error"]
        step.pop("output", None)
    step["hash"] = hash_step_dict(step)
    return step


def test_verify_receipt_valid_chain():
    s1 = _make_step("tool_a")
    s2 = _make_step("tool_b", prev_hash=s1["hash"])
    root = merkle_root_from_hashes([s1["hash"], s2["hash"]])
    receipt = {
        "run_id": "run12345678",
        "agent": "test-agent",
        "steps": [s1, s2],
        "merkle_root": root,
    }
    result = verify_receipt(receipt)
    assert result["chain_ok"] is True
    assert result["hashes_ok"] is True
    assert result["merkle_ok"] is True
    assert result["overall"] is True


def test_verify_receipt_detects_tampered_hash():
    step = _make_step("tool_a")
    step["tool"] = "tampered"
    receipt = {"steps": [step], "merkle_root": step["hash"]}
    result = verify_receipt(receipt)
    assert result["hashes_ok"] is False
    assert result["overall"] is False
