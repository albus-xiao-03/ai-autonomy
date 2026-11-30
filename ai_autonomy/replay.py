"""Replay recorded input/clock boundaries through the same authoritative engine."""

from __future__ import annotations

from collections.abc import Callable

from .actions import ActionProposal
from .audit import canonical
from .engine import Engine


class ReplayMismatch(ValueError):
    pass


def logical_events(records: list[dict]) -> list[dict]:
    return [{k: v for k, v in record.items() if k != "wall_time"} for record in records]


def replay(
    factory: Callable[[], Engine],
    records: list[dict],
    *,
    input_handlers: dict[str, Callable[[Engine, dict], None]] | None = None,
) -> Engine:
    """Factory reconstructs the recorded initialization with no live inference.

    Replay uses the original logical run ID in an isolated engine; it is not a new
    live run. Its output destination must be separate. Full equality includes
    rejection events, state digests and causal links, excluding wall telemetry.
    """
    engine = factory()
    handlers = input_handlers or {}
    for record in records:
        if record["event_type"] == "clock.entered":
            if not engine.step():
                raise ReplayMismatch("recorded advancement rejected by replay lifecycle")
        elif record["event_type"] == "external.input":
            entry = record["payload"]
            if entry["sim_time"] != engine.now or entry["after_steps"] != engine.completed_steps:
                raise ReplayMismatch("external input boundary differs from recording")
            payload = entry["payload"]
            if entry["kind"] == "operator":
                engine.operator(payload["command"], payload["command_id"], **payload["parameters"])
            elif entry["kind"] == "action":
                engine.submit(ActionProposal.model_validate_json(canonical(payload)))
            elif entry["kind"] in handlers:
                handlers[entry["kind"]](engine, payload)
            else:
                raise ReplayMismatch(f"unhandled recorded input: {entry['kind']}")
    expected = logical_events(records)
    actual = logical_events(engine.audit.records)
    if actual != expected:
        first = next(
            (i for i, pair in enumerate(zip(actual, expected)) if pair[0] != pair[1]),
            min(len(actual), len(expected)),
        )
        raise ReplayMismatch(
            f"logical event divergence at index {first}: "
            f"{len(actual)} replay / {len(expected)} recorded"
        )
    return engine
