"""
test_run.py — 5 tests for the Run object.

What we're proving:
  - PII never reaches stored output
  - The run seals even when the agent raises
  - Skipped steps are first-class events
  - Run IDs are unique
  - Unserializable inputs never crash the interceptor
"""

import asyncio
import pytest
from .conftest import make_step


# ---------------------------------------------------------------------------
# P1 — PII must never be stored
# ---------------------------------------------------------------------------

def test_output_stores_hash_not_raw_data(fake_run):
    """
    The output of any tool call must be stored as a hash fingerprint,
    never as raw data. PII (name, SSN, DOB) must never appear in the step.

    This is the HIPAA and GDPR guarantee.
    If this test fails, Drashta is a liability before it's a product.
    """
    from drashta.interceptor import intercept

    pii_output = {
        "name":  "Jane Doe",
        "ssn":   "123-45-6789",
        "dob":   "1985-03-12",
        "score": 720,
    }

    def tool_with_pii() -> dict:
        return pii_output

    wrapped = intercept(tool_with_pii, fake_run)
    wrapped()

    step = fake_run.steps[0]

    assert "Jane Doe"    not in str(step.output), "Name must not be stored in step output"
    assert "123-45-6789" not in str(step.output), "SSN must not be stored in step output"
    assert "1985-03-12"  not in str(step.output), "DOB must not be stored in step output"
    assert "hash" in step.output, "Output must contain a hash fingerprint"
    assert "type" in step.output, "Output must contain the type of the result"


# ---------------------------------------------------------------------------
# P1 — the run must seal even if the agent raises
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_run_seals_even_if_agent_raises(fake_emitter):
    """
    The finally block in observe() must fire even when the agent raises.
    A failed agent run is still a run. You need the receipt most when
    something went wrong.
    """
    from drashta import Drashta

    d = Drashta(api_key="dra_test_key", emitter=fake_emitter)

    with pytest.raises(ValueError):
        async with d.observe(agent="claims-v2") as run:
            run.log_skipped("risk.check", "testing failure path")
            raise ValueError("agent exploded mid-run")
            
    await asyncio.sleep(0.1)

    assert len(fake_emitter.flushed) == 1, (
        "The run must be sealed and flushed even when the agent raised. "
        "This is the most important guarantee in the entire SDK."
    )


# ---------------------------------------------------------------------------
# P1 — skipped steps are first-class events
# ---------------------------------------------------------------------------

def test_skipped_step_appears_in_receipt(fake_run):
    """
    log_skipped() must create a step with the right fields.
    Skips are first-class events — not afterthoughts.

    The skipped concentration check in the loan example was the entire
    product insight. Skips must be recorded.
    """
    fake_run.log_skipped("risk.check_concentration", "policy version mismatch v1.2→v1.3")

    assert len(fake_run.steps) == 1
    step = fake_run.steps[0]

    assert step.tool == "risk.check_concentration"
    assert "SKIPPED"  in str(step.inputs)
    assert "mismatch" in str(step.inputs), "The skip reason must be recorded"


# ---------------------------------------------------------------------------
# P2 — run IDs must be unique
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_run_ids_are_unique_across_concurrent_runs(fake_emitter):
    """
    Create 100 Run objects concurrently.
    Assert all 100 IDs are unique.
    UUID collision is astronomically unlikely but this test documents
    the assumption and catches any accidental shared state.
    """
    from drashta.run import Run

    runs = await asyncio.gather(*[
        asyncio.coroutine(lambda: Run(agent="agent", emitter=fake_emitter))()
        for _ in range(100)
    ])

    ids = [r.id for r in runs]
    assert len(ids) == len(set(ids)), (
        f"Found duplicate run IDs. Run IDs must be globally unique."
    )


# ---------------------------------------------------------------------------
# P1 — unserializable inputs must not crash the interceptor
# ---------------------------------------------------------------------------

def test_unserializable_inputs_dont_crash_interceptor(fake_run):
    """
    Real agents pass all kinds of objects — thread locks, file handles,
    database connections. The interceptor must survive anything.

    If this raises, Drashta crashes the agent. That's the worst possible failure.
    """
    import threading
    from drashta.interceptor import intercept

    lock = threading.Lock()

    def tool_with_lock(the_lock) -> str:
        return "done"

    wrapped = intercept(tool_with_lock, fake_run)

    try:
        result = wrapped(lock)
    except Exception as e:
        pytest.fail(
            f"Interceptor raised {type(e).__name__} on unserializable input: {e}. "
            f"It must never crash — even on inputs it cannot serialize."
        )

    assert result == "done", "Function must still return normally"
    assert len(fake_run.steps) == 1
    assert "unserializable" in str(fake_run.steps[0].inputs).lower() or \
           fake_run.steps[0].inputs is not None, \
           "Inputs must be recorded even if they fall back to a placeholder"