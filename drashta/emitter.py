# emitter.py — fire and forget, with retry
# The agent must never wait for Drashta. If Drashta is down, the agent runs.

import asyncio, aiohttp
from collections import deque

class Emitter:
    def __init__(self, api_key: str, endpoint: str = "https://ingest.drashta.dev/v1/events"):
        self.api_key  = api_key
        self.endpoint = endpoint
        self._queue   = deque()           # local buffer if network is down
        self._session = None

    async def flush(self, run) -> None:
        """Send all steps for a run. Called after seal() — agent is already done."""
        payload = {
            "run_id":    run.id,
            "agent":     run.agent,
            "steps":     [self._serialize_step(s) for s in run.steps],
            "sealed_at": __import__("time").time(),
        }
        await self._send_with_retry(payload)

    async def _send_with_retry(self, payload: dict, attempts: int = 3):
        for attempt in range(attempts):
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.post(
                        self.endpoint,
                        json=payload,
                        headers={"Authorization": f"Bearer {self.api_key}"},
                        timeout=aiohttp.ClientTimeout(total=5)
                    ) as resp:
                        if resp.status < 500:
                            return                 # success or client error — don't retry
            except Exception:
                if attempt == attempts - 1:
                    self._queue.append(payload)  # ← buffer locally, never raise
                await asyncio.sleep(2 ** attempt)  # ← exponential backoff

    def _serialize_step(self, step) -> dict:
        return {k: v for k, v in step.__dict__.items() if v is not None}