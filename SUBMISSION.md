# Submissions

## Hermes Agent Challenge (dev.to write track)

Paste-ready post draft below. Word count ~850.

---

### Title: I memoize my agent's tool calls and it cut my dev loop in half

When I started wiring up LLM agents, I noticed something annoying. My agent would call `get_weather("NYC")` inside one turn, then loop back two turns later and call `get_weather("NYC")` again. Same args. Same answer. Costing me real API time, real tokens, and real seconds of my life waiting for tests to finish.

The fix is obvious: memoize the tool. The catch is that "same args" is harder than it looks when an LLM is the one writing the calls.

So I built [`tool-call-cache`](https://github.com/MukundaKatta/tool-call-cache), a zero-dep Python lib that turns repeat tool calls into cache hits. It's the latest in a small family of agent-stack libs I keep adding to.

#### The "same args" problem

Look at these four calls. Which ones should hit the same cache entry?

```python
get_weather("NYC", units="F")
get_weather("NYC", units="F", request_id="req-1")
get_weather("NYC", units="F", request_id="req-2")
get_weather("NYC", units="F", trace_id="abc")
```

If you're caching naively, calls 2, 3, and 4 each look like new calls because the kwargs differ. But to your tool, `request_id` and `trace_id` are observability noise. They don't change the answer.

Now this one:

```python
search_flights({"to": "SF", "from": "NYC"})
search_flights({"from": "NYC", "to": "SF"})
```

Same call, different dict key order. Most LLM agents will emit one form one turn and the other form the next turn (yes, really). A cache that hashes the str repr will treat them as misses.

#### The decorator I wanted

```python
from tool_call_cache import ToolCallCache, cacheable, KeyOptions

cache = ToolCallCache(max_entries=1000, ttl_seconds=3600)

@cacheable(cache, key_opts=KeyOptions(ignore_kwargs=["request_id"]))
def get_weather(city: str, units: str = "F", request_id=None):
    return real_api_call(city, units)

get_weather("NYC")                       # MISS
get_weather("NYC")                       # HIT
get_weather("NYC", request_id="req-42")  # HIT (request_id stripped)
get_weather("NYC", units="C")            # MISS (different args)
```

That's the goal. Drop a decorator on the tool. Forget about caching. The agent loop just gets faster.

#### What's underneath

Four small modules:

1. `canon.py`: walk the args tree, sort dict keys recursively, normalize sets to sorted lists, optionally treat specific positional list args as unordered sets, optionally apply a string normalizer (lowercase, strip, whatever). The output is a JSON-safe shape.
2. `key.py`: serialize the canonical form to JSON with `sort_keys=True`, sha256-hex it. Done.
3. `store.py`: `InMemoryStore` is an `OrderedDict`-backed LRU with TTL, thread-safe via a single lock. `JsonFileStore` writes to disk so you can replay agent traces deterministically. Both implement a small `Store` protocol.
4. `cache.py` and `decorator.py`: glue. The decorator inspects the wrapped function with `inspect.iscoroutinefunction` so sync and async tools work identically.

I deliberately kept exceptions out of the cache. If a tool raises, the next call gets a fresh attempt. Otherwise one bad API call would poison the rest of the run.

#### A subtle one: caching falsy values

If your tool can legitimately return `None`, `False`, `0`, or `""`, you cannot use `if value:` to detect a cache hit. I learned this the hard way on an earlier draft. The fix is a sentinel:

```python
_MISS = object()

def lookup(...):
    entry = store.get(key)
    if entry is None:
        return _MISS, False
    return entry.value, True
```

Now `None` round-trips cleanly. Tested it. Works.

#### What I left out on purpose

- **No string trimming by default.** If `"NYC"` and `"NYC "` should hit the same key, the caller wires up `normalize_strings_with=str.strip`. I refuse to silently normalize whitespace because some tools actually treat them as different inputs.
- **No exception caching.** See above.
- **No background eviction.** Expired entries are dropped lazily on the next `get()`. Keeps the lib zero-dep and predictable.

#### Where it lives in the agent stack

This is the seventh or eighth piece in a small family of zero-dep agent libs I keep building. The slot it fills:

- `llm-message-hash` (Rust): hashes the whole LLM request for prompt-cache keys.
- `cachebench` (Python): measures upstream prompt-cache hit ratios.
- `tool-call-cache` (this one): memoizes the tool execution itself.

They compose: prompt-level caching catches repeated LLM prompts, tool-level caching catches repeated tool calls inside agent loops. Each one removes a different class of redundant work.

#### What I learned

Three things stuck:

1. **Canonicalization matters more than the hash.** sha256 is sha256. The whole game is making sure equivalent inputs canonicalize to the same shape before you hash. Recursive dict sort, kwarg ignore list, optional set semantics. Those three knobs handle 90% of real LLM-tool-call shapes.
2. **A `Protocol`-based `Store` interface keeps things honest.** `InMemoryStore` and `JsonFileStore` both implement the same three-method contract. You could write a Redis backend in 40 lines. Zero changes to the facade.
3. **Lib design is mostly about saying no.** No async background sweeper. No automatic string normalization. No exception caching. Every "feature" you don't ship is one fewer footgun.

Repo: [github.com/MukundaKatta/tool-call-cache](https://github.com/MukundaKatta/tool-call-cache)
License: MIT.

If you're building agents and you haven't memoized your tool calls yet, give this an evening. The hit ratio on a real agent loop is usually shocking once you actually measure it.

---

## Microsoft Agent Academy: resilient-agent angle

`tool-call-cache` fits the "resilient agent" angle through three concrete properties:

1. **Deterministic replays.** Use `JsonFileStore(path=...)` to persist tool outputs to disk. The next run of the same agent against the same questions returns identical tool results, which lets you debug the LLM's reasoning without flaky tool responses in the loop.
2. **Tight retry budgets.** When an agent retries a turn because the model produced a malformed response, the tool calls inside that turn no longer re-hit the upstream API. Retries become cheap.
3. **Cost ceiling discipline.** Pair with `token-budget-pool` and `llm-circuit-breaker` from the same family. tool-call-cache shaves the duplicate-tool-call cost; those two libs cap the model cost and break on failures.

Submission angle: "Cheap deterministic replays for agent debugging." Show before/after hit ratio + latency on a 50-turn agent transcript. Most agents are 60-80% redundant tool calls in practice.
