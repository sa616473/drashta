# interceptor.py — the entire product lives in this concept
# A wrapper that records inputs and outputs without touching the function

import asyncio, time, functools
from typing import Callable, Any

def intercept(fn: Callable, run: "Run") -> Callable:
    """Wrap any function — sync or async — with before/after recording."""

    if asyncio.iscoroutinefunction(fn):
        @functools.wraps(fn)
        async def async_wrapper(*args, **kwargs):
            step = run.start_step(
                tool=fn.__name__,
                inputs=_safe_serialize(args, kwargs)  # ← BEFORE
            )
            try:
                result = await fn(*args, **kwargs)   # ← original runs
                step.complete(output=_ref(result))   # ← AFTER (ref not raw)
                return result                          # ← caller gets result normally
            except Exception as e:
                step.fail(error=str(e))
                raise                                  # ← never swallow errors
        return async_wrapper

    else:
        @functools.wraps(fn)
        def sync_wrapper(*args, **kwargs):
            step = run.start_step(tool=fn.__name__, inputs=_safe_serialize(args, kwargs))
            try:
                result = fn(*args, **kwargs)
                step.complete(output=_ref(result))
                return result
            except Exception as e:
                step.fail(error=str(e))
                raise
        return sync_wrapper


def _safe_serialize(args, kwargs) -> dict:
    """Capture inputs safely — never crash if something isn't serializable."""
    try:
        return {"args": [str(a) for a in args], "kwargs": {k: str(v) for k, v in kwargs.items()}}
    except:
        return {"args": "[unserializable]"}

def _ref(result: Any) -> dict:
    """Store a reference + fingerprint — never the raw data itself."""
    import hashlib, json
    try:
        raw = json.dumps(result, default=str).encode()
        return {"hash": hashlib.sha256(raw).hexdigest()[:16], "type": type(result).__name__}
    except:
        return {"hash": "[unserializable]", "type": type(result).__name__}