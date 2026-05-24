import asyncio

import pytest

from tool_call_cache import ToolCallCache, cacheable


async def test_async_decorator_caches():
    cache = ToolCallCache()
    calls = {"n": 0}

    @cacheable(cache)
    async def fetch_forecast(city: str):
        calls["n"] += 1
        await asyncio.sleep(0)  # simulate IO
        return {"city": city, "forecast": "sunny"}

    a = await fetch_forecast("NYC")
    b = await fetch_forecast("NYC")
    assert a == b
    assert calls["n"] == 1


async def test_async_decorator_does_not_cache_exceptions():
    cache = ToolCallCache()
    calls = {"n": 0}

    @cacheable(cache)
    async def flaky(x):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("boom")
        return x

    with pytest.raises(RuntimeError):
        await flaky("a")
    assert await flaky("a") == "a"
    assert calls["n"] == 2


async def test_async_decorator_different_args_miss():
    cache = ToolCallCache()
    calls = {"n": 0}

    @cacheable(cache)
    async def f(x):
        calls["n"] += 1
        return x

    await f(1)
    await f(2)
    assert calls["n"] == 2
