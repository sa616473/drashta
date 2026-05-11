"""
test_interceptor.py — 6 tests for the core wrapping mechanism.

What we're proving:
  - The interception is invisible to the caller
  - Async and sync functions both work
  - Exceptions are never swallowed
  - Steps are always recorded, even on failure
"""

import asyncio
import inspect
import pytest
from unittest.mock import MagicMock


# ---------------------------------------------------------------------------
# P1 — the caller must get the original result back, unchanged
# ---------------------------------------------------------------------------

def test_interceptor_returns_original_result_sync(fake_run):
    from drashta.interceptor import intercept

    def add(a, b):
        return a + b

    wrapped = intercept(add, fake_run)
    result  = wrapped(2, 3)

    assert result == 5, "Interceptor must return the original function's result unchanged"


@pytest.mark.asyncio
async def test_interceptor_returns_original_result_async(fake_run):
    from drashta.interceptor import intercept

    async def fetch(url: str) -> dict:
        return {"url": url, "status": 200}

    wrapped = intercept(fetch, fake_run)
    result  = await wrapped("https://example.com")

    assert result == {"url": "https://example.com", "status": 200}


# ---------------------------------------------------------------------------
# P1 — the wrapped function must look identical to the original
# ---------------------------------------------------------------------------

def test_interceptor_preserves_function_name(fake_run):
    from drashta.interceptor import intercept

    def get_patient(patient_id: str) -> dict:
        """Fetch a patient record."""
        return {}

    wrapped = intercept(get_patient, fake_run)

    assert wrapped.__name__ == "get_patient", (
        "functools.wraps must preserve __name__ — "
        "LangChain and other frameworks read this to build tool registries"
    )


def test_interceptor_preserves_docstring(fake_run):
    from drashta.interceptor import intercept

    def get_patient(patient_id: str) -> dict:
        """Fetch a patient record."""
        return {}

    wrapped = intercept(get_patient, fake_run)

    assert wrapped.__doc__ == "Fetch a patient record."


def test_interceptor_preserves_async_nature(fake_run):
    from drashta.interceptor import intercept

    async def async_tool():
        return "result"

    wrapped = intercept(async_tool, fake_run)

    assert asyncio.iscoroutinefunction(wrapped), (
        "An async function must remain async after wrapping. "
        "Callers that await it will hang if this is wrong."
    )


# ---------------------------------------------------------------------------
# P1 — exceptions must propagate unchanged
# ---------------------------------------------------------------------------

def test_interceptor_reraises_original_exception_sync(fake_run):
    from drashta.interceptor import intercept

    def broken_tool():
        raise ValueError("database connection refused")

    wrapped = intercept(broken_tool, fake_run)

    with pytest.raises(ValueError, match="database connection refused"):
        wrapped()


@pytest.mark.asyncio
async def test_interceptor_reraises_original_exception_async(fake_run):
    from drashta.interceptor import intercept

    async def broken_async_tool():
        raise RuntimeError("async tool exploded")

    wrapped = intercept(broken_async_tool, fake_run)

    with pytest.raises(RuntimeError, match="async tool exploded"):
        await wrapped()


# ---------------------------------------------------------------------------
# P1 — a step must be recorded even when the function raises
# ---------------------------------------------------------------------------

def test_interceptor_records_failed_step_on_exception(fake_run):
    from drashta.interceptor import intercept

    def broken_tool():
        raise ValueError("something failed")

    wrapped = intercept(broken_tool, fake_run)

    with pytest.raises(ValueError):
        wrapped()

    assert len(fake_run.steps) == 1, "A step must be recorded even when the tool raises"
    assert fake_run.steps[0].error == "something failed"
    assert fake_run.steps[0].tool  == "broken_tool"


@pytest.mark.asyncio
async def test_interceptor_records_step_on_async_exception(fake_run):
    from drashta.interceptor import intercept

    async def async_broken():
        raise RuntimeError("async failure")

    wrapped = intercept(async_broken, fake_run)

    with pytest.raises(RuntimeError):
        await wrapped()

    assert len(fake_run.steps) == 1
    assert fake_run.steps[0].error is not None


# ---------------------------------------------------------------------------
# P2 — duration must be captured
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_interceptor_captures_duration(fake_run):
    from drashta.interceptor import intercept

    async def slow_tool():
        await asyncio.sleep(0.1)
        return "done"

    wrapped = intercept(slow_tool, fake_run)
    await wrapped()

    step = fake_run.steps[0]
    assert step.duration_ms is not None
    assert 80 <= step.duration_ms <= 500, (
        f"Expected ~100ms duration, got {step.duration_ms}ms"
    )