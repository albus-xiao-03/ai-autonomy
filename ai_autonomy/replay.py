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


def replay_directory(directory):
    """Reconstruct a finalized run from recorded outcomes and transport ingress."""
    import json
    from pathlib import Path

    from .audit import read_events
    from .hazards import inject_hazard
    from .hook_evidence import OutcomeCursor
    from .run_manifest import load_archived
    from .simulation import _compose_simulation, source_build

    directory = Path(directory)
    events = read_events(directory)
    manifest = json.loads((directory / "manifest.json").read_bytes())
    metadata = manifest["metadata"]
    if metadata["engine_build"] != source_build():
        raise ReplayMismatch(
            "replay requires the exact recorded Python build; use the recorded revision"
        )
    summary = json.loads((directory / "summary.json").read_bytes())
    cursor = OutcomeCursor(metadata["observation_filter"], events)
    inputs = load_archived(directory)
    committed = [
        event["payload"]
        for event in events
        if event["event_type"] == "run.inputs_committed" and event["batch_id"] == 1
    ]
    if len(committed) != 1:
        raise ReplayMismatch("recording lacks a unique initialization input commitment")
    verification = {role: entry["verification"] for role, entry in committed[0]["roles"].items()}
    if inputs.commitment(metadata["engine_build"], cursor.binding, verification) != committed[0]:
        raise ReplayMismatch("archived inputs differ from the initialization batch")
    engine = replay(
        lambda: _compose_simulation(
            inputs,
            verification=verification,
            run_id=manifest["run_id"],
            _replay_outcomes=cursor,
        ),
        events,
        input_handlers={
            "hazard": inject_hazard,
            "inference_lifecycle": lambda engine, value: engine.inference_service.ingest(value),
        },
    )
    if cursor.remaining:
        raise ReplayMismatch("unused recorded hook outcomes")
    if (
        engine.summary()["state_digest"] != summary["state_digest"]
        or engine._state.terminal_reason != summary["terminal_reason"]
    ):
        raise ReplayMismatch("recomputed final state or terminal reason differs")
    return engine
