"""Stats tracking + printable summary for the cache."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict


@dataclass
class ToolStats:
    hits: int = 0
    misses: int = 0


@dataclass
class CacheStats:
    """Aggregate counters with a per-tool breakdown."""

    hits: int = 0
    misses: int = 0
    evictions: int = 0
    by_tool: Dict[str, ToolStats] = field(default_factory=dict)

    @property
    def hit_ratio(self) -> float:
        total = self.hits + self.misses
        if total == 0:
            return 0.0
        return self.hits / total

    def record_hit(self, tool_name: str) -> None:
        self.hits += 1
        self.by_tool.setdefault(tool_name, ToolStats()).hits += 1

    def record_miss(self, tool_name: str) -> None:
        self.misses += 1
        self.by_tool.setdefault(tool_name, ToolStats()).misses += 1

    def print_table(self) -> str:
        """Render a small ASCII table for CLI debugging."""
        lines: list[str] = []
        lines.append("tool-call-cache stats")
        lines.append(
            f"  hits={self.hits} misses={self.misses} "
            f"evictions={self.evictions} hit_ratio={self.hit_ratio:.2%}"
        )
        if not self.by_tool:
            return "\n".join(lines)
        lines.append("  by tool:")
        # Sort by hits desc to put the busiest tools at the top.
        ordered = sorted(
            self.by_tool.items(),
            key=lambda kv: (-kv[1].hits, kv[0]),
        )
        name_width = max(len(name) for name, _ in ordered)
        for name, ts in ordered:
            total = ts.hits + ts.misses
            ratio = (ts.hits / total) if total else 0.0
            lines.append(
                f"    {name.ljust(name_width)} "
                f"hits={ts.hits} misses={ts.misses} hit_ratio={ratio:.2%}"
            )
        return "\n".join(lines)
