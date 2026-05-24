from tool_call_cache import ToolCallCache, cacheable
from tool_call_cache.stats import CacheStats


def test_stats_start_at_zero():
    s = CacheStats()
    assert s.hits == 0 and s.misses == 0 and s.hit_ratio == 0.0


def test_stats_hit_ratio_basic():
    s = CacheStats()
    s.record_hit("t")
    s.record_miss("t")
    s.record_hit("t")
    assert s.hit_ratio == 2 / 3


def test_stats_print_table_includes_per_tool_rows():
    s = CacheStats()
    s.record_hit("a")
    s.record_miss("b")
    out = s.print_table()
    assert "a" in out and "b" in out and "hit_ratio" in out


def test_stats_dict_round_trip_through_cache():
    cache = ToolCallCache()

    @cacheable(cache)
    def f(x):
        return x

    f(1)
    f(1)
    f(2)
    d = cache.stats_dict()
    assert d["hits"] == 1
    assert d["misses"] == 2
    assert d["by_tool"]["f"]["hits"] == 1
    assert d["by_tool"]["f"]["misses"] == 2


def test_stats_evictions_visible_after_size_pressure():
    cache = ToolCallCache(max_entries=2)

    @cacheable(cache)
    def f(x):
        return x

    f(1)
    f(2)
    f(3)  # evicts f(1)
    s = cache.stats_snapshot()
    assert s.evictions == 1
