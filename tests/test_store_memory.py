import time

import pytest

from tool_call_cache.store import Entry, InMemoryStore


def test_store_put_get_roundtrip():
    s = InMemoryStore(max_entries=10)
    s.put("k", Entry(value={"temp": 72}, expires_at=None, tool_name="get_weather"))
    e = s.get("k")
    assert e is not None and e.value == {"temp": 72}


def test_store_returns_none_for_missing():
    s = InMemoryStore()
    assert s.get("nope") is None


def test_store_evicts_lru_when_full():
    s = InMemoryStore(max_entries=2)
    s.put("a", Entry(value=1, expires_at=None, tool_name="t"))
    s.put("b", Entry(value=2, expires_at=None, tool_name="t"))
    # Touch "a" so "b" becomes LRU.
    s.get("a")
    s.put("c", Entry(value=3, expires_at=None, tool_name="t"))
    assert s.get("a") is not None
    assert s.get("b") is None
    assert s.get("c") is not None
    assert s.evictions == 1


def test_store_explicit_evict():
    s = InMemoryStore()
    s.put("k", Entry(value=1, expires_at=None, tool_name="t"))
    assert s.evict("k") is True
    assert s.evict("k") is False  # idempotent


def test_store_expired_entry_is_dropped_on_get():
    s = InMemoryStore()
    s.put("k", Entry(value=1, expires_at=time.time() - 1, tool_name="t"))
    assert s.get("k") is None
    assert len(s) == 0


def test_store_rejects_zero_max_entries():
    with pytest.raises(ValueError):
        InMemoryStore(max_entries=0)
