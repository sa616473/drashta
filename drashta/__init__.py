# __init__.py — the one-liner and the context manager

import warnings
from contextlib import asynccontextmanager
from typing import AsyncIterator, Optional

from .emitter import Emitter
from .interceptor import intercept
from .run import Run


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
            await run.seal()

    @asynccontextmanager
    async def instrument(
        self, agent_obj: object, *, agent_name: Optional[str] = None
    ) -> AsyncIterator[Run]:
        """
        Patch public callables on ``agent_obj`` for the duration of the block,
        then restore originals and ``seal()`` the run (receipt + async flush).

        Prefer this over ``witness()`` for a correct lifecycle.
        """
        name = agent_name or type(agent_obj).__name__
        run = Run(agent=name, emitter=self.emitter)
        originals = {}
        for attr_name in dir(agent_obj):
            if attr_name.startswith("_"):
                continue
            try:
                attr = getattr(agent_obj, attr_name)
            except Exception:
                continue
            if not callable(attr) or isinstance(attr, type):
                continue
            originals[attr_name] = attr
            setattr(agent_obj, attr_name, intercept(attr, run))
        try:
            yield run
        finally:
            for aname, orig in originals.items():
                setattr(agent_obj, aname, orig)
            await run.seal()


def witness(agent_obj, api_key: str) -> object:
    """
    Patches callables on ``agent_obj`` but does **not** seal the run or restore
    methods. Prefer ``async with Drashta(api_key).instrument(agent_obj) as run:``.
    """
    warnings.warn(
        "witness() does not seal or restore methods. "
        "Use: async with Drashta(api_key).instrument(agent_obj) as run: ...",
        DeprecationWarning,
        stacklevel=2,
    )
    emitter = Emitter(api_key=api_key)
    run = Run(agent=type(agent_obj).__name__, emitter=emitter)

    for attr_name in dir(agent_obj):
        if attr_name.startswith("_"):
            continue
        attr = getattr(agent_obj, attr_name)
        if callable(attr):
            setattr(agent_obj, attr_name, intercept(attr, run))

    return agent_obj
