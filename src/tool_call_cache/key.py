"""Compute deterministic cache keys for tool calls.

KeyOptions captures the per-tool knobs we expose to callers: which kwargs to
strip before hashing (e.g. request_id, trace_id), which positional args to
treat as unordered sets, and how to normalize strings (e.g. lowercasing
city names).

The key itself is sha256-hex over a canonical JSON-encoded tuple of
(tool_name, canonical_args). We use sort_keys=True on json.dumps as a second
line of defense in case a caller passes a dict through canon.canon_args at
some odd code path.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Callable

from .canon import canon_args


@dataclass(frozen=True)
class KeyOptions:
    """Per-tool customization for cache-key computation.

    ignore_kwargs: kwarg names to strip before hashing. Useful for transient
        request IDs, trace IDs, retry counters, etc.
    args_as_set_positions: positional indices whose list/tuple value should
        be treated as an unordered set when hashing.
    normalize_strings_with: optional callable applied to every string in args
        before hashing. Common: ``str.lower`` or ``str.strip``.
    """

    ignore_kwargs: tuple[str, ...] = field(default_factory=tuple)
    args_as_set_positions: tuple[int, ...] = field(default_factory=tuple)
    normalize_strings_with: Callable[[str], str] | None = None


def make_key(
    tool_name: str,
    args: tuple[Any, ...],
    kwargs: dict[str, Any],
    opts: KeyOptions | None = None,
) -> str:
    """Return a stable sha256-hex key for a tool call."""
    opts = opts or KeyOptions()
    canonical = canon_args(
        args,
        kwargs,
        ignore_kwargs=opts.ignore_kwargs,
        args_as_set_positions=opts.args_as_set_positions,
        normalize_strings_with=opts.normalize_strings_with,
    )
    payload = json.dumps(
        {"tool": tool_name, "canonical": canonical},
        sort_keys=True,
        separators=(",", ":"),
        default=_json_default,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _json_default(o: Any) -> Any:
    # Fallback for exotic types: stable string repr. Callers should avoid
    # passing un-serializable args, but we don't want to crash on them.
    return repr(o)
