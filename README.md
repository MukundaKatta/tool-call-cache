# tool-call-cache

[![PyPI](https://img.shields.io/badge/pypi-tool--call--cache-blue)](https://pypi.org/project/tool-call-cache/)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Tests](https://img.shields.io/badge/tests-passing-brightgreen)](tests/)

Memoize LLM tool calls by canonical args. Drop a decorator on your tool, and the second time the agent calls it with the same args, you get the cached result with zero latency and zero tokens spent.

Built for agent loops, evaluations, and tight retry windows where the same tool gets called repeatedly with the same inputs.

## Install

```bash
pip install tool-call-cache
```

Zero runtime dependencies. Python 3.10+.

## 30-second quickstart

```python
from tool_call_cache import ToolCallCache, cacheable, KeyOptions

cache = ToolCallCache(max_entries=1000, ttl_seconds=3600)

@cacheable(cache, key_opts=KeyOptions(ignore_kwargs=["request_id"]))
def get_weather(city: str, units: str = "F", request_id: str | None = None):
    # Expensive: real API call, real tokens, real seconds.
    return {"city": city, "temp": 72, "units": units}

get_weather("NYC")                          # MISS, calls the API
get_weather("NYC")                          # HIT
get_weather("NYC", request_id="req-42")     # HIT (request_id ignored in key)
get_weather("NYC", units="C")               # MISS (different args)

print(cache.stats_snapshot().print_table())
```

## What it does well

- **Order-invariant kwarg keys.** `f(a=1, b=2)` and `f(b=2, a=1)` map to the same cache entry. Same for nested dicts.
- **Per-tool key options.** Strip noisy kwargs (`request_id`, `trace_id`, `retry_count`), treat positional list args as unordered sets, lowercase strings, whatever you need.
- **Sync + async tools.** Same `@cacheable` decorator works on both.
- **TTL + LRU.** Set `ttl_seconds=None` to disable expiry. Hit `max_entries` and the least-recently-used entry gets dropped.
- **Pluggable stores.** Default is in-memory LRU. Ship `JsonFileStore` for replayable traces or write your own backend implementing `get/put/evict`.
- **Falsy values are cached.** `None`, `False`, `0`, `""` round-trip correctly. (Sentinel-based design, not `if value:`.)
- **Exceptions are not cached.** A raised exception leaves the cache untouched so the next call gets a fresh attempt.

## When to use this (vs sibling libs)

| Library | Job |
|---|---|
| `tool-call-cache` | **Memoize tool execution.** Skip running the tool when the same call repeats. |
| [`llm-message-hash`](https://crates.io/crates/llm-message-hash) | Canonical hash of a full LLM request (messages, system prompt, model, etc.) for prompt-cache keys. |
| [`cachebench`](https://pypi.org/project/cachebench/) | Observability for upstream prompt caches: hit ratio, miss-aware retry. |
| [`agentidemp-rs`](https://crates.io/crates/agentidemp-rs) | Idempotency keys at the request level. |

If your agent does `agent.run(...)` once and then makes ten tool calls inside, this library caches the tool calls. The other libs handle the layer above (the LLM request itself) or sit beside this one.

## API surface

```python
from tool_call_cache import (
    ToolCallCache,    # facade
    cacheable,        # decorator
    KeyOptions,       # per-tool key knobs
    InMemoryStore,    # default backend
    JsonFileStore,    # disk-backed for replay
    CacheStats,       # stats dataclass
)
```

### `ToolCallCache(max_entries=1000, ttl_seconds=3600, store=None)`

The facade. Pass `store=` to swap backends. `ttl_seconds=None` means entries never expire on time.

```python
cache.lookup(tool_name, args, kwargs, opts)   # -> (value, hit_bool)
cache.store_value(tool_name, args, kwargs, value, opts)
cache.invalidate(tool_name, args, kwargs, opts)
cache.stats_snapshot()                        # -> CacheStats
cache.stats_dict()                            # -> dict, easy to log
```

### `@cacheable(cache, key_opts=None, tool_name=None)`

Wraps a sync or async function. The wrapped function reads from the cache before calling the underlying tool.

### `KeyOptions(ignore_kwargs=(), args_as_set_positions=(), normalize_strings_with=None)`

Per-tool knobs:

- `ignore_kwargs`: kwarg names to strip before hashing. Use for `request_id`, `trace_id`, `retry_count`.
- `args_as_set_positions`: positional indices whose list value should be treated as an unordered set.
- `normalize_strings_with`: callable applied to every string in args. Try `str.lower` for case-insensitive city names.

> The library does NOT strip trailing whitespace by default. Caller controls normalization. If `"NYC"` and `"NYC "` should be the same key, pass `normalize_strings_with=str.strip`.

## Examples

- [`examples/basic_usage.py`](examples/basic_usage.py): four calls, see misses and hits.
- [`examples/llm_agent_loop.py`](examples/llm_agent_loop.py): simulated agent loop with case-insensitive city queries.

## Testing

```bash
pip install -e ".[dev]"
pytest
```

## License

MIT. See [LICENSE](LICENSE).
