"""Facade: build keys, hit the store, track stats.

ToolCallCache is the object you hand to the @cacheable decorator. It owns
the store and a CacheStats record. You can call .lookup() and .store()
directly if you want imperative control instead of the decorator.

The cache is intentionally tool-name aware: the same key collision would
require a same-named tool with the same args, which is what we want for
memoization. If you wrap two different functions with the same name, they
will share entries; rename one or use different ToolCallCache instances.
"""

from __future__ import annotations

import time
from typing import Any

from .key import KeyOptions, make_key
from .stats import CacheStats
from .store import Entry, InMemoryStore, Store


_MISS = object()  # Sentinel so callers can cache None / False / 0.


class ToolCallCache:
    def __init__(
        self,
        max_entries: int = 1000,
        ttl_seconds: float | None = 3600,
        store: Store | None = None,
    ) -> None:
        if ttl_seconds is not None and ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive or None")
        self.ttl_seconds = ttl_seconds
        # Note: `store or InMemoryStore(...)` would be wrong here because an
        # empty store has __len__ == 0 and is falsy. Check for None explicitly.
        self.store: Store = (
            store if store is not None else InMemoryStore(max_entries=max_entries)
        )
        self.stats = CacheStats()

    # --- Imperative API -------------------------------------------------

    def lookup(
        self,
        tool_name: str,
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
        opts: KeyOptions | None = None,
    ) -> tuple[Any, bool]:
        """Look up a value. Returns (value, hit). On miss, value is _MISS."""
        key = make_key(tool_name, args, kwargs, opts)
        entry = self.store.get(key)
        if entry is None:
            self.stats.record_miss(tool_name)
            return _MISS, False
        self.stats.record_hit(tool_name)
        return entry.value, True

    def store_value(
        self,
        tool_name: str,
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
        value: Any,
        opts: KeyOptions | None = None,
    ) -> None:
        """Insert a value for this tool call."""
        key = make_key(tool_name, args, kwargs, opts)
        expires_at = (
            None if self.ttl_seconds is None else time.time() + self.ttl_seconds
        )
        self.store.put(
            key,
            Entry(value=value, expires_at=expires_at, tool_name=tool_name),
        )

    def invalidate(
        self,
        tool_name: str,
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
        opts: KeyOptions | None = None,
    ) -> bool:
        """Drop a single entry. Returns True if something was removed."""
        key = make_key(tool_name, args, kwargs, opts)
        return self.store.evict(key)

    # --- Reporting ------------------------------------------------------

    def stats_snapshot(self) -> CacheStats:
        """Refresh eviction count from the store and return the stats."""
        store_evictions = getattr(self.store, "evictions", 0)
        self.stats.evictions = store_evictions
        return self.stats

    # Alias kept for the public-facing name used in the README example.
    def stats_dict(self) -> dict[str, Any]:
        s = self.stats_snapshot()
        return {
            "hits": s.hits,
            "misses": s.misses,
            "evictions": s.evictions,
            "hit_ratio": s.hit_ratio,
            "by_tool": {
                name: {"hits": ts.hits, "misses": ts.misses}
                for name, ts in s.by_tool.items()
            },
        }

    def __len__(self) -> int:
        return len(self.store)


MISS = _MISS
