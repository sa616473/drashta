"""Human-readable timeline lines from receipt steps."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, List


def build_timeline(steps: List[dict]) -> List[str]:
    """Return one plain-English sentence per step, in order."""
    if not steps:
        return ["No tool steps were recorded for this run."]

    lines: List[str] = []
    for index, step in enumerate(steps, start=1):
        lines.append(f"{index}. {_format_step(step)}")
    return lines


def _format_step(step: dict) -> str:
    tool = step.get("tool", "unknown")
    when = _format_time(step.get("started_at"))
    duration = step.get("duration_ms")

    if step.get("error"):
        return (
            f"At {when}, **{tool}** failed: {step['error']}."
        )

    inputs = step.get("inputs") or {}
    if inputs.get("status") == "SKIPPED":
        reason = inputs.get("reason", "no reason given")
        return f"At {when}, the agent skipped **{tool}**: {reason}."

    if tool == "llm.decision":
        output = step.get("output") or {}
        outcome = output.get("outcome", "unknown")
        confidence = output.get("confidence")
        if confidence is not None:
            return (
                f"At {when}, the agent decided **{outcome}** "
                f"(confidence {float(confidence):.0%})."
            )
        return f"At {when}, the agent decided **{outcome}**."

    suffix = ""
    if duration is not None:
        suffix = f" (took {duration} ms)"
    output = step.get("output") or {}
    fingerprint = output.get("hash")
    if fingerprint:
        suffix += f". Output fingerprint: {fingerprint}"
    return f"At {when}, the agent called **{tool}**{suffix}."


def _format_time(started_at: Any) -> str:
    if started_at is None:
        return "unknown time"
    try:
        ts = float(started_at)
    except (TypeError, ValueError):
        return str(started_at)
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
