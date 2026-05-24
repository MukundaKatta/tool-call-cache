from tool_call_cache import KeyOptions, ToolCallCache, cacheable


def test_decorator_returns_cached_value_on_second_call():
    cache = ToolCallCache()
    calls = {"n": 0}

    @cacheable(cache)
    def get_weather(city: str, units: str = "F"):
        calls["n"] += 1
        return {"temp": 72, "city": city, "units": units}

    a = get_weather("NYC")
    b = get_weather("NYC")
    assert a == b
    assert calls["n"] == 1  # second call was a cache hit


def test_decorator_ignores_specified_kwarg():
    cache = ToolCallCache()
    calls = {"n": 0}

    @cacheable(cache, key_opts=KeyOptions(ignore_kwargs=("request_id",)))
    def get_weather(city: str, request_id: str | None = None):
        calls["n"] += 1
        return {"temp": 72}

    get_weather("NYC", request_id="r-1")
    get_weather("NYC", request_id="r-2")
    assert calls["n"] == 1


def test_decorator_does_not_cache_exceptions():
    cache = ToolCallCache()
    calls = {"n": 0}

    @cacheable(cache)
    def flaky(x: int):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("boom")
        return x * 2

    import pytest

    with pytest.raises(RuntimeError):
        flaky(3)
    # Second call should re-run, not return a cached exception.
    assert flaky(3) == 6
    assert calls["n"] == 2


def test_decorator_with_explicit_tool_name():
    cache = ToolCallCache()

    @cacheable(cache, tool_name="custom_tool")
    def f(x):
        return x

    f(1)
    snapshot = cache.stats_snapshot()
    assert "custom_tool" in snapshot.by_tool


def test_decorator_caches_falsy_values():
    # Sentinel-based design must let None / False / 0 round-trip.
    cache = ToolCallCache()
    calls = {"n": 0}

    @cacheable(cache)
    def returns_none(x):
        calls["n"] += 1
        return None

    returns_none(1)
    returns_none(1)
    assert calls["n"] == 1
