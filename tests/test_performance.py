"""
test_performance.py — 3 tests for overhead and concurrency.

What we're proving:
  - The interceptor adds < 1ms overhead per call
  - seal() returns without waiting for the network
  - 100 concurrent runs don't share state
"""

import asyncio
import time
import pytest
from .conftest import make_step


# ---------------------------------------------------------------------------
# P2 — overhead must be invisible
# ---------------------------------------------------------------------------

def test_interceptor_overhead_under_one_millisecond(fake_run):
    """
    Wrap a no-op function. Call it 1000 times.
    Assert average overhead per call is under 1ms.

    If Drashta adds 50ms per tool call and the agent makes 20 calls,
    that's a full second of latency added. That's a deal-breaker.
    """
    from drashta.interceptor import intercept

    def noop(x):
        return x

    # baseline — unwrapped
    start    = time.perf_counter()
    for i in range(1000):
        noop(i)
    baseline = (time.perf_counter() - start) / 1000 * 1000  # ms per call

    # wrapped
    wrapped = intercept(noop, fake_run)
    start   = time.perf_counter()
    for i in range(1000):
        wrapped(i)
    wrapped_time = (time.perf_counter() - start) / 1000 * 1000  # ms per call

    overhead = wrapped_time - baseline

    assert overhead < 1.0, (
        f"Interceptor overhead is {overhead:.3f}ms per call — must be under 1ms. "
        f"Baseline: {baseline:.3f}ms, Wrapped: {wrapped_time:.3f}ms"
    )


# ---------------------------------------------------------------------------
# P1 — seal() must not block waiting for the network
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_seal_does_not_block_on_slow_network(fake_emitter):
    """
    Even if the network call takes 2 seconds, seal() must return in < 500ms.
    The emitter fires in the background — the agent is already done.
    """
    from drashta.run import Run

    async def slow_flush(run):
        await asyncio.sleep(2.0)

    fake_emitter.flush = slow_flush

    run = Run(agent="perf-test-agent", emitter=fake_emitter)
    make_step(run, tool="step1")
    make_step(run, tool="step2")

    start   = time.monotonic()
    await run.seal()
    elapsed = time.monotonic() - start

    assert elapsed < 0.5, (
        f"seal() blocked for {elapsed:.2f}s — must return in < 500ms "
        f"regardless of network speed."
    )


# ---------------------------------------------------------------------------
# P1 — concurrent runs must not share state
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_hundred_concurrent_runs_dont_share_state():
    """
    Spin up 100 concurrent runs. Each records exactly 3 steps.
    Assert every run's receipt contains exactly 3 steps — its own steps.
    No step from run A must appear in run B.

    Shared state between concurrent runs is the bug that's completely
    invisible in local testing and catastrophic in production.
    """
    from drashta.run import Run
    from drashta.interceptor import intercept

    receipts = []

    class CapturingEmitter:
        async def flush(self, run):
            receipts.append({
                "run_id":    run.id,
                "step_ids":  [s.id for s in run.steps],
                "step_tools":[s.tool for s in run.steps],
            })

    async def run_agent(agent_id: int):
        emitter = CapturingEmitter()
        run     = Run(agent=f"agent-{agent_id}", emitter=emitter)

        def tool_a(): return f"result_a_{agent_id}"
        def tool_b(): return f"result_b_{agent_id}"
        def tool_c(): return f"result_c_{agent_id}"

        intercept(tool_a, run)()
        intercept(tool_b, run)()
        intercept(tool_c, run)()

        await run.seal()

    await asyncio.gather(*[run_agent(i) for i in range(100)])

    assert len(receipts) == 100, f"Expected 100 receipts, got {len(receipts)}"

    for receipt in receipts:
        assert len(receipt["step_tools"]) == 3, (
            f"Run {receipt['run_id']} has {len(receipt['step_tools'])} steps "
            f"instead of 3 — steps from another run may have leaked in"
        )

    all_step_ids = [sid for r in receipts for sid in r["step_ids"]]
    assert len(all_step_ids) == len(set(all_step_ids)), (
        "Step IDs must be globally unique across all concurrent runs"
    )