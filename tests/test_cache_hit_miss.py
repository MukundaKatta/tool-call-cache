from tool_call_cache import KeyOptions, ToolCallCache


def test_imperative_lookup_miss_then_store_then_hit():
    cache = ToolCallCache()
    val, hit = cache.lookup("get_weather", ("NYC",), {})
    assert hit is False
    cache.store_value("get_weather", ("NYC",), {}, {"temp": 72})
    val, hit = cache.lookup("get_weather", ("NYC",), {})
    assert hit is True
    assert val == {"temp": 72}


def test_invalidate_drops_entry():
    cache = ToolCallCache()
    cache.store_value("t", (1,), {}, "value")
    assert cache.invalidate("t", (1,), {}) is True
    _, hit = cache.lookup("t", (1,), {})
    assert hit is False


def test_kwarg_order_does_not_cause_misses():
    cache = ToolCallCache()
    cache.store_value("t", (), {"a": 1, "b": 2}, "v")
    _, hit = cache.lookup("t", (), {"b": 2, "a": 1})
    assert hit is True


def test_ignore_kwargs_unifies_calls():
    opts = KeyOptions(ignore_kwargs=("request_id",))
    cache = ToolCallCache()
    cache.store_value("t", (), {"city": "NYC", "request_id": "r1"}, "v", opts)
    _, hit = cache.lookup("t", (), {"city": "NYC", "request_id": "r99"}, opts)
    assert hit is True


def test_cache_distinguishes_tools_with_same_args():
    cache = ToolCallCache()
    cache.store_value("get_weather", ("NYC",), {}, "w")
    cache.store_value("get_forecast", ("NYC",), {}, "f")
    v1, _ = cache.lookup("get_weather", ("NYC",), {})
    v2, _ = cache.lookup("get_forecast", ("NYC",), {})
    assert v1 == "w" and v2 == "f"


def test_cache_rejects_invalid_ttl():
    import pytest

    with pytest.raises(ValueError):
        ToolCallCache(ttl_seconds=0)
    with pytest.raises(ValueError):
        ToolCallCache(ttl_seconds=-1)
