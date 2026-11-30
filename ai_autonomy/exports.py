"""Verified offline analysis exports; actor inputs are never rebuilt from truth."""

from __future__ import annotations

import hashlib
import json
import os
from collections import defaultdict
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from .audit import canonical, digest, read_events
from .observations import DecisionSnapshot
from .telemetry import summarize_inference

EXPORT_VERSION = "1.0.0"
Sha256 = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]


class ExportFailure(RuntimeError):
    """An incomplete, inconsistent or unwritable export cannot claim completion."""


class ExportContract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, hide_input_in_errors=True)


class ExportFile(ExportContract):
    path: str
    bytes: Annotated[int, Field(ge=0)]
    sha256: Sha256


class ExportManifest(ExportContract):
    schema_version: Literal["1.0.0"]
    record_type: Literal["analysis_export_manifest"]
    run_id: str
    complete: bool
    source_last_commit_digest: Sha256
    source_summary_digest: Sha256
    includes_raw_prompts: bool
    exact_decision_reconstruction_available: bool
    complete_replay_records_available: bool
    reconstruction_limitations: list[str]
    files: list[ExportFile]
    counts: dict[str, int]


class TrainingDecision(ExportContract):
    schema_version: Literal["1.0.0"]
    record_type: Literal["training_decision"]
    run_id: str
    actor_id: str
    role: Literal["mayor", "resident"]
    decision_id: str
    snapshot_id: str
    snapshot_event_id: str
    created_at: Annotated[int, Field(ge=0)]
    expires_at: Annotated[int, Field(ge=0)]
    input_digest: Sha256
    input_json: str | None
    provenance: list[dict[str, JsonValue]]
    model_attempts: list[dict[str, JsonValue]]
    rule_selection: dict[str, JsonValue] | None
    validation_events: list[dict[str, JsonValue]]
    later_outcomes: dict[str, JsonValue]
    raw_prompts_omitted: bool


class EntityHistory(ExportContract):
    schema_version: Literal["1.0.0"]
    record_type: Literal["entity_history"]
    run_id: str
    entity_id: str
    final_record: dict[str, JsonValue]
    event_ids: list[str]
    first_referenced_at: int | None
    last_referenced_at: int | None


def export_schemas() -> dict[str, dict]:
    return {
        "export-manifest-v1.schema.json": ExportManifest.model_json_schema(),
        "training-decision-v1.schema.json": TrainingDecision.model_json_schema(),
        "entity-history-v1.schema.json": EntityHistory.model_json_schema(),
    }


def _record(value: BaseModel) -> dict:
    return value.model_dump(mode="json")


def _write(path: Path, raw: bytes) -> None:
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def _json(path: Path, value) -> None:
    _write(path, (canonical(value) + "\n").encode("utf-8"))


def _jsonl(path: Path, values) -> int:
    count = 0
    with path.open("xb") as stream:
        for value in values:
            stream.write((canonical(value) + "\n").encode("utf-8"))
            count += 1
        stream.flush()
        os.fsync(stream.fileno())
    return count


def _sync(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _event_label(event: dict) -> dict:
    """Explicit analysis labels, never placed in the saved actor input."""
    return {
        key: event[key]
        for key in (
            "event_id",
            "sim_time",
            "phase",
            "event_type",
            "classification",
            "entity_refs",
            "causal_refs",
            "correlation_id",
            "payload",
        )
    }


def read_export_manifest(directory: str | Path) -> dict:
    """Verify completion and every artifact checksum before consuming a bundle."""
    path = Path(directory)
    try:
        if (path / "incomplete.json").exists():
            raise ValueError("export is incomplete")
        manifest = ExportManifest.model_validate_json((path / "export-manifest.json").read_bytes())
        if not manifest.complete:
            raise ValueError("export is incomplete")
        seen = set()
        for item in manifest.files:
            relative = Path(item.path)
            if relative.is_absolute() or ".." in relative.parts or item.path in seen:
                raise ValueError("unsafe or duplicate artifact path")
            seen.add(item.path)
            artifact = path / relative
            if not artifact.resolve().is_relative_to(path.resolve()):
                raise ValueError("artifact escapes export directory")
            raw = artifact.read_bytes()
            if len(raw) != item.bytes or hashlib.sha256(raw).hexdigest() != item.sha256:
                raise ValueError("artifact checksum mismatch")
        if manifest.complete_replay_records_available:
            read_events(path / "audit")
        return _record(manifest)
    except Exception as exc:
        raise ExportFailure(f"analysis export verification failed: {type(exc).__name__}") from exc


def export_run(
    source: str | Path,
    destination: str | Path,
    *,
    include_raw_prompts: bool = True,
) -> dict:
    """Create a new, verified UTF-8 analysis bundle from a finalized run.

    Full bundles contain unchanged replay records in ``audit/``. Omission bundles
    contain derived analysis only: references/hashes survive, exact context does
    not. Neither mode mutates the source or allows replacing an existing export.
    """
    if type(include_raw_prompts) is not bool:
        raise ValueError("include_raw_prompts must be boolean")
    source, destination = Path(source), Path(destination)
    if (
        source.resolve() == destination.resolve()
        or source.resolve() in destination.resolve().parents
    ):
        raise ValueError("export destination must be separate from the source run")
    created = False
    try:
        events = read_events(source)
        manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
        summary = json.loads((source / "summary.json").read_text(encoding="utf-8"))
        state = summary["state"]
        if digest(state) != summary["state_digest"]:
            raise ValueError("summary state does not match its digest")
        entities = state["entities"]
        if any(key != entity.get("id") for key, entity in entities.items()):
            raise ValueError("entity identity differs from its retained record")
        event_by_id = {event["event_id"]: event for event in events}
        entity_events = defaultdict(list)
        correlations = defaultdict(list)
        snapshots = {}
        requests = state["data"].get("inference", {}).get("requests", {})
        request_by_snapshot = {req["snapshot_id"]: req for req in requests.values()}
        prompts = defaultdict(list)
        responses = defaultdict(list)
        validations = defaultdict(list)
        rules = {}
        links = []
        for event in events:
            for entity_id in event["entity_refs"]:
                if entity_id not in entities:
                    raise ValueError("event entity reference has no retained entity record")
                entity_events[entity_id].append(event)
                links.append(
                    {
                        "source": event["event_id"],
                        "relation": "references_entity",
                        "target": entity_id,
                    }
                )
            for cause in event["causal_refs"]:
                if cause not in event_by_id and cause not in entities:
                    raise ValueError("explicit causal reference is unresolved")
                links.append(
                    {"source": event["event_id"], "relation": "caused_by", "target": cause}
                )
            if event["correlation_id"] is not None:
                correlations[event["correlation_id"]].append(event)
                links.append(
                    {
                        "source": event["event_id"],
                        "relation": "correlated_with",
                        "target": event["correlation_id"],
                    }
                )
            payload = event["payload"]
            match event["event_type"]:
                case "decision.snapshot":
                    snapshot = DecisionSnapshot.model_validate(payload)
                    if snapshot.snapshot_id in snapshots:
                        raise ValueError("snapshot identity reused in audit")
                    if snapshot.actor_id not in entities:
                        raise ValueError("snapshot actor has no retained entity record")
                    if any(key not in entities for key in snapshot.known_ids):
                        raise ValueError("snapshot public reference has no retained entity record")
                    snapshots[snapshot.snapshot_id] = (event, snapshot)
                case "inference.prompt":
                    if digest(payload["messages"]) != payload["prompt_digest"]:
                        raise ValueError("serialized prompt differs from its digest")
                    prompts[payload["request_id"]].append(event)
                case "inference.lifecycle" if payload.get("kind") == "response":
                    responses[payload["request_id"]].append(event)
                case "resident.rule_selected":
                    rules[payload["snapshot_id"]] = event
                case "action.accepted" | "action.rejected" if "proposal" in payload:
                    validations[payload["proposal"]["snapshot_id"]].append(event)
        for snapshot_id in set(validations) | set(rules) | set(request_by_snapshot):
            if snapshot_id not in snapshots:
                raise ValueError("decision lacks its original frozen snapshot")

        destination.mkdir(parents=True, exist_ok=False)
        created = True
        limitations = (
            []
            if include_raw_prompts
            else [
                "Exact actor-visible input and serialized model messages are omitted.",
                "Digests and provenance do not reconstruct omitted content.",
                "Deterministic replay requires the original complete audit directory.",
                "This option is not anonymization; model outputs and outcome labels remain analysis data.",
            ]
        )
        export_manifest = {
            "schema_version": EXPORT_VERSION,
            "record_type": "analysis_export_manifest",
            "run_id": manifest["run_id"],
            "complete": False,
            "source_last_commit_digest": manifest["last_commit_digest"],
            "source_summary_digest": manifest["summary_digest"],
            "includes_raw_prompts": include_raw_prompts,
            "exact_decision_reconstruction_available": include_raw_prompts,
            "complete_replay_records_available": include_raw_prompts,
            "reconstruction_limitations": limitations,
            "files": [],
            "counts": {},
        }
        _json(destination / "export-manifest.json", _record(ExportManifest(**export_manifest)))
        # A guard is removed only after every file and the completion manifest are durable.
        _json(destination / "incomplete.json", {"complete": False})

        def decisions():
            for snapshot_id, (event, snapshot) in snapshots.items():
                req = request_by_snapshot.get(snapshot_id)
                attempts = []
                if req:
                    raw_responses = responses[req["request_id"]]
                    request_prompts = prompts[req["request_id"]]
                    for index, prompt in enumerate(request_prompts):
                        next_sequence = (
                            request_prompts[index + 1]["sequence"]
                            if index + 1 < len(request_prompts)
                            else float("inf")
                        )
                        matched = [
                            response
                            for response in raw_responses
                            if prompt["sequence"] < response["sequence"] < next_sequence
                        ]
                        attempt = dict(prompt["payload"])
                        if not include_raw_prompts:
                            attempt["messages"] = None
                        attempt.update(
                            prompt_event_id=prompt["event_id"],
                            response_event_ids=[response["event_id"] for response in matched],
                            responses=[response["payload"] for response in matched],
                        )
                        attempts.append(attempt)
                owned = [
                    entity_id
                    for entity_id, entity in entities.items()
                    if entity.get("decision_id") == snapshot.decision_id
                ]
                related = {entry["event_id"]: entry for entry in correlations[snapshot.decision_id]}
                for entity_id in owned:
                    related.update({entry["event_id"]: entry for entry in entity_events[entity_id]})
                later = [
                    entry
                    for entry in related.values()
                    if entry["sequence"] > event["sequence"]
                    and not entry["event_type"].startswith(("decision.", "inference."))
                    and entry["event_type"] != "resident.rule_selected"
                ]
                yield _record(
                    TrainingDecision(
                        schema_version=EXPORT_VERSION,
                        record_type="training_decision",
                        run_id=manifest["run_id"],
                        actor_id=snapshot.actor_id,
                        role=json.loads(snapshot.input_json)["role"],
                        decision_id=snapshot.decision_id,
                        snapshot_id=snapshot_id,
                        snapshot_event_id=event["event_id"],
                        created_at=snapshot.created_at,
                        expires_at=snapshot.expires_at,
                        input_digest=snapshot.input_digest,
                        input_json=snapshot.input_json if include_raw_prompts else None,
                        provenance=[item.model_dump(mode="json") for item in snapshot.provenance],
                        model_attempts=attempts,
                        rule_selection=rules.get(snapshot_id, {}).get("payload"),
                        validation_events=[
                            _event_label(entry) for entry in validations[snapshot_id]
                        ],
                        later_outcomes={
                            "classification": "privileged_later_analysis_not_actor_input",
                            "link_semantics": "Explicit decision correlations and decision-owned entity references; correlation is not proof of causal effect.",
                            "event_labels": [
                                _event_label(entry)
                                for entry in sorted(later, key=lambda e: e["sequence"])
                            ],
                            "decision_owned_final_entities": [entities[key] for key in owned],
                            "inference_disposition": req,
                            "terminal_reason": summary["terminal_reason"],
                            "terminal_evidence": summary["terminal_evidence"],
                        },
                        raw_prompts_omitted=not include_raw_prompts,
                    )
                )

        counts = {"decisions": _jsonl(destination / "decisions.jsonl", decisions())}
        counts["entities"] = _jsonl(
            destination / "entities.jsonl",
            (
                _record(
                    EntityHistory(
                        schema_version=EXPORT_VERSION,
                        record_type="entity_history",
                        run_id=manifest["run_id"],
                        entity_id=key,
                        final_record=entity,
                        event_ids=[event["event_id"] for event in entity_events[key]],
                        first_referenced_at=entity_events[key][0]["sim_time"]
                        if entity_events[key]
                        else None,
                        last_referenced_at=entity_events[key][-1]["sim_time"]
                        if entity_events[key]
                        else None,
                    )
                )
                for key, entity in sorted(entities.items())
            ),
        )
        counts["links"] = _jsonl(destination / "links.jsonl", links)
        _json(
            destination / "analysis-summary.json",
            {
                "schema_version": EXPORT_VERSION,
                "record_type": "analysis_summary",
                "run_id": manifest["run_id"],
                "sim_time": summary["sim_time"],
                "terminal_reason": summary["terminal_reason"],
                "terminal_evidence": summary["terminal_evidence"],
                "final_state_digest": summary["state_digest"],
                "reference_closure_verified": True,
                "inference": summarize_inference(state, events)
                if "inference" in state["data"]
                else None,
            },
        )
        for name, schema in export_schemas().items():
            _json(destination / name, schema)
        if include_raw_prompts:
            target = destination / "audit"
            target.mkdir()
            for name in ("manifest.json", "events.jsonl", "summary.json"):
                _write(target / name, (source / name).read_bytes())
            copied = read_events(target)
            if copied != events:
                raise ValueError("source changed during export")
            _sync(target)
        files = []
        for path in sorted(destination.rglob("*")):
            if path.is_file() and path.name not in {"export-manifest.json", "incomplete.json"}:
                raw = path.read_bytes()
                files.append(
                    {
                        "path": path.relative_to(destination).as_posix(),
                        "bytes": len(raw),
                        "sha256": hashlib.sha256(raw).hexdigest(),
                    }
                )
        export_manifest.update(complete=True, files=files, counts=counts)
        result = _record(ExportManifest(**export_manifest))
        _json(destination / "export-manifest.complete.json", result)
        os.replace(
            destination / "export-manifest.complete.json", destination / "export-manifest.json"
        )
        _sync(destination)
        (destination / "incomplete.json").unlink()
        _sync(destination)
        _sync(destination.parent)
        return result
    except Exception as exc:
        if created and not (destination / "incomplete.json").exists():
            try:
                _json(
                    destination / "incomplete.json",
                    {"complete": False, "failure": type(exc).__name__},
                )
            except OSError:
                pass
        raise ExportFailure(f"analysis export failed: {type(exc).__name__}") from exc
