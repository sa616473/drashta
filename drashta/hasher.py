# hasher.py — makes each step tamper-evident

import hashlib, json
from typing import List, Optional

def hash_step(step) -> str:
    """Hash this step including the previous step's hash.
    Changing any field — even a timestamp — produces a completely different hash.
    Changing any step breaks all subsequent hashes."""
    return hash_step_dict({
        "id": step.id,
        "tool": step.tool,
        "inputs": step.inputs,
        "output": step.output,
        "error": step.error,
        "started_at": step.started_at,
        "duration_ms": step.duration_ms,
        "prev_hash": step.prev_hash,
    })


def hash_step_dict(step: dict) -> str:
    """Hash a step dict (ingest / receipt JSON shape)."""
    payload = {
        "id": step.get("id"),
        "tool": step.get("tool"),
        "inputs": step.get("inputs"),
        "output": step.get("output"),
        "error": step.get("error"),
        "started_at": step.get("started_at"),
        "duration_ms": step.get("duration_ms"),
        "prev_hash": step.get("prev_hash"),
    }
    canonical = json.dumps(payload, sort_keys=True, default=str).encode()
    return hashlib.sha256(canonical).hexdigest()


def merkle_root(steps: list) -> str:
    """Compute a single root hash across all steps.
    This is what goes on the receipt — one hash that represents the entire run."""
    return merkle_root_from_hashes([s.hash for s in steps])


def merkle_root_from_hashes(hashes: List[str]) -> Optional[str]:
    """Merkle root from a list of hex digests (empty → None)."""
    hashes = [h for h in hashes if h]
    if not hashes:
        return None
    while len(hashes) > 1:
        if len(hashes) % 2 != 0:
            hashes.append(hashes[-1])
        hashes = [
            hashlib.sha256((hashes[i] + hashes[i + 1]).encode()).hexdigest()
            for i in range(0, len(hashes), 2)
        ]
    return hashes[0]