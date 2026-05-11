# receipt.py — seals a run and produces the audit artifact
# This is the document that gets handed to a regulator, lawyer, or compliance team.

import time
from .hasher import merkle_root


def build_receipt(run) -> dict:
    """
    Take a sealed Run and produce a tamper-evident receipt.

    The receipt is the single artifact that proves what the agent did.
    It contains every step in order, the merkle root across all steps,
    and enough metadata to verify the chain independently.
    """
    steps_payload = [_serialize_step(s) for s in run.steps]
    root = merkle_root(run.steps) if run.steps else None

    return {
        "version":     "1.0",
        "run_id":      run.id,
        "agent":       run.agent,
        "started_at":  run.started_at,
        "sealed_at":   time.time(),
        "step_count":  len(run.steps),
        "steps":       steps_payload,
        "merkle_root": root,
        "verified":    _verify_chain(run.steps),
    }


def _serialize_step(step) -> dict:
    """Render a step as a clean dict for the receipt — no None values."""
    return {k: v for k, v in step.__dict__.items() if v is not None}


def _verify_chain(steps) -> bool:
    """
    Walk the chain and confirm every prev_hash pointer is correct.
    Returns True if the chain is intact, False if anything is broken.

    This is what a receipt verifier calls — the same check a regulator
    would run to confirm the record hasn't been tampered with.
    """
    if not steps:
        return True

    # first step must have no prev_hash
    if steps[0].prev_hash is not None:
        return False

    for i in range(1, len(steps)):
        if steps[i].prev_hash != steps[i - 1].hash:
            return False

    return True