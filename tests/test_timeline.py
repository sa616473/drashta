"""Tests for human-readable receipt timelines."""

from drashta.receipt_engine.timeline import build_timeline


def test_skipped_step_timeline():
    steps = [{
        "tool": "health.check",
        "started_at": 1717000000.0,
        "inputs": {"status": "SKIPPED", "reason": "manual smoke test"},
        "output": {},
        "hash": "a" * 64,
    }]
    lines = build_timeline(steps)
    assert len(lines) == 1
    assert "skipped" in lines[0].lower()
    assert "health.check" in lines[0]
    assert "manual smoke test" in lines[0]


def test_empty_steps_timeline():
    assert build_timeline([])[0].startswith("No tool steps")


def test_failed_step_timeline():
    steps = [{
        "tool": "search_listings",
        "started_at": 1717000000.0,
        "error": "timeout",
        "hash": "b" * 64,
    }]
    lines = build_timeline(steps)
    assert "failed" in lines[0].lower()
    assert "timeout" in lines[0]
