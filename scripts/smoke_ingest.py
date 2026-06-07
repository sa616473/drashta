#!/usr/bin/env python3
"""Post one sealed run to the live ingest endpoint and print the result."""

import asyncio
import os
import sys

import aiohttp

from drashta import Drashta
from drashta.emitter import Emitter


class ReportingEmitter(Emitter):
    """Emitter that surfaces HTTP status for smoke tests."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.last_status: int | None = None
        self.last_body: str | None = None

    async def _send_with_retry(self, payload: dict, attempts: int = 3):
        for attempt in range(attempts):
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.post(
                        self.endpoint,
                        json=payload,
                        headers={"X-Drashta-Key": self.api_key},
                        timeout=aiohttp.ClientTimeout(total=15),
                    ) as resp:
                        self.last_status = resp.status
                        self.last_body = await resp.text()
                        if resp.status < 500:
                            return
            except Exception as exc:
                if attempt == attempts - 1:
                    self._queue.append(payload)
                    raise RuntimeError(f"ingest request failed: {exc}") from exc
                await asyncio.sleep(2**attempt)


async def main() -> int:
    endpoint = os.environ.get(
        "DRASHTA_INGEST_URL",
        "https://02c5gtw4zk.execute-api.us-east-1.amazonaws.com/v1/v1/events",
    )
    api_key = os.environ.get("DRASHTA_API_KEY") or os.environ.get("TF_VAR_drashta_api_key")
    if not api_key:
        print("Set DRASHTA_API_KEY or TF_VAR_drashta_api_key", file=sys.stderr)
        return 1

    emitter = ReportingEmitter(api_key=api_key, endpoint=endpoint)
    drashta = Drashta(api_key=api_key, emitter=emitter)

    async with drashta.observe(agent="smoke-test") as run:
        run.log_skipped("health.check", "manual smoke test")

    # seal() schedules flush in the background; await directly for a deterministic smoke test
    await emitter.flush(run)

    print(f"run_id:       {run.id}")
    print(f"endpoint:     {endpoint}")
    print(f"http_status:  {emitter.last_status}")
    print(f"http_body:    {emitter.last_body}")
    print(f"step_count:   {run.last_receipt['step_count']}")
    print(f"merkle_root:  {run.last_receipt['merkle_root']}")
    print(f"verified:     {run.last_receipt['verified']}")

    if emitter.last_status != 200:
        print("\nSMOKE TEST FAILED", file=sys.stderr)
        return 1

    print("\nSMOKE TEST PASSED — check S3 and DynamoDB for this run_id")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
