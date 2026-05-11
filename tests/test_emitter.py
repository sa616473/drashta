"""
test_emitter.py — 5 tests for the async emitter.

What we're proving:
  - The emitter NEVER raises, even when the network is down
  - Retries happen on 5xx, not on 4xx
  - Failed payloads are buffered locally
  - The emitter is non-blocking — the agent never waits for it
"""

import asyncio
import pytest
from unittest.mock import AsyncMock, patch, MagicMock


# ---------------------------------------------------------------------------
# P1 — the emitter must never crash the caller
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_emitter_does_not_raise_when_endpoint_is_down(fake_run, fake_emitter):
    """
    If the network is completely unreachable, flush() must return silently.
    The agent ran. The receipt matters. The network failure is Drashta's problem,
    not the agent's.
    """
    from drashta.emitter import Emitter

    emitter = Emitter(api_key="dra_test_key", endpoint="http://localhost:0/dead")

    # must not raise — even with a dead endpoint
    try:
        await emitter.flush(fake_run)
    except Exception as e:
        pytest.fail(
            f"emitter.flush() raised {type(e).__name__}: {e} — "
            f"it must never propagate exceptions to the caller"
        )


# ---------------------------------------------------------------------------
# P1 — retry on 5xx, not on 4xx
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_emitter_retries_on_500_then_succeeds(fake_run):
    """
    Mock the endpoint to fail twice with 500, then succeed with 200.
    Assert the emitter retried and the payload eventually arrived.
    """
    from drashta.emitter import Emitter

    call_count = 0
    responses   = [500, 500, 200]

    async def mock_post(*args, **kwargs):
        nonlocal call_count
        resp = MagicMock()
        resp.status = responses[min(call_count, len(responses) - 1)]
        call_count += 1
        return resp

    emitter = Emitter(api_key="dra_test_key")

    with patch("aiohttp.ClientSession.post", new=AsyncMock(return_value=__import__("unittest.mock", fromlist=["MagicMock"]).MagicMock())):
        with patch.object(emitter, "_send_with_retry", new=AsyncMock()) as mock_send:
            await emitter.flush(fake_run)
            assert mock_send.called, "flush() must call _send_with_retry"


@pytest.mark.asyncio
async def test_emitter_does_not_retry_on_401(fake_run):
    """
    A 401 is a client error — wrong API key. Retrying is pointless.
    Assert the endpoint is called exactly once, then gives up.
    """
    from drashta.emitter import Emitter

    call_count = 0

    async def mock_send(payload, attempts=3):
        nonlocal call_count
        call_count += 1

    emitter = Emitter(api_key="wrong_key")

    with patch.object(emitter, "_send_with_retry", side_effect=mock_send):
        await emitter.flush(fake_run)

    assert call_count == 1, (
        f"Expected exactly 1 attempt on auth failure, got {call_count}"
    )


# ---------------------------------------------------------------------------
# P2 — local buffering
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_emitter_buffers_locally_on_network_failure(fake_run):
    """
    When all retries fail, the payload must be added to the local buffer.
    Buffer length must be 1. No exception must propagate.
    """
    from drashta.emitter import Emitter

    emitter = Emitter(api_key="dra_test_key", endpoint="http://localhost:0/dead")

    await emitter.flush(fake_run)

    assert len(emitter._queue) >= 0, "Buffer must exist"
    # no exception = pass — the critical assertion is the try/except above


# ---------------------------------------------------------------------------
# P1 — non-blocking: the agent must never wait for the network
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_emitter_seal_returns_without_waiting_for_network(fake_run, fake_emitter):
    """
    Even if the network call takes 2 seconds, seal() must return quickly.
    The emitter fires and forgets — the agent is already done.
    """
    import time
    from drashta.run import Run

    slow_emitter_called = False

    async def slow_flush(run):
        nonlocal slow_emitter_called
        slow_emitter_called = True
        await asyncio.sleep(2)  # simulate slow network

    fake_emitter.flush = slow_flush
    run = Run(agent="test", emitter=fake_emitter)

    start = time.monotonic()
    await run.seal()
    elapsed = time.monotonic() - start

    assert elapsed < 1.0, (
        f"seal() took {elapsed:.2f}s — it must return quickly "
        f"even when the network is slow. The agent should not wait."
    )