"""Verified offline analysis exports; actor inputs are never rebuilt from truth."""

from __future__ import annotations

import hashlib
import json
import os
from collections import defaultdict
from itertools import zip_longest
from pathlib import Path

from pydantic import BaseModel, ValidationError

from .audit import COMMIT_KEYS, ZERO_DIGEST, canonical, digest, read_events
from .export_contracts import (
    CONTRACT_VERSIONS,
    AnalysisSummaryV1,
    AnalysisSummaryV2,
    EntityHistory,
    EventLabel,
    ExportContract,
    ExportFailure,
    ExportFile,
    ExportManifest,
    ExportManifestV2,
    ExportManifestV3,
    FullBoundDecision,
    FullDecision,
    OmittedBoundDecision,
    OmittedDecision,
    RequestResult,
    Sha256,
    TrainingDecision,
    export_schemas,
)
from .export_verification import is_later_event, verify_decisions
from .input_evidence import INPUT_FILES
from .observations import DecisionSnapshot
from .telemetry import summarize_inference

__all__ = [
    "EXPORT_VERSION",
    "EntityHistory",
    "ExportContract",
    "ExportFailure",
    "ExportFile",
    "ExportManifest",
    "ExportManifestV2",
    "Sha256",
    "TrainingDecision",
    "export_run",
    "export_schemas",
    "read_export_manifest",
]

EXPORT_VERSION = "3.0.0"
MANIFEST_TYPES = {
    "1.0.0": ExportManifest,
    "2.0.0": ExportManifestV2,
    EXPORT_VERSION: ExportManifestV3,
}


def _decision_type(version, full):
    if version == EXPORT_VERSION:
        return FullBoundDecision if full else OmittedBoundDecision
    if version == "2.0.0":
        return FullDecision if full else OmittedDecision
    return TrainingDecision


def _initialization_batch(source):
    events = []
    with (source / "events.jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            record = json.loads(line)
            if record["record_type"] == "batch_commit":
                return {"events": events, "commit": record}
            events.append(record)
    raise ValueError("initialization batch is missing")


def _verify_initialization(batch, manifest):
    if set(batch) != {"events", "commit"}:
        raise ValueError("unexpected source initialization fields")
    events, commit = batch["events"], batch["commit"]
    if (
        set(commit) != COMMIT_KEYS
        or commit["batch_id"] != 1
        or commit["run_id"] != manifest.run_id
        or commit["previous_commit_digest"] != ZERO_DIGEST
        or commit["first_sequence"] != 1
        or commit["event_count"] != len(events)
        or commit["events_digest"] != digest(events)
        or commit["commit_digest"] != manifest.initialization_commit_digest
        or digest({k: v for k, v in commit.items() if k != "commit_digest"})
        != manifest.initialization_commit_digest
    ):
        raise ValueError("invalid source initialization batch")
    inputs = [e["payload"] for e in events if e["event_type"] == "run.inputs_committed"]
    if inputs != [manifest.run_inputs.model_dump(mode="json")]:
        raise ValueError("exported role or input binding differs from the source commit")


def _record(value: BaseModel) -> dict:
    return value.model_dump(mode="json", exclude_unset=True)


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
    return {key: event[key] for key in EventLabel.model_fields}


def _reason(exc):
    if isinstance(exc, ValidationError):
        return ", ".join(
            ".".join(map(str, item["loc"])) + " " + item["type"]
            for item in exc.errors(include_input=False)[:5]
        )
    return str(exc) or type(exc).__name__


def _rows(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


def _verify_bundle(path, manifest):
    full = manifest.includes_raw_prompts
    if (
        manifest.complete_replay_records_available != full
        or manifest.exact_decision_reconstruction_available != full
        or bool(manifest.reconstruction_limitations) == full
    ):
        raise ValueError("inconsistent reconstruction flags")
    schemas = export_schemas(manifest.schema_version)
    expected = {
        "analysis-summary.json",
        "decisions.jsonl",
        "entities.jsonl",
        "links.jsonl",
        *schemas,
    }
    if full:
        expected.update({"audit/manifest.json", "audit/summary.json", "audit/events.jsonl"})
    if isinstance(manifest, ExportManifestV3):
        if full:
            expected.update(f"audit/{name}" for name in INPUT_FILES)
        else:
            expected.add("initialization.json")
    if expected != {f.path for f in manifest.files} or len(manifest.files) != len(expected):
        raise ValueError("manifest contains missing, unexpected or duplicated artifacts")
    present = {file.relative_to(path).as_posix() for file in path.rglob("*") if file.is_file()}
    if present - {"export-manifest.json", "incomplete.json"} != expected:
        raise ValueError("bundle inventory differs from manifest")
    for item in manifest.files:
        artifact = path / item.path
        if not artifact.resolve().is_relative_to(path.resolve()):
            raise ValueError("artifact escapes export directory")
        with artifact.open("rb") as stream:
            if (
                artifact.stat().st_size != item.bytes
                or hashlib.file_digest(stream, "sha256").hexdigest() != item.sha256
            ):
                raise ValueError(f"artifact checksum mismatch: {item.path}")
    for name, schema in schemas.items():
        if json.loads((path / name).read_bytes()) != schema:
            raise ValueError(f"artifact schema differs from declared version: {name}")
    modern = manifest.schema_version != "1.0.0"
    model = _decision_type(manifest.schema_version, full)
    decisions = _rows(path / "decisions.jsonl")
    for row in decisions:
        model.model_validate(row)
        if row["run_id"] != manifest.run_id or row["raw_prompts_omitted"] == full:
            raise ValueError("decision differs from run identity or reconstruction flags")
        if (row["input_json"] is not None) != full:
            raise ValueError("decision input differs from reconstruction flags")
    entities = _rows(path / "entities.jsonl")
    for row in entities:
        EntityHistory.model_validate(row)
        if row["entity_id"] != row["final_record"].get("id") or row["run_id"] != manifest.run_id:
            raise ValueError("entity row identity mismatch")
    links = _rows(path / "links.jsonl")
    if manifest.counts != {
        "decisions": len(decisions),
        "entities": len(entities),
        "links": len(links),
    }:
        raise ValueError("row counts disagree with manifest")
    analysis = json.loads((path / "analysis-summary.json").read_bytes())
    (AnalysisSummaryV2 if modern else AnalysisSummaryV1).model_validate(analysis)
    if analysis["run_id"] != manifest.run_id:
        raise ValueError("analysis run identity differs from manifest")
    if modern:
        verify_decisions(decisions, entities, links, analysis, full)
    if isinstance(manifest, ExportManifestV3):
        from .export_verification import verify_role_inputs

        verify_role_inputs(decisions, manifest.run_inputs.model_dump(mode="json"))
        if not full:
            _verify_initialization(
                json.loads((path / "initialization.json").read_bytes()), manifest
            )
    if full:
        source, _, source_decisions, source_entities, source_links, source_analysis = _derive(
            path / "audit", True
        )
        if (
            source["run_id"] != manifest.run_id
            or source["last_commit_digest"] != manifest.source_last_commit_digest
            or source["summary_digest"] != manifest.source_summary_digest
        ):
            raise ValueError("copied audit identity differs from manifest")
        if isinstance(manifest, ExportManifestV3) and (
            source["metadata"]["run_inputs"] != manifest.run_inputs.model_dump(mode="json")
            or manifest.initialization_commit_digest
            != _initialization_batch(path / "audit")["commit"]["commit_digest"]
        ):
            raise ValueError("exported initialization differs from the source commit")
        if modern:
            if source_analysis != analysis or links != source_links:
                raise ValueError("analysis summary or links differ from copied audit")
            for name, actual, expected_rows in (
                ("decision", decisions, source_decisions),
                ("entity", entities, source_entities),
            ):
                for row, reference in zip_longest(actual, expected_rows):
                    if row != reference:
                        raise ValueError(f"{name} row differs from copied audit")


def read_export_manifest(directory: str | Path) -> dict:
    """Validate the declared artifact contracts, checksums, evidence and joins."""
    path = Path(directory)
    try:
        if (path / "incomplete.json").exists():
            raise ValueError("export is incomplete")
        data = json.loads((path / "export-manifest.json").read_bytes())
        model = MANIFEST_TYPES.get(data.get("schema_version"))
        if model is None:
            raise ValueError("unknown analysis export contract")
        manifest = model.model_validate(data)
        if not manifest.complete:
            raise ValueError("export is incomplete")
        _verify_bundle(path, manifest)
        return _record(manifest)
    except Exception as exc:
        raise ExportFailure(f"analysis export verification failed: {_reason(exc)}") from exc


def _derive(source, include_raw_prompts):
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
            links.append({"source": event["event_id"], "relation": "caused_by", "target": cause})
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

    modern = "hook_contract" in manifest["metadata"]
    version = (
        EXPORT_VERSION if "run_inputs" in manifest["metadata"] else "2.0.0" if modern else "1.0.0"
    )
    decision_model = _decision_type(version, include_raw_prompts)
    outcomes = {
        e["payload"]["snapshot_id"]: e["payload"]
        for e in events
        if e["event_type"] == "inference.hook_outcome"
    }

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
                and is_later_event(entry["event_type"], legacy=not modern)
            ]
            selected = outcomes.get(snapshot_id)
            if modern and not include_raw_prompts and selected:
                selected = {**selected, "effective_json": None}
            request_result = req
            if modern and req is not None:
                request_result = {key: req[key] for key in RequestResult.model_fields if key in req}
            yield _record(
                decision_model(
                    schema_version=version,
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
                    validation_events=[_event_label(entry) for entry in validations[snapshot_id]],
                    later_outcomes={
                        "classification": "privileged_later_analysis_not_actor_input",
                        "link_semantics": "Explicit decision correlations and decision-owned entity references; correlation is not proof of causal effect.",
                        "event_labels": [
                            _event_label(entry)
                            for entry in sorted(later, key=lambda e: e["sequence"])
                        ],
                        "decision_owned_final_entities": [entities[key] for key in owned],
                        "inference_disposition": request_result,
                        "terminal_reason": summary["terminal_reason"],
                        "terminal_evidence": summary["terminal_evidence"],
                    },
                    raw_prompts_omitted=not include_raw_prompts,
                    **({"hook_outcome": selected} if modern else {}),
                )
            )

    entity_rows = (
        _record(
            EntityHistory(
                schema_version="1.0.0",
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
    )
    analysis = {
        "schema_version": "2.0.0" if modern else "1.0.0",
        "record_type": "analysis_summary",
        "run_id": manifest["run_id"],
        "sim_time": summary["sim_time"],
        "terminal_reason": summary["terminal_reason"],
        "terminal_evidence": summary["terminal_evidence"],
        "final_state_digest": summary["state_digest"],
        "reference_closure_verified": True,
        "inference": summarize_inference(state, events) if "inference" in state["data"] else None,
    }
    model = AnalysisSummaryV2 if modern else AnalysisSummaryV1
    return (
        manifest,
        summary,
        decisions(),
        entity_rows,
        links,
        _record(model.model_validate(analysis)),
    )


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
        manifest, _, decisions, entities, links, analysis = _derive(source, include_raw_prompts)
        version = (
            EXPORT_VERSION if "run_inputs" in manifest["metadata"] else analysis["schema_version"]
        )
        manifest_model = MANIFEST_TYPES[version]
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
            "schema_version": version,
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
        if version == "2.0.0":
            export_manifest["contracts"] = CONTRACT_VERSIONS
        elif version == EXPORT_VERSION:
            initialization = _initialization_batch(source)
            export_manifest.update(
                contracts={
                    **CONTRACT_VERSIONS,
                    "training_decision": EXPORT_VERSION,
                    "run_inputs": "1.0.0",
                },
                run_inputs=manifest["metadata"]["run_inputs"],
                initialization_commit_digest=initialization["commit"]["commit_digest"],
            )
        _json(destination / "export-manifest.json", _record(manifest_model(**export_manifest)))
        # A guard is removed only after every file and the completion manifest are durable.
        _json(destination / "incomplete.json", {"complete": False})

        counts = {"decisions": _jsonl(destination / "decisions.jsonl", decisions)}
        counts["entities"] = _jsonl(destination / "entities.jsonl", entities)
        counts["links"] = _jsonl(destination / "links.jsonl", links)
        _json(destination / "analysis-summary.json", analysis)
        if version == EXPORT_VERSION and not include_raw_prompts:
            _json(destination / "initialization.json", initialization)
        for name, schema in export_schemas(version).items():
            _json(destination / name, schema)
        if include_raw_prompts:
            target = destination / "audit"
            target.mkdir()
            for name in ("manifest.json", "events.jsonl", "summary.json"):
                _write(target / name, (source / name).read_bytes())
            if version == EXPORT_VERSION:
                (target / "inputs").mkdir()
                for name in INPUT_FILES:
                    _write(target / name, (source / name).read_bytes())
                _sync(target / "inputs")
            copied = read_events(target)
            if (
                copied != read_events(source)
                or json.loads((target / "manifest.json").read_bytes()) != manifest
            ):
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
        final_manifest = manifest_model(**export_manifest)
        _verify_bundle(destination, final_manifest)
        result = _record(final_manifest)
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
        raise ExportFailure(f"analysis export failed: {_reason(exc)}") from exc
