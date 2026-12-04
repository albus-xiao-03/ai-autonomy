"""Durable, append-only audit batches and strict export verification.

The engine stages state separately, calls append_batch, and publishes only on
success. A marker closes each batch; incomplete or corrupt streams never replay
as complete runs. This module does not inspect the environment or actor truth.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

SCHEMA_VERSION = "1.0.0"
ZERO_DIGEST = "0" * 64
CLASSIFICATIONS = {"truth", "observation", "hypothesis", "operator_input", "analysis"}
EVENT_KEYS = {
    "event_type",
    "source",
    "classification",
    "entity_refs",
    "causal_refs",
    "correlation_id",
    "payload",
}
RECORD_KEYS = EVENT_KEYS | {
    "schema_version",
    "record_type",
    "run_id",
    "event_id",
    "sequence",
    "sim_time",
    "phase",
    "wall_time",
    "batch_id",
}
COMMIT_KEYS = {
    "schema_version",
    "record_type",
    "run_id",
    "batch_id",
    "first_sequence",
    "event_count",
    "sim_time",
    "phase",
    "state_digest",
    "events_digest",
    "previous_commit_digest",
    "commit_digest",
}
MANIFEST_KEYS = {
    "schema_version",
    "record_type",
    "run_id",
    "started_wall_time",
    "complete",
    "metadata",
    "event_count",
    "batch_count",
    "last_commit_digest",
    "last_state_digest",
    "summary_digest",
}


class AuditFailure(RuntimeError):
    """Audit persistence or validation failed; the run cannot claim completion."""


def _json_value(value: Any) -> None:
    if value is None or type(value) in {str, bool, int}:
        return
    if type(value) is float and math.isfinite(value):
        return
    if type(value) is list:
        for child in value:
            _json_value(child)
        return
    if type(value) is dict and all(type(key) is str for key in value):
        for child in value.values():
            _json_value(child)
        return
    raise ValueError("expected JSON values with string keys and finite numbers")


def canonical(value: Any) -> str:
    """Canonical UTF-8 JSON text with stable keys and preserved list ordering."""
    _json_value(value)
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def _utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _integer(value: Any, minimum: int = 0) -> bool:
    return type(value) is int and value >= minimum


def _valid_digest(value: Any) -> bool:
    return type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _identity(run_id: str) -> None:
    if type(run_id) is not str or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", run_id):
        raise ValueError("run_id must be a nonempty opaque ASCII identifier")


def _metadata(value: Any) -> Any:
    """Defensively omit credential fields in run metadata, never actor inputs."""
    if type(value) is dict:
        sensitive = {
            "password",
            "api_key",
            "apikey",
            "authorization",
            "secret",
            "token",
            "credentials",
        }
        return {
            key: "[REDACTED]" if key.lower() in sensitive else _metadata(child)
            for key, child in value.items()
        }
    if type(value) is list:
        return [_metadata(child) for child in value]
    if type(value) is str and value.startswith(("http://", "https://")):
        try:
            url = urlsplit(value)
            if url.username is not None or url.password is not None or url.query:
                host = url.hostname or ""
                if ":" in host:
                    host = f"[{host}]"
                if url.port is not None:
                    host += f":{url.port}"
                return urlunsplit((url.scheme, host, url.path, "", ""))
        except ValueError:
            return "[INVALID_ENDPOINT]"
    return value


def _normalize_event(
    spec: dict, run_id: str, sequence: int, batch: int, sim_time: int, phase: int
) -> dict:
    if type(spec) is not dict or set(spec) - EVENT_KEYS:
        raise ValueError("event contains unsupported fields")
    if not isinstance(spec.get("event_type"), str) or not spec["event_type"]:
        raise ValueError("event_type is required")
    source = spec.get("source", "engine")
    if not isinstance(source, str) or not source:
        raise ValueError("event source must be nonempty")
    classification = spec.get("classification", "truth")
    if classification not in CLASSIFICATIONS:
        raise ValueError("invalid event classification")
    refs = {}
    for field in ("entity_refs", "causal_refs"):
        refs[field] = spec.get(field, [])
        if type(refs[field]) is not list or any(type(x) is not str for x in refs[field]):
            raise ValueError(f"{field} must be a list of identifiers")
    correlation = spec.get("correlation_id")
    if correlation is not None and type(correlation) is not str:
        raise ValueError("correlation_id must be a string or null")
    payload = spec.get("payload", {})
    if type(payload) is not dict:
        raise ValueError("event payload must be an object")
    result = {
        "schema_version": SCHEMA_VERSION,
        "record_type": "engine_event",
        "run_id": run_id,
        "event_id": f"{run_id}/event/{sequence}",
        "sequence": sequence,
        "batch_id": batch,
        "sim_time": sim_time,
        "phase": phase,
        "wall_time": _utc_now(),
        "event_type": spec["event_type"],
        "source": source,
        "classification": classification,
        **refs,
        "correlation_id": correlation,
        "payload": payload,
    }
    canonical(result)
    return copy.deepcopy(result)


class MemoryAudit:
    """Identical batch contracts without persistence, for isolated headless work."""

    def __init__(self, run_id: str, metadata: dict | None = None):
        _identity(run_id)
        if metadata is not None and type(metadata) is not dict:
            raise ValueError("metadata must be an object")
        canonical(metadata or {})
        self.run_id = run_id
        self._records: list[dict] = []
        self._commits: list[dict] = []
        self._retain_history = True
        self._closed = False
        self._failed = False
        self._finalized = False
        self.failure: dict | None = None
        self.diagnostic_failures: list[str] = []
        self.manifest = {
            "schema_version": SCHEMA_VERSION,
            "record_type": "run_manifest",
            "run_id": run_id,
            "started_wall_time": _utc_now(),
            "complete": False,
            "metadata": copy.deepcopy(_metadata(metadata or {})),
            "event_count": 0,
            "batch_count": 0,
            "last_commit_digest": ZERO_DIGEST,
            "last_state_digest": None,
            "summary_digest": None,
        }
        self.summary: dict | None = None

    @property
    def records(self) -> list[dict]:
        return copy.deepcopy(self._records)

    def _assert_open(self) -> None:
        if self._closed or self._failed or self._finalized:
            raise AuditFailure("audit is closed, failed, or finalized")

    def declare_metadata(self, fields: dict) -> None:
        """Record immutable component metadata when assembling a run by hand."""
        self._assert_open()
        original = self.manifest["metadata"]
        fields = _metadata(copy.deepcopy(fields))
        if any(key in original and original[key] != value for key, value in fields.items()):
            raise ValueError("conflicting audit configuration metadata")
        if fields.keys() <= original.keys():
            return
        manifest = {**self.manifest, "metadata": original | fields}
        try:
            self._persist_metadata(manifest)
        except Exception as exc:
            raise self._fail("configuration", exc) from exc
        self.manifest = manifest

    def _persist_metadata(self, manifest):
        pass

    def _persist_batch(self, records: list[dict], commit: dict) -> None:
        pass

    def _persist_final(self, summary: dict, manifest: dict) -> None:
        pass

    def _fail(self, operation: str, exc: Exception) -> AuditFailure:
        self._failed = True
        self.manifest["complete"] = False
        self.failure = {
            "operation": operation,
            "error_type": type(exc).__name__,
            "run_id": self.run_id,
        }
        return AuditFailure(
            f"audit {operation} failed ({type(exc).__name__}); run remains incomplete"
        )

    def append_batch(
        self, sim_time: int, phase: int, events: list[dict], state_digest: str
    ) -> list[dict]:
        self._assert_open()
        try:
            if not _integer(sim_time) or not _integer(phase) or phase > 5:
                raise ValueError("simulation time and phase must be valid integers")
            if self._commits and sim_time < self._commits[-1]["sim_time"]:
                raise ValueError("audit simulation time cannot move backwards")
            if type(events) is not list or not _valid_digest(state_digest):
                raise ValueError("events must be a list and state digest must be SHA-256")
            batch = self.manifest["batch_count"] + 1
            first = self.manifest["event_count"] + 1
            records = [
                _normalize_event(e, self.run_id, first + i, batch, sim_time, phase)
                for i, e in enumerate(events)
            ]
            commit = {
                "schema_version": SCHEMA_VERSION,
                "record_type": "batch_commit",
                "run_id": self.run_id,
                "batch_id": batch,
                "first_sequence": first,
                "event_count": len(records),
                "sim_time": sim_time,
                "phase": phase,
                "state_digest": state_digest,
                "events_digest": digest(records),
                "previous_commit_digest": self._commits[-1]["commit_digest"]
                if self._commits
                else ZERO_DIGEST,
            }
            commit["commit_digest"] = digest(commit)
            self._persist_batch(records, commit)
        except Exception as exc:
            raise self._fail("append", exc) from exc
        if self._retain_history:
            self._records.extend(records)
            self._commits.append(commit)
        else:
            self._commits[:] = [commit]
        self.manifest.update(
            event_count=first + len(records) - 1,
            batch_count=batch,
            last_commit_digest=commit["commit_digest"],
            last_state_digest=state_digest,
        )
        return copy.deepcopy(records)

    def finalize(self, summary: dict) -> None:
        self._assert_open()
        try:
            if type(summary) is not dict:
                raise ValueError("summary must be an object")
            reserved = {
                "schema_version": SCHEMA_VERSION,
                "record_type": "run_summary",
                "run_id": self.run_id,
            }
            if any(key in summary and summary[key] != value for key, value in reserved.items()):
                raise ValueError("summary identity/version cannot be overridden")
            document = copy.deepcopy({**summary, **reserved})
            canonical(document)
            manifest = {
                **self.manifest,
                "complete": True,
                "summary_digest": digest(document),
                "finished_wall_time": _utc_now(),
            }
            self._persist_final(document, manifest)
        except Exception as exc:
            raise self._fail("finalize", exc) from exc
        self.summary = document
        self.manifest = manifest
        self._finalized = True

    def close(self) -> None:
        self._closed = True

    def fail(self, reason: str) -> None:
        """Mark an engine failure without persisting potentially sensitive text."""
        if self._finalized:
            raise AuditFailure("cannot alter a finalized run")
        if not self._failed:
            self._fail("engine", RuntimeError("engine reported failure"))


class AuditWriter(MemoryAudit):
    """Own a new export directory; never resume/overwrite an existing run."""

    def __init__(self, run_id: str, directory: str | Path, metadata: dict):
        super().__init__(run_id, metadata)
        self._retain_history = False
        self.directory = Path(directory)
        self._stream = None
        try:
            self.directory.mkdir(parents=True, exist_ok=False)
            self._atomic_json("manifest.json", self.manifest)
            self._stream = (self.directory / "events.jsonl").open("xb", buffering=0)
            self._sync_directory()
        except Exception as exc:
            # A pre-existing export must never be touched, even by diagnostics.
            self._failed = True
            raise AuditFailure(f"audit initialization failed ({type(exc).__name__})") from exc

    @property
    def records(self) -> list[dict]:
        """Explicit export inspection reads disk; live writing retains one batch."""
        return read_events(self.directory, require_complete=self._finalized)

    def _sync_directory(self) -> None:
        fd = os.open(self.directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def _atomic_json(self, name: str, document: dict) -> None:
        pending = self.directory / f".{name}.{uuid4().hex}.pending"
        with pending.open("xb") as stream:
            stream.write((canonical(document) + "\n").encode("utf-8"))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(pending, self.directory / name)
        self._sync_directory()

    def _persist_metadata(self, manifest):
        self._atomic_json("manifest.json", manifest)

    def _persist_batch(self, records: list[dict], commit: dict) -> None:
        data = "".join(canonical(record) + "\n" for record in [*records, commit]).encode("utf-8")
        offset = 0
        while offset < len(data):
            written = self._stream.write(data[offset:])
            if not written:
                raise OSError("audit write made no progress")
            offset += written
        self._stream.flush()
        os.fsync(self._stream.fileno())

    def _persist_final(self, summary: dict, manifest: dict) -> None:
        # Prepare recovery *before* exposing complete=true. Restoring this file
        # needs only a rename, so a later persistent fsync error cannot prevent
        # the visible manifest from being restored to incomplete.
        self._atomic_json(".manifest-incomplete.json", self.manifest)
        self._atomic_json(
            "finalization-incomplete.json",
            {"schema_version": SCHEMA_VERSION, "run_id": self.run_id},
        )
        self._atomic_json("summary.json", summary)
        self._atomic_json("manifest.json", manifest)
        (self.directory / "finalization-incomplete.json").unlink()
        self._sync_directory()

    def _fail(self, operation: str, exc: Exception) -> AuditFailure:
        failure = super()._fail(operation, exc)
        rollback = self.directory / ".manifest-incomplete.json"
        if rollback.exists():
            try:
                os.replace(rollback, self.directory / "manifest.json")
                self._sync_directory()
            except OSError as rollback_exc:
                self.diagnostic_failures.append(type(rollback_exc).__name__)
        # Diagnostics are best effort; they never substitute for required logs.
        for name, document in (("manifest.json", self.manifest), ("failure.json", self.failure)):
            try:
                self._atomic_json(name, document)
            except (OSError, ValueError, TypeError) as diagnostic_exc:
                self.diagnostic_failures.append(type(diagnostic_exc).__name__)
        return failure

    def close(self) -> None:
        if self._stream is not None and not self._stream.closed:
            try:
                self._stream.close()
            except Exception as exc:
                raise self._fail("close", exc) from exc
        super().close()


def _parse(text: str) -> Any:
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result

    value = json.loads(text, object_pairs_hook=unique)
    canonical(value)
    return value


def read_events(directory: str | Path, *, require_complete: bool = True) -> list[dict]:
    """Verify framing, hashes, identities and finalization before returning events.

    require_complete=False permits an intentionally unfinished manifest, but never
    permits a torn/corrupt batch. This is inspection, not a claim of exact replay.
    """
    path = Path(directory)
    try:
        if require_complete and (path / "finalization-incomplete.json").exists():
            raise ValueError("finalization did not finish")
        manifest = _parse((path / "manifest.json").read_text(encoding="utf-8"))
        if (
            manifest.get("schema_version") != SCHEMA_VERSION
            or manifest.get("record_type") != "run_manifest"
        ):
            raise ValueError("unsupported manifest schema")
        if (
            type(manifest.get("complete")) is not bool
            or require_complete
            and not manifest["complete"]
        ):
            raise ValueError("run is incomplete")
        expected_manifest = MANIFEST_KEYS | (
            {"finished_wall_time"} if manifest["complete"] else set()
        )
        if set(manifest) != expected_manifest or type(manifest["metadata"]) is not dict:
            raise ValueError("invalid manifest fields")
        if not _integer(manifest["event_count"]) or not _integer(manifest["batch_count"]):
            raise ValueError("invalid manifest counts")
        if not _valid_digest(manifest["last_commit_digest"]):
            raise ValueError("invalid manifest digest")
        run_id = manifest["run_id"]
        _identity(run_id)
        records: list[dict] = []
        pending: list[dict] = []
        batch = 1
        previous = ZERO_DIGEST
        last_time = 0
        last_state = None
        with (path / "events.jsonl").open(encoding="utf-8") as stream:
            for line in stream:
                if not line.endswith("\n"):
                    raise ValueError("truncated audit line")
                record = _parse(line)
                if record.get("schema_version") != SCHEMA_VERSION or record.get("run_id") != run_id:
                    raise ValueError("invalid event schema/run identity")
                if record.get("record_type") == "engine_event":
                    if set(record) != RECORD_KEYS:
                        raise ValueError("invalid event fields")
                    sequence = len(records) + len(pending) + 1
                    if not _integer(record["sequence"], 1) or record["sequence"] != sequence:
                        raise ValueError("invalid event sequence")
                    if (
                        record["event_id"] != f"{run_id}/event/{sequence}"
                        or not _integer(record["batch_id"], 1)
                        or record["batch_id"] != batch
                    ):
                        raise ValueError("invalid event identity/batch")
                    if (
                        not _integer(record["sim_time"])
                        or not _integer(record["phase"])
                        or record["phase"] > 5
                    ):
                        raise ValueError("invalid event time/phase")
                    parsed_time = datetime.fromisoformat(record["wall_time"])
                    if parsed_time.tzinfo is None or parsed_time.utcoffset().total_seconds() != 0:
                        raise ValueError("wall time must be UTC")
                    _normalize_event(
                        {key: record[key] for key in EVENT_KEYS},
                        run_id,
                        sequence,
                        batch,
                        record["sim_time"],
                        record["phase"],
                    )
                    pending.append(record)
                elif record.get("record_type") == "batch_commit":
                    if set(record) != COMMIT_KEYS:
                        raise ValueError("invalid commit fields")
                    if not _integer(record["batch_id"], 1) or record["batch_id"] != batch:
                        raise ValueError("invalid batch sequence")
                    if (
                        not _integer(record["first_sequence"], 1)
                        or not _integer(record["event_count"])
                        or record["first_sequence"] != len(records) + 1
                        or record["event_count"] != len(pending)
                    ):
                        raise ValueError("invalid batch count/sequence")
                    if not _integer(record["sim_time"]) or record["sim_time"] < last_time:
                        raise ValueError("invalid batch simulation time")
                    if not _integer(record["phase"]) or record["phase"] > 5:
                        raise ValueError("invalid batch phase")
                    if any(
                        e["sim_time"] != record["sim_time"] or e["phase"] != record["phase"]
                        for e in pending
                    ):
                        raise ValueError("event time/phase differs from transaction")
                    if not _valid_digest(record["state_digest"]) or record[
                        "events_digest"
                    ] != digest(pending):
                        raise ValueError("batch events/state digest invalid")
                    unsigned = {k: v for k, v in record.items() if k != "commit_digest"}
                    if record["previous_commit_digest"] != previous or record[
                        "commit_digest"
                    ] != digest(unsigned):
                        raise ValueError("batch chain invalid")
                    records.extend(pending)
                    pending = []
                    previous = record["commit_digest"]
                    last_time = record["sim_time"]
                    last_state = record["state_digest"]
                    batch += 1
                else:
                    raise ValueError("unknown audit record type")
        if pending:
            raise ValueError("uncommitted batch at end of stream")
        if manifest["complete"]:
            if (
                manifest["event_count"] != len(records)
                or manifest["batch_count"] != batch - 1
                or manifest["last_commit_digest"] != previous
                or manifest["last_state_digest"] != last_state
            ):
                raise ValueError("manifest does not match committed audit")
            summary = _parse((path / "summary.json").read_text(encoding="utf-8"))
            if (
                summary.get("run_id") != run_id
                or summary.get("schema_version") != SCHEMA_VERSION
                or summary.get("record_type") != "run_summary"
            ):
                raise ValueError("invalid summary identity")
            if manifest["summary_digest"] != digest(summary):
                raise ValueError("summary digest mismatch")
            state = summary.get("state")
            world = isinstance(state, dict) and isinstance(state.get("data"), dict)
            requires_world = "hook_contract" in manifest["metadata"] or any(
                event["event_type"] == "run.inputs_committed" for event in records
            )
            if requires_world and (not world or "state_digest" not in summary):
                raise ValueError("missing final state or digest for recorded simulation")
            if world:
                if (
                    digest(state) != summary.get("state_digest")
                    or summary["state_digest"] != last_state
                ):
                    raise ValueError("summary final state differs from the committed state")
                from .hook_evidence import verify_hook_evidence
                from .input_evidence import verify_frozen_inputs

                inputs = verify_frozen_inputs(path, records, manifest["metadata"])
                if inputs is None:
                    verify_hook_evidence(records, manifest["metadata"], state)
                else:
                    verify_hook_evidence(records, manifest["metadata"], state, prompts=inputs.prompts)
        return records
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise AuditFailure(f"audit verification failed ({type(exc).__name__}): {exc}") from exc
