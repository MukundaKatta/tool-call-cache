"""@cacheable decorator. Handles sync and async tools transparently.

The decorator picks the wrapper kind by inspecting the wrapped function with
``inspect.iscoroutinefunction``. For async tools we await the call and cache
the resolved value. We do NOT cache exceptions; a raised exception leaves
the cache untouched so the next call gets a fresh attempt.

You can override the cache key via ``key_opts=`` per-decoration, and the
tool name via ``tool_name=`` (defaults to the wrapped function's __name__).
"""

from __future__ import annotations

import functools
import inspect
from typing import Any, Awaitable, Callable, TypeVar

from .cache import MISS, ToolCallCache
from .key import KeyOptions

F = TypeVar("F", bound=Callable[..., Any])


def cacheable(
    cache: ToolCallCache,
    *,
    key_opts: KeyOptions | None = None,
    tool_name: str | None = None,
) -> Callable[[F], F]:
    """Decorator that memoizes calls to ``func`` through ``cache``."""

    def _wrap(func: F) -> F:
        name = tool_name or func.__name__

        if inspect.iscoroutinefunction(func):
            @functools.wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                value, hit = cache.lookup(name, args, kwargs, key_opts)
                if hit:
                    return value
                result = await func(*args, **kwargs)
                cache.store_value(name, args, kwargs, result, key_opts)
                return result

            return async_wrapper  # type: ignore[return-value]

        @functools.wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            value, hit = cache.lookup(name, args, kwargs, key_opts)
            if hit:
                return value
            result = func(*args, **kwargs)
            cache.store_value(name, args, kwargs, result, key_opts)
            return result

        return sync_wrapper  # type: ignore[return-value]

    return _wrap


__all__ = ["cacheable", "MISS"]


# Convenience for callers who want to type-hint async tool returns.
AsyncTool = Callable[..., Awaitable[Any]]
