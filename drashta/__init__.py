# __init__.py — the one-liner and the context manager

from .interceptor import intercept
from .run import Run
from .emitter import Emitter
from contextlib import asynccontextmanager


class Drashta:
    def __init__(self, api_key: str, emitter=None):
        self.emitter = emitter if emitter is not None else Emitter(api_key=api_key)

    @asynccontextmanager
    async def observe(self, agent: str):
        """Context manager — seals automatically when the block exits."""
        run = Run(agent=agent, emitter=self.emitter)
        try:
            yield run
        finally:
            await run.seal()   # ← always seals, even if the agent raised


def witness(agent_obj, api_key: str) -> object:
    """One-liner wrapper. Patches every callable on the agent object."""
    emitter = Emitter(api_key=api_key)
    run     = Run(agent=type(agent_obj).__name__, emitter=emitter)

    for attr_name in dir(agent_obj):
        if attr_name.startswith("_"):
            continue                          # skip private/dunder methods
        attr = getattr(agent_obj, attr_name)
        if callable(attr):
            setattr(agent_obj, attr_name, intercept(attr, run))

    return agent_obj


# usage — path 1: one liner
# from drashta import witness
# agent = witness(MyAgent(), api_key="dra_live_...")

# usage — path 2: context manager
# async with drashta.observe(agent="claims-v2") as run:
#     run.log_decision(reasoning="...", confidence=0.9, outcome="approved")