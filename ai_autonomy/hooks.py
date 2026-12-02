"""Public observation filter API. A class instance belongs to one actor in one run."""

from __future__ import annotations

from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any

__all__ = ["Infer", "Skip", "observation_filter"]

_omitted = object()
_collector: ContextVar[list | None] = ContextVar("observation_filter_collector", default=None)


@dataclass(frozen=True, slots=True)
class Infer:
    """Forward the frozen raw observation, or the finite JSON value supplied as view."""

    view: Any = _omitted


@dataclass(frozen=True, slots=True)
class Skip:
    """Suppress the model request at this opportunity."""


def observation_filter(definition):
    """Mark a native definition for discovery during operator-selected file import."""
    collector = _collector.get()
    if collector is not None:
        collector.append(definition)
    return definition
