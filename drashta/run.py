# run.py — collects steps, builds the chain, emits events

import asyncio
import time
import uuid
from dataclasses import dataclass
from typing import Any, List, Optional

from .hasher import hash_step

@dataclass
class Step:
    id:         str
    tool:       str
    inputs:     dict
    started_at: float
    output:     Optional[dict] = None
    error:      Optional[str]  = None
    duration_ms: Optional[int] = None
    hash:       Optional[str]  = None
    prev_hash:  Optional[str]  = None  # ← links to previous step

    def complete(self, output: dict):
        self.output      = output
        self.duration_ms = int((time.time() - self.started_at) * 1000)
        self.hash        = hash_step(self)

    def fail(self, error: str):
        self.error       = error
        self.duration_ms = int((time.time() - self.started_at) * 1000)
        self.hash        = hash_step(self)


class Run:
    def __init__(self, agent: str, emitter: Any):
        self.id         = str(uuid.uuid4())[:12]
        self.agent      = agent
        self.emitter    = emitter
        self.steps: List[Step] = []
        self.started_at = time.time()
        self.last_receipt: Optional[dict] = None

    def start_step(self, tool: str, inputs: dict) -> Step:
        prev_hash = self.steps[-1].hash if self.steps else None
        step = Step(
            id=str(uuid.uuid4())[:8],
            tool=tool, inputs=inputs,
            started_at=time.time(),
            prev_hash=prev_hash     # ← chain links here
        )
        self.steps.append(step)
        return step

    # called manually for decisions, skips, custom events
    def log_decision(self, reasoning: str, confidence: float, outcome: str):
        step = self.start_step(tool="llm.decision", inputs={"reasoning": reasoning})
        step.complete(output={"confidence": confidence, "outcome": outcome})

    def log_skipped(self, tool: str, reason: str):
        step = self.start_step(tool=tool, inputs={"status": "SKIPPED", "reason": reason})
        step.complete(output={})

    async def seal(self) -> dict:
        """Seal the run — compute merkle root, emit all steps, return receipt."""
        from .receipt import build_receipt
        receipt = build_receipt(self)
        self.last_receipt = receipt
        asyncio.create_task(self.emitter.flush(self))   # ← async, never blocks the agent
        return receipt