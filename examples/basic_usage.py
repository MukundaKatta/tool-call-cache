"""Tiny end-to-end demo of @cacheable + stats."""

from tool_call_cache import KeyOptions, ToolCallCache, cacheable


cache = ToolCallCache(max_entries=100, ttl_seconds=60)


@cacheable(cache, key_opts=KeyOptions(ignore_kwargs=("request_id",)))
def get_weather(city: str, units: str = "F", request_id: str | None = None):
    # Pretend this is a real API call costing 200ms + tokens.
    print(f"  [api call] get_weather(city={city!r}, units={units!r})")
    return {"city": city, "temp": 72, "units": units}


def main() -> None:
    print("first call (miss):")
    print(" ", get_weather("NYC"))

    print("second call same args (hit):")
    print(" ", get_weather("NYC"))

    print("third call different units (miss):")
    print(" ", get_weather("NYC", units="C"))

    print("fourth call with different request_id (hit, kwarg ignored):")
    print(" ", get_weather("NYC", request_id="req-9999"))

    print()
    print(cache.stats_snapshot().print_table())


if __name__ == "__main__":
    main()
