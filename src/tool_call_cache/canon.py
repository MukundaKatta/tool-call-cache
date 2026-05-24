"""Canonicalize tool-call arguments so equivalent calls map to the same key.

Two calls with the same logical args should produce the same canonical form
even if dict key order differs, even if some kwargs are flagged as ignorable,
and (when opted in) even if list order differs in specific arg positions.

The output is JSON-friendly: dicts become sorted lists of [key, value] pairs,
tuples become lists, sets become sorted lists, and everything else passes
through. We avoid JSON-dumping here so the key module can choose its own
serialization without us double-encoding.
"""

from __future__ import annotations

from typing import Any, Callable, Iterable


def _canon_value(value: Any) -> Any:
    """Recursively normalize a value for hashing.

    Dict keys are coerced to strings (LLM tool calls always have string keys
    in practice) and sorted. Sets become sorted lists. Tuples become lists so
    JSON serialization is uniform.
    """
    if isinstance(value, dict):
        items = []
        for k, v in value.items():
            items.append([str(k), _canon_value(v)])
        items.sort(key=lambda pair: pair[0])
        return items
    if isinstance(value, (list, tuple)):
        return [_canon_value(v) for v in value]
    if isinstance(value, (set, frozenset)):
        # Best-effort stable order. If items are not orderable, fall back to
        # their repr so we still get a deterministic shape.
        try:
            return sorted(_canon_value(v) for v in value)
        except TypeError:
            return sorted((_canon_value(v) for v in value), key=repr)
    return value


def canon_args(
    args: tuple[Any, ...],
    kwargs: dict[str, Any],
    *,
    ignore_kwargs: Iterable[str] = (),
    args_as_set_positions: Iterable[int] = (),
    normalize_strings_with: Callable[[str], str] | None = None,
) -> dict[str, Any]:
    """Build a canonical record from positional + keyword args.

    Returns a dict with two keys: "args" and "kwargs". The shape is stable
    across equivalent calls so the key module can hash it directly.
    """
    ignore_set = {str(k) for k in ignore_kwargs}
    set_positions = set(args_as_set_positions)

    def _maybe_normalize_strings(v: Any) -> Any:
        if normalize_strings_with is None:
            return v
        if isinstance(v, str):
            return normalize_strings_with(v)
        if isinstance(v, list):
            return [_maybe_normalize_strings(x) for x in v]
        if isinstance(v, dict):
            return {k: _maybe_normalize_strings(x) for k, x in v.items()}
        return v

    canon_positional: list[Any] = []
    for idx, a in enumerate(args):
        normalized = _maybe_normalize_strings(a)
        canon = _canon_value(normalized)
        if idx in set_positions and isinstance(canon, list):
            try:
                canon = sorted(canon)
            except TypeError:
                canon = sorted(canon, key=repr)
        canon_positional.append(canon)

    canon_kwargs_pairs: list[list[Any]] = []
    for k, v in kwargs.items():
        if k in ignore_set:
            continue
        normalized = _maybe_normalize_strings(v)
        canon_kwargs_pairs.append([str(k), _canon_value(normalized)])
    canon_kwargs_pairs.sort(key=lambda pair: pair[0])

    return {"args": canon_positional, "kwargs": canon_kwargs_pairs}
