"""tool-call-cache: memoize LLM tool calls by canonical args.

Public API:

    from tool_call_cache import (
        ToolCallCache, cacheable, KeyOptions,
        InMemoryStore, JsonFileStore,
        CacheStats,
    )

See README.md for the 30-second quickstart.
"""

from .cache import ToolCallCache
from .decorator import cacheable
from .key import KeyOptions, make_key
from .stats import CacheStats, ToolStats
from .store import Entry, InMemoryStore, JsonFileStore, Store

__version__ = "0.1.0"

__all__ = [
    "ToolCallCache",
    "cacheable",
    "KeyOptions",
    "make_key",
    "CacheStats",
    "ToolStats",
    "InMemoryStore",
    "JsonFileStore",
    "Entry",
    "Store",
    "__version__",
]
