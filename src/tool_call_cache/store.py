"""Pluggable backends for the tool-call cache.

InMemoryStore: LRU + TTL, thread-safe via a single lock. Good for the
default in-process use case. Eviction stats are visible to the cache facade.

JsonFileStore: persists entries to a JSON file, useful for replaying agent
traces deterministically. Loads on construction, writes on each put/evict.
This is intentionally simple and synchronous; if you need concurrent writers
or large scale, swap in a real KV store.

Both backends accept opaque "entry" values. The cache facade wraps each
value with its expiry timestamp before calling put().
"""

from __future__ import annotations

import json
import os
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any, Protocol


@dataclass
class Entry:
    """A cached value with its absolute expiry time (epoch seconds).

    ``expires_at`` of None means "never expire". Callers should not rely on
    nanosecond precision; we use time.time() which is monotonic-ish for
    typical TTL windows.
    """

    value: Any
    expires_at: float | None
    tool_name: str

    def is_expired(self, now: float | None = None) -> bool:
        if self.expires_at is None:
            return False
        return (now if now is not None else time.time()) >= self.expires_at


class Store(Protocol):
    def get(self, key: str) -> Entry | None: ...
    def put(self, key: str, entry: Entry) -> None: ...
    def evict(self, key: str) -> bool: ...
    def __len__(self) -> int: ...


class InMemoryStore:
    """LRU + TTL store. Evicts the least-recently-used entry when full."""

    def __init__(self, max_entries: int = 1000) -> None:
        if max_entries < 1:
            raise ValueError("max_entries must be >= 1")
        self.max_entries = max_entries
        self._data: "OrderedDict[str, Entry]" = OrderedDict()
        self._lock = threading.Lock()
        self.evictions = 0  # bumped on size-driven evictions only

    def get(self, key: str) -> Entry | None:
        with self._lock:
            entry = self._data.get(key)
            if entry is None:
                return None
            if entry.is_expired():
                # Expired entries are removed lazily on get. We do not count
                # this against `evictions`, which only tracks size pressure.
                del self._data[key]
                return None
            # Mark as recently used.
            self._data.move_to_end(key)
            return entry

    def put(self, key: str, entry: Entry) -> None:
        with self._lock:
            if key in self._data:
                self._data.move_to_end(key)
            self._data[key] = entry
            while len(self._data) > self.max_entries:
                self._data.popitem(last=False)
                self.evictions += 1

    def evict(self, key: str) -> bool:
        with self._lock:
            return self._data.pop(key, None) is not None

    def __len__(self) -> int:
        with self._lock:
            return len(self._data)


class JsonFileStore:
    """Simple JSON-file-backed store. Not safe for concurrent writers.

    Values must be JSON-serializable. If you cache complex Python objects,
    use InMemoryStore or write your own backend.
    """

    def __init__(self, path: str, max_entries: int = 1000) -> None:
        if max_entries < 1:
            raise ValueError("max_entries must be >= 1")
        self.path = path
        self.max_entries = max_entries
        self._data: "OrderedDict[str, Entry]" = OrderedDict()
        self._lock = threading.Lock()
        self.evictions = 0
        self._load()

    def _load(self) -> None:
        if not os.path.exists(self.path):
            return
        with open(self.path, "r", encoding="utf-8") as f:
            try:
                raw = json.load(f)
            except json.JSONDecodeError:
                # Corrupt or empty file: start fresh rather than crash. The
                # next put() will overwrite it.
                return
        for k, v in raw.items():
            self._data[k] = Entry(
                value=v.get("value"),
                expires_at=v.get("expires_at"),
                tool_name=v.get("tool_name", ""),
            )

    def _flush(self) -> None:
        # Caller holds the lock. Atomic enough for non-concurrent use: write
        # to a tmp file then rename.
        serializable = {
            k: {
                "value": e.value,
                "expires_at": e.expires_at,
                "tool_name": e.tool_name,
            }
            for k, e in self._data.items()
        }
        tmp = self.path + ".tmp"
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(serializable, f)
        os.replace(tmp, self.path)

    def get(self, key: str) -> Entry | None:
        with self._lock:
            entry = self._data.get(key)
            if entry is None:
                return None
            if entry.is_expired():
                del self._data[key]
                self._flush()
                return None
            self._data.move_to_end(key)
            return entry

    def put(self, key: str, entry: Entry) -> None:
        with self._lock:
            if key in self._data:
                self._data.move_to_end(key)
            self._data[key] = entry
            while len(self._data) > self.max_entries:
                self._data.popitem(last=False)
                self.evictions += 1
            self._flush()

    def evict(self, key: str) -> bool:
        with self._lock:
            removed = self._data.pop(key, None) is not None
            if removed:
                self._flush()
            return removed

    def __len__(self) -> int:
        with self._lock:
            return len(self._data)
