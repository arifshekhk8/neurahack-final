"""Fault switches for the resilience demo, held in API memory so they work even when the DB is down (Task 1). ARCHITECTURE.md §14."""
from __future__ import annotations

TARGETS = ("temporal", "hydraulic", "reports", "impact", "fusion", "llm", "db")
_down: set[str] = set()


def set_fault(target: str, down: bool) -> None:
    if target not in TARGETS:
        raise ValueError(f"unknown fault target {target!r}; expected one of {TARGETS}")
    (_down.add if down else _down.discard)(target)


def active() -> set[str]:
    return set(_down)
