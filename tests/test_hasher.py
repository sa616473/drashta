"""
test_hasher.py — 6 tests for the hash chain and merkle root.

What we're proving:
  - Each step links to the previous
  - Mutating any step breaks all downstream hashes
  - The hash function is deterministic
  - The merkle root faithfully represents the entire run
"""

import pytest
from .conftest import make_step


# ---------------------------------------------------------------------------
# P1 — chain structure
# ---------------------------------------------------------------------------

def test_first_step_has_no_prev_hash(fake_run):
    step = make_step(fake_run)

    assert step.prev_hash is None, (
        "The first step has no predecessor. "
        "None is the correct sentinel — not an empty string."
    )


def test_second_step_links_to_first(fake_run):
    step1 = make_step(fake_run, tool="ehr.get_patient")
    step2 = make_step(fake_run, tool="llm.decide")

    assert step2.prev_hash == step1.hash, (
        "step2.prev_hash must equal step1.hash — this is the chain link"
    )


def test_chain_links_across_three_steps(fake_run):
    step1 = make_step(fake_run, tool="read")
    step2 = make_step(fake_run, tool="decide")
    step3 = make_step(fake_run, tool="write")

    assert step2.prev_hash == step1.hash
    assert step3.prev_hash == step2.hash


# ---------------------------------------------------------------------------
# P1 — tamper detection
# ---------------------------------------------------------------------------

def test_mutating_step_changes_its_hash(fake_run):
    from drashta.hasher import hash_step

    step = make_step(fake_run)
    original_hash = step.hash

    step.tool = "tampered_tool"
    new_hash = hash_step(step)

    assert new_hash != original_hash, (
        "Changing any field must produce a completely different hash"
    )


def test_mutating_early_step_breaks_downstream_hashes(fake_run):
    from drashta.hasher import hash_step

    step1 = make_step(fake_run, tool="step1")
    step2 = make_step(fake_run, tool="step2")
    step3 = make_step(fake_run, tool="step3")

    original_step3_hash = step3.hash

    # tamper with step 1
    step1.tool = "TAMPERED"
    step1.hash = hash_step(step1)

    # recompute downstream
    step2.prev_hash = step1.hash
    step2.hash = hash_step(step2)
    step3.prev_hash = step2.hash
    step3.hash = hash_step(step3)

    assert step3.hash != original_step3_hash, (
        "Tampering with any step must invalidate all downstream hashes. "
        "This is the core tamper-evidence guarantee."
    )


# ---------------------------------------------------------------------------
# P1 — determinism
# ---------------------------------------------------------------------------

def test_same_inputs_always_produce_same_hash(fake_run):
    from drashta.hasher import hash_step

    step = make_step(fake_run)
    hash_a = hash_step(step)
    hash_b = hash_step(step)

    assert hash_a == hash_b, (
        "The hash function must be deterministic. "
        "Same data must always produce the same hash."
    )


def test_different_inputs_produce_different_hashes(fake_run):
    from drashta.hasher import hash_step

    step1 = make_step(fake_run, tool="tool_a")
    step2 = make_step(fake_run, tool="tool_b")

    assert step1.hash != step2.hash


# ---------------------------------------------------------------------------
# P1 — merkle root
# ---------------------------------------------------------------------------

def test_merkle_root_changes_when_any_step_changes(fake_run):
    from drashta.hasher import merkle_root, hash_step

    make_step(fake_run, tool="step1")
    make_step(fake_run, tool="step2")
    make_step(fake_run, tool="step3")
    make_step(fake_run, tool="step4")

    original_root = merkle_root(fake_run.steps)

    # tamper with step 2
    fake_run.steps[1].tool = "TAMPERED"
    fake_run.steps[1].hash = hash_step(fake_run.steps[1])

    new_root = merkle_root(fake_run.steps)

    assert new_root != original_root, (
        "The merkle root must change when any step is tampered with. "
        "This is what makes the receipt legally defensible."
    )


# ---------------------------------------------------------------------------
# P2 — edge cases
# ---------------------------------------------------------------------------

def test_merkle_root_with_single_step(fake_run):
    from drashta.hasher import merkle_root

    make_step(fake_run)
    root = merkle_root(fake_run.steps)

    assert isinstance(root, str)
    assert len(root) == 64, "SHA-256 hex digest is always 64 characters"


def test_merkle_root_with_odd_number_of_steps(fake_run):
    from drashta.hasher import merkle_root

    make_step(fake_run, tool="step1")
    make_step(fake_run, tool="step2")
    make_step(fake_run, tool="step3")  # odd number

    root = merkle_root(fake_run.steps)

    assert isinstance(root, str)
    assert len(root) == 64, "Merkle root must handle odd step counts without crashing"