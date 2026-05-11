# hasher.py — makes each step tamper-evident

import hashlib, json

def hash_step(step) -> str:
    """Hash this step including the previous step's hash.
    Changing any field — even a timestamp — produces a completely different hash.
    Changing any step breaks all subsequent hashes."""
    payload = {
        "id":         step.id,
        "tool":       step.tool,
        "inputs":     step.inputs,
        "output":     step.output,
        "error":      step.error,
        "started_at": step.started_at,
        "duration_ms": step.duration_ms,
        "prev_hash":  step.prev_hash,   # ← the chain link
    }
    canonical = json.dumps(payload, sort_keys=True, default=str).encode()
    return hashlib.sha256(canonical).hexdigest()


def merkle_root(steps: list) -> str:
    """Compute a single root hash across all steps.
    This is what goes on the receipt — one hash that represents the entire run."""
    hashes = [s.hash for s in steps]
    while len(hashes) > 1:
        if len(hashes) % 2 != 0:
            hashes.append(hashes[-1])   # duplicate last if odd
        hashes = [
            hashlib.sha256((hashes[i] + hashes[i+1]).encode()).hexdigest()
            for i in range(0, len(hashes), 2)
        ]
    return hashes[0]