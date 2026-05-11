"""
conftest.py — shared fixtures for all drashta tests.
Every test file imports from here. No setup code is repeated.
"""

import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock


# ---------------------------------------------------------------------------
# Fake agent — a simple object with sync and async tool methods
# ---------------------------------------------------------------------------

class FakeAgent:
    """A minimal agent with sync and async tools for testing the interceptor."""

    def get_patient(self, patient_id: str) -> dict:
        return {"id": patient_id, "name": "Jane Doe", "ssn": "123-45-6789"}

    async def fetch_credit_score(self, applicant_id: str) -> dict:
        return {"score": 720, "applicant": applicant_id}

    async def push_to_queue(self, payload: dict) -> str:
        return "queued"

    def raises_value_error(self):
        raise ValueError("something went wrong in the tool")

    async def async_raises(self):
        raise RuntimeError("async tool failed")

    def unserializable_input(self, lock) -> str:
        return "done"

    def __repr__(self):
        return "FakeAgent()"


@pytest.fixture
def fake_agent():
    return FakeAgent()


# ---------------------------------------------------------------------------
# Fake emitter — never hits the network, records what was flushed
# ---------------------------------------------------------------------------

class FakeEmitter:
    """Records flush calls without touching the network."""

    def __init__(self):
        self.flushed = []
        self.should_raise = False

    async def flush(self, run) -> None:
        if self.should_raise:
            raise ConnectionError("network down")
        self.flushed.append({
            "run_id": run.id,
            "steps":  list(run.steps),
        })


@pytest.fixture
def fake_emitter():
    return FakeEmitter()


# ---------------------------------------------------------------------------
# A pre-built Run wired to a FakeEmitter — used by most run + hash tests
# ---------------------------------------------------------------------------

@pytest.fixture
def fake_run(fake_emitter):
    from drashta.run import Run
    return Run(agent="test-agent", emitter=fake_emitter)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_step(run, tool="ehr.get_patient", inputs=None, output=None):
    """Record a complete step on a run and return it."""
    step = run.start_step(tool=tool, inputs=inputs or {"patient_id": "123"})
    step.complete(output=output or {"hash": "abc123", "type": "dict"})
    return step