"""Simulated agent loop that hammers two tools, with cache hits visible.

Imagine an LLM agent answering travel questions. The first few turns hit
new cities, but as the conversation goes on the agent re-asks for the same
city multiple times in slightly different ways. With tool-call-cache, those
repeat tool calls cost zero latency and zero tokens to the upstream API.

Run:
    python examples/llm_agent_loop.py
"""

import random
import time

from tool_call_cache import KeyOptions, ToolCallCache, cacheable


cache = ToolCallCache(max_entries=500, ttl_seconds=300)


@cacheable(cache, key_opts=KeyOptions(normalize_strings_with=str.lower))
def get_weather(city: str):
    # Simulate a slow tool.
    time.sleep(0.05)
    return {"city": city, "temp_f": random.randint(60, 90)}


@cacheable(cache, key_opts=KeyOptions(ignore_kwargs=("trace_id",)))
def search_flights(origin: str, destination: str, trace_id: str | None = None):
    time.sleep(0.05)
    return [{"flight": "AA123", "origin": origin, "destination": destination}]


CITIES = ["NYC", "SF", "Austin", "Seattle", "NYC", "nyc", "NYC", "Austin", "SF"]


def main() -> None:
    print("agent turns (city query):")
    for c in CITIES:
        out = get_weather(c)
        print(f"  q={c:<10} -> {out}")

    print()
    print("agent turns (flight search):")
    pairs = [("SF", "NYC"), ("SF", "NYC"), ("Austin", "SF"), ("SF", "NYC")]
    for i, (o, d) in enumerate(pairs):
        out = search_flights(o, d, trace_id=f"t-{i}")
        print(f"  {o}->{d} -> {out}")

    print()
    print(cache.stats_snapshot().print_table())


if __name__ == "__main__":
    main()
