import time

from tool_call_cache import ToolCallCache, cacheable
from tool_call_cache.store import InMemoryStore


def test_ttl_expiry_causes_miss():
    cache = ToolCallCache(ttl_seconds=0.05)
    calls = {"n": 0}

    @cacheable(cache)
    def f(x):
        calls["n"] += 1
        return x

    f(1)
    time.sleep(0.1)
    f(1)
    assert calls["n"] == 2  # TTL expired, second call re-ran


def test_no_ttl_means_never_expires():
    cache = ToolCallCache(ttl_seconds=None)
    cache.store_value("t", (1,), {}, "v")
    # Even after a brief sleep, the entry should still be there.
    time.sleep(0.05)
    _, hit = cache.lookup("t", (1,), {})
    assert hit is True


def test_size_eviction_drops_oldest_lru():
    cache = ToolCallCache(max_entries=2)

    @cacheable(cache)
    def f(x):
        return x

    f("a")
    f("b")
    f("a")  # bumps a to most-recent
    f("c")  # evicts b
    snapshot = cache.stats_snapshot()
    assert snapshot.evictions == 1
    # a and c should still hit, b should miss
    f("a")
    f("c")
    f("b")
    snapshot = cache.stats_snapshot()
    # 2 extra hits (a, c) and 1 extra miss (b) from the verification calls.
    assert snapshot.hits >= 2
    assert snapshot.misses >= 4  # initial 3 + b miss


def test_custom_store_can_be_injected():
    store = InMemoryStore(max_entries=5)
    cache = ToolCallCache(store=store)
    cache.store_value("t", (1,), {}, "v")
    assert len(store) == 1
