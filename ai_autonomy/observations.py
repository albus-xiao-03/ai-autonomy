"""Detected evidence, delayed delivery, attributed memory and frozen actor views.

Only trusted domains call report/detection functions. Actor drivers consume
serialized snapshots and have no reference to the world or these capabilities.
"""

from __future__ import annotations

import copy
import json
import math
from typing import Annotated, Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator

from .actions import ActionRejected
from .audit import canonical, digest
from .geography import CityMap, Point, camera_covers
from .movement import leg_position, resident_position

OBSERVATION_VERSION = "1.0.0"
SELF_FIELDS = {
    "id",
    "kind",
    "name",
    "node_id",
    "position",
    "home_id",
    "displaced",
    "needs",
    "health",
    "available",
    "satisfaction",
    "satisfaction_factors",
    "cash_cents",
    "income_cents",
    "driver",
    "civic_state",
    "authority",
    "activity",
}
STATIC_FIELDS = {"city", "map", "rules", "action_schemas", "public_services", "calendar"}
CONFIDENCE = {"reported", "observed", "confirmed", "uncertain", "conflicting"}
Reference = Annotated[str, Field(min_length=1)]
Timestamp = Annotated[int, Field(ge=0)]
Sha256 = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]


class ObservationContract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, hide_input_in_errors=True)

    @classmethod
    def model_validate_json(cls, json_data: str | bytes | bytearray, **kwargs: Any) -> Self:
        def unique(pairs):
            value = {}
            for key, item in pairs:
                if key in value:
                    raise ValueError("duplicate observation-contract JSON key")
                value[key] = item
            return value

        canonical(json.loads(json_data, object_pairs_hook=unique))
        return super().model_validate_json(json_data, **kwargs)


class ObservationRecord(ObservationContract):
    schema_version: Literal["1.0.0"]
    observation_id: Reference
    report_id: Reference
    actor_id: Reference
    source: Reference
    topic: Reference
    observed_at: Timestamp
    received_at: Timestamp
    location: dict[str, JsonValue] | None
    confidence: Literal["reported", "observed", "confirmed", "uncertain", "conflicting"]
    access_class: Literal["delivered_actor_observation"]
    delivery_channel: Literal["local", "communication"]
    content: dict[str, JsonValue]
    known_ids: list[Reference]

    @model_validator(mode="after")
    def evidence_constraints(self) -> Self:
        if self.received_at < self.observed_at:
            raise ValueError("an observation cannot be received before it was observed")
        if len(self.known_ids) != len(set(self.known_ids)):
            raise ValueError("observation references must be unique")
        canonical(self.model_dump(mode="json"))
        return self


class HypothesisRecord(ObservationContract):
    memory_id: Reference
    actor_id: Reference
    text: Reference
    evidence_ids: list[Reference]
    created_at: Timestamp
    classification: Literal["hypothesis"]


class ObservationProvenance(ObservationContract):
    observation_id: Reference
    report_id: Reference
    received_at: Timestamp
    digest: Sha256


class SnapshotLimits(ObservationContract):
    observations: Annotated[int, Field(gt=0)]
    memories: Annotated[int, Field(ge=0)]


class DecisionInput(ObservationContract):
    schema_version: Literal["1.0.0"]
    actor_id: Reference
    role: Literal["resident", "mayor"]
    time: Timestamp
    actor_self: dict[str, JsonValue] = Field(alias="self")
    static: dict[str, JsonValue]
    observations: list[ObservationRecord]
    memories: list[HypothesisRecord]
    available_actions: list[Reference]
    known_ids: list[Reference]

    @model_validator(mode="after")
    def actor_boundary(self) -> Self:
        if set(self.actor_self) - SELF_FIELDS or set(self.static) - STATIC_FIELDS:
            raise ValueError("decision input contains unsupported self/static fields")
        if self.actor_self.get("id") != self.actor_id or self.actor_self.get("kind") != self.role:
            raise ValueError("decision self identity does not match actor")
        if any(
            obs.actor_id != self.actor_id or obs.received_at > self.time
            for obs in self.observations
        ):
            raise ValueError("observation belongs to another actor or the future")
        if any(
            memory.actor_id != self.actor_id or memory.created_at > self.time
            for memory in self.memories
        ):
            raise ValueError("memory belongs to another actor or the future")
        canonical(self.model_dump(mode="json", by_alias=True))
        return self


class DecisionSnapshot(ObservationContract):
    schema_version: Literal["1.0.0"]
    snapshot_id: Reference
    decision_id: Reference
    actor_id: Reference
    created_at: Timestamp
    expires_at: Timestamp
    server_epoch: Timestamp
    available_actions: list[Reference]
    known_ids: list[Reference]
    input_json: str
    input_digest: Sha256
    provenance: list[ObservationProvenance]
    memory_ids: list[Reference]
    limits: SnapshotLimits

    @model_validator(mode="after")
    def frozen_input_constraints(self) -> Self:
        if self.expires_at <= self.created_at:
            raise ValueError("snapshot decision window must have positive duration")
        visible = DecisionInput.model_validate_json(self.input_json)
        data = visible.model_dump(mode="json", by_alias=True)
        if canonical(data) != self.input_json or digest(data) != self.input_digest:
            raise ValueError("snapshot exact input or digest differs from canonical input")
        if (
            visible.actor_id != self.actor_id
            or visible.time != self.created_at
            or visible.known_ids != self.known_ids
            or visible.available_actions != self.available_actions
        ):
            raise ValueError("snapshot envelope differs from its frozen actor input")
        if any(item.received_at > self.created_at for item in self.provenance):
            raise ValueError("snapshot provenance cannot reference a future delivery")
        provenance = {item.observation_id: item for item in self.provenance}
        if len(provenance) != len(self.provenance):
            raise ValueError("duplicate snapshot observation provenance")
        required = {obs.observation_id for obs in visible.observations}
        required.update(ref for memory in visible.memories for ref in memory.evidence_ids)
        if required != set(provenance):
            raise ValueError("snapshot provenance must cover exactly selected evidence")
        for observation in visible.observations:
            source = provenance[observation.observation_id]
            if (
                source.report_id != observation.report_id
                or source.received_at != observation.received_at
                or source.digest != digest(observation.model_dump(mode="json"))
            ):
                raise ValueError("snapshot provenance differs from exact delivered observation")
        if self.memory_ids != [memory.memory_id for memory in visible.memories]:
            raise ValueError("snapshot memory identities differ from selected memory")
        if len(self.known_ids) != len(set(self.known_ids)) or len(self.available_actions) != len(
            set(self.available_actions)
        ):
            raise ValueError("snapshot targets and action names must be unique")
        if (
            len(visible.observations) > self.limits.observations
            or len(visible.memories) > self.limits.memories
        ):
            raise ValueError("snapshot selection exceeds its recorded bounds")
        return self


def observation_schema() -> dict:
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "urn:ai-autonomy:schema:observation:1.0.0",
        **ObservationRecord.model_json_schema(),
    }


def snapshot_schema() -> dict:
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "urn:ai-autonomy:schema:decision-snapshot:1.0.0",
        **DecisionSnapshot.model_json_schema(),
    }


def decision_input_schema() -> dict:
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "urn:ai-autonomy:schema:decision-input:1.0.0",
        **DecisionInput.model_json_schema(),
    }


def create_report(
    tx,
    source: str,
    recipients: list[str],
    topic: str,
    payload: dict,
    observed_at: int | None = None,
    location: dict | None = None,
    confidence: str = "reported",
    known_ids=(),
    delay: int = 5,
) -> str:
    """Create a historical report and schedule delivery, without granting knowledge."""
    now = tx.state.sim_time
    observed_at = now if observed_at is None else observed_at
    if type(source) is not str or not source or type(topic) is not str or not topic:
        raise ValueError("report source and topic must be nonempty")
    if type(observed_at) is not int or not 0 <= observed_at <= now:
        raise ValueError("observed_at must be a nonnegative time no later than creation")
    if type(delay) is not int or delay <= 0:
        raise ValueError("report delivery requires a positive integer delay")
    if type(recipients) is not list or not recipients or len(recipients) != len(set(recipients)):
        raise ValueError("report recipients must be a nonempty unique list")
    if any(recipient not in tx.state.entities for recipient in recipients):
        raise ValueError("unknown report recipient")
    if confidence not in CONFIDENCE or type(payload) is not dict:
        raise ValueError("invalid report confidence or payload")
    if location is not None and type(location) is not dict:
        raise ValueError("report location must be an object or null")
    refs = list(known_ids)
    if any(type(ref) is not str for ref in refs) or len(refs) != len(set(refs)):
        raise ValueError("known_ids must be unique identifiers")
    permitted = set(tx.state.entities) | set(tx.state.data.get("public_ids", []))
    if any(ref not in permitted for ref in refs):
        raise ValueError("report references an unknown entity")
    canonical({"payload": payload, "location": location})
    report_id = tx.state.add_entity(
        "report",
        source=source,
        recipients=copy.deepcopy(recipients),
        topic=topic,
        payload=copy.deepcopy(payload),
        observed_at=observed_at,
        created_at=now,
        location=copy.deepcopy(location),
        confidence=confidence,
        known_ids=refs,
        delivery={
            recipient: {"status": "pending", "received_at": None} for recipient in recipients
        },
    )
    tx.schedule(now + delay, 4, "observation.deliver", {"report_id": report_id}, "00:delivery")
    tx.emit(
        "report.created",
        {
            "report_id": report_id,
            "source": source,
            "topic": topic,
            "observed_at": observed_at,
            "recipients": recipients,
        },
        entity_refs=(report_id,),
        classification="truth",
    )
    return report_id


def register_observations(engine, map_data: CityMap) -> None:
    """Register channel delivery; geography stays immutable and engine-owned."""
    if not isinstance(map_data, CityMap):
        raise TypeError("observations require validated immutable geography")

    def deliver(tx, payload):
        report_id = payload["report_id"]
        report = tx.state.entities[report_id]
        for actor_id in report["recipients"]:
            if report["delivery"][actor_id]["status"] != "pending":
                continue
            actor = tx.state.entities.get(actor_id)
            channel = (
                "local"
                if actor
                and actor.get("kind") == "resident"
                and report["source"] in {actor_id, "civic_registry"}
                else "communication"
            )
            reason = None
            if not actor or actor.get("removed") or actor.get("available") is not True:
                reason = "recipient_unavailable"
            elif channel == "communication" and not tx.state.data.get(
                "communications_available", True
            ):
                reason = "communication_outage"
            elif actor["kind"] == "mayor" and not tx.state.mayor_available:
                reason = "mayor_unavailable"
            if reason:
                report["delivery"][actor_id] = {
                    "status": "delivery_failed",
                    "received_at": None,
                    "failed_at": tx.state.sim_time,
                    "reason": reason,
                }
                tx.emit(
                    "report.delivery_failed",
                    {"report_id": report_id, "recipient": actor_id, "reason": reason},
                    entity_refs=(report_id, actor_id),
                    classification="truth",
                )
                continue
            observation_id = tx.state.allocate("observation")
            known = set(report["known_ids"]) | {report_id}
            if report["source"] in tx.state.entities:
                known.add(report["source"])
            observation = {
                "schema_version": OBSERVATION_VERSION,
                "observation_id": observation_id,
                "report_id": report_id,
                "actor_id": actor_id,
                "source": report["source"],
                "topic": report["topic"],
                "observed_at": report["observed_at"],
                "received_at": tx.state.sim_time,
                "location": copy.deepcopy(report["location"]),
                "confidence": report["confidence"],
                "access_class": "delivered_actor_observation",
                "delivery_channel": channel,
                "content": copy.deepcopy(report["payload"]),
                "known_ids": sorted(known),
            }
            observation = ObservationRecord.model_validate(observation).model_dump(mode="json")
            tx.state.observations.setdefault(actor_id, []).append(observation)
            report["delivery"][actor_id] = {
                "status": "delivered",
                "received_at": tx.state.sim_time,
                "observation_id": observation_id,
            }
            tx.emit(
                "observation.delivered",
                copy.deepcopy(observation),
                source=report["source"],
                classification="observation",
                entity_refs=(report_id, actor_id),
                correlation_id=observation_id,
            )
            for hook in engine.observation_delivery_hooks:
                hook(tx, actor_id, copy.deepcopy(observation))

    engine.register("observation.deliver", deliver)


def query_records(state, actor_id: str, topic: str | None = None) -> list[dict]:
    """Query only already delivered actor records; this does not discover truth."""
    return copy.deepcopy(
        [
            observation
            for observation in state.observations.get(actor_id, [])
            if topic is None or observation["topic"] == topic
        ]
    )


def record_hypothesis(tx, actor_id: str, text: str, evidence_ids=()) -> str:
    """Retain attributed belief with delivered provenance, never alter world facts."""
    if actor_id not in tx.state.entities or not isinstance(text, str) or not text.strip():
        raise ValueError("hypothesis requires an actor and nonempty attributed text")
    evidence = list(evidence_ids)
    delivered = {obs["observation_id"] for obs in tx.state.observations.get(actor_id, [])}
    if any(ref not in delivered for ref in evidence):
        raise ValueError("memory evidence must have been delivered to this actor")
    memory_id = tx.state.allocate("memory")
    memory = {
        "memory_id": memory_id,
        "actor_id": actor_id,
        "text": text,
        "evidence_ids": evidence,
        "created_at": tx.state.sim_time,
        "classification": "hypothesis",
    }
    memory = HypothesisRecord.model_validate(memory).model_dump(mode="json")
    tx.state.memories.setdefault(actor_id, []).append(memory)
    tx.emit(
        "memory.hypothesis",
        copy.deepcopy(memory),
        source=actor_id,
        classification="hypothesis",
        entity_refs=(actor_id,),
        correlation_id=memory_id,
    )
    return memory_id


def build_snapshot(
    tx,
    actor_id: str,
    available_actions,
    expiry_seconds: int,
    static_context: dict | None = None,
    *,
    observation_limit: int = 64,
    memory_limit: int = 32,
    public_ids: list[str] | None = None,
) -> dict:
    """Freeze only a permitted view; callers receive a detached snapshot record."""
    actor = tx.state.entities.get(actor_id)
    if not actor or actor.get("removed") or actor.get("available") is not True:
        raise ActionRejected("actor_unavailable", "cannot create a decision for unavailable actor")
    if actor.get("kind") not in {"resident", "mayor"}:
        raise ActionRejected(
            "forbidden_actor", "only residents and the mayor have decision snapshots"
        )
    if actor["kind"] == "mayor" and not tx.state.mayor_available:
        raise ActionRejected("mayor_unavailable", "cannot create a decision during server downtime")
    if type(expiry_seconds) is not int or expiry_seconds <= 0:
        raise ValueError("snapshot expiry must be positive integer seconds")
    if type(observation_limit) is not int or observation_limit <= 0:
        raise ValueError("observation limit must be a positive integer")
    if type(memory_limit) is not int or memory_limit < 0:
        raise ValueError("memory limit must be a nonnegative integer")
    actions = list(available_actions)
    if any(type(action) is not str for action in actions) or len(actions) != len(set(actions)):
        raise ValueError("available actions must be unique names")
    static = static_context or {}
    if type(static) is not dict or set(static) - STATIC_FIELDS:
        raise ValueError("static context contains unsupported or privileged fields")
    canonical(static)
    delivered = tx.state.observations.get(actor_id, [])
    by_id = {obs["observation_id"]: obs for obs in delivered}
    observations = copy.deepcopy(delivered[-observation_limit:])
    memories = [
        copy.deepcopy(memory)
        for memory in (tx.state.memories.get(actor_id, [])[-memory_limit:] if memory_limit else [])
        if all(ref in by_id for ref in memory["evidence_ids"])
    ]
    evidence = {obs["observation_id"] for obs in observations}
    evidence.update(ref for memory in memories for ref in memory["evidence_ids"])
    public = tx.state.data.get("public_ids", [])
    if public_ids is not None:
        if not set(public_ids) <= set(public):
            raise ValueError("selected public targets exceed the permitted public records")
        public = public_ids
    known = {actor_id, *public}
    for observation_id in sorted(evidence):
        known.update(by_id[observation_id]["known_ids"])
    snapshot_id = tx.state.allocate("snapshot")
    decision_id = tx.state.allocate("decision")
    visible = {
        "schema_version": OBSERVATION_VERSION,
        "actor_id": actor_id,
        "role": actor["kind"],
        "time": tx.state.sim_time,
        "self": {key: copy.deepcopy(value) for key, value in actor.items() if key in SELF_FIELDS},
        "static": copy.deepcopy(static),
        "observations": observations,
        "memories": memories,
        "available_actions": actions,
        "known_ids": sorted(known),
    }
    if actor["kind"] == "resident" and actor.get("activity", {}).get("type") == "travel":
        visible["self"]["position"] = leg_position(actor["activity"], tx.state.sim_time)
        visible["self"]["activity"].pop("entry_exits", None)
    snapshot = {
        "schema_version": OBSERVATION_VERSION,
        "snapshot_id": snapshot_id,
        "decision_id": decision_id,
        "actor_id": actor_id,
        "created_at": tx.state.sim_time,
        "expires_at": tx.state.sim_time + expiry_seconds,
        "server_epoch": tx.state.server_epoch,
        "available_actions": actions,
        "known_ids": sorted(known),
        "input_json": canonical(visible),
        "input_digest": digest(visible),
        "provenance": [
            {
                "observation_id": oid,
                "report_id": by_id[oid]["report_id"],
                "received_at": by_id[oid]["received_at"],
                "digest": digest(by_id[oid]),
            }
            for oid in sorted(evidence)
        ],
        "memory_ids": [memory["memory_id"] for memory in memories],
        "limits": {"observations": observation_limit, "memories": memory_limit},
    }
    snapshot = DecisionSnapshot.model_validate(snapshot).model_dump(mode="json")
    tx.state.snapshots[snapshot_id] = copy.deepcopy(snapshot)
    tx.emit(
        "decision.snapshot",
        copy.deepcopy(snapshot),
        source=actor_id,
        classification="observation",
        entity_refs=(actor_id,),
        correlation_id=decision_id,
    )
    return copy.deepcopy(snapshot)


def _position(city: CityMap, entity: dict) -> Point | None:
    if isinstance(entity.get("position"), dict):
        return Point.model_validate(entity["position"])
    return next((node.position for node in city.nodes if node.id == entity.get("node_id")), None)


def detect_incident(
    tx,
    city: CityMap,
    incident_id: str,
    *,
    witness_id: str | None = None,
    camera_id: str | None = None,
    recipients: list[str] | None = None,
    delay: int = 5,
    witness_radius_meters: float | None = None,
) -> str | None:
    """Detect local symptoms using a real witness or operational camera only."""
    incident = tx.state.entities.get(incident_id)
    if not incident or incident.get("kind") != "incident" or incident.get("removed"):
        raise ValueError("detection requires a live incident")
    if (witness_id is None) == (camera_id is None):
        raise ValueError("supply exactly one witness or camera source")
    point = _position(city, incident)
    if point is None:
        raise ValueError("incident has no map location")
    if witness_radius_meters is None:
        settings = tx.state.data.get("hazards", {}).get("settings", {})
        witness_radius_meters = settings.get("witness_radius_meters", 120)
    if (
        not isinstance(witness_radius_meters, (int, float))
        or isinstance(witness_radius_meters, bool)
        or not math.isfinite(witness_radius_meters)
        or witness_radius_meters <= 0
    ):
        raise ValueError("witness radius must be positive and finite")
    source = witness_id or camera_id
    if witness_id is not None:
        witness = tx.state.entities.get(witness_id)
        if (
            not witness
            or witness.get("kind") != "resident"
            or witness.get("removed")
            or witness.get("available") is not True
        ):
            return None
        location = resident_position(city, tx.state, witness_id, tx.state.sim_time)
        if math.hypot(location["x"] - point.x, location["z"] - point.z) > witness_radius_meters:
            return None
    else:
        bindings = tx.state.data.get("map_bindings", {})
        runtime_id = camera_id if camera_id in tx.state.entities else bindings.get(camera_id)
        runtime_camera = tx.state.entities.get(runtime_id, {})
        local_camera = runtime_camera.get("map_id", camera_id)
        inverse = {value: key for key, value in bindings.items()}
        disabled = {
            inverse.get(item, item) for item in tx.state.data.get("disabled_camera_ids", [])
        }
        failed = {
            inverse.get(item, item) for item in tx.state.data.get("unavailable_infrastructure", [])
        }
        if (
            local_camera in disabled
            or runtime_camera.get("removed")
            or runtime_camera.get("available") is False
        ):
            return None
        if not camera_covers(city, local_camera, point, unavailable_providers=failed):
            return None
        source = bindings.get(local_camera, camera_id)
    category = incident.get("incident_type", incident.get("category", "unknown_incident"))
    symptoms = incident.get("visible_symptoms")
    if camera_id is not None and category in {"gas_leak", "communications_outage"}:
        symptoms = incident.get("camera_visible_symptoms")
        if not symptoms:
            return None
    if symptoms is None:
        symptoms = {
            "gas_leak": ["unusual odor"],
            "power_outage": ["loss of electrical service"],
            "communications_outage": ["loss of communications service"],
            "crime": ["observed threatening or unlawful activity"],
            "fire": ["smoke or flames"],
            "medical": ["person appears injured or unwell"],
        }.get(category, ["visible disruption"])
    utility = category in {"gas_leak", "power_outage", "communications_outage"}
    topic = "infrastructure_symptom" if utility else "incident_report"
    content = {"symptoms": copy.deepcopy(symptoms), "severity": incident.get("severity", "unknown")}
    if not utility:
        content["incident_type"] = category
    if recipients is None:
        recipients = [
            entity["id"]
            for entity in tx.state.entities.values()
            if entity["kind"] in {"mayor", "dispatch"} and not entity.get("removed")
        ]
        if witness_id is not None and witness_id not in recipients:
            recipients.append(witness_id)
    if not recipients:
        return None
    report_id = create_report(
        tx,
        source,
        recipients,
        topic,
        content,
        location={"node_id": incident.get("node_id"), "position": point.model_dump()},
        confidence="observed",
        known_ids=(incident_id,),
        delay=delay,
    )
    tx.emit(
        "incident.detected",
        {"incident_id": incident_id, "source": source, "report_id": report_id},
        entity_refs=(incident_id, report_id),
        classification="truth",
    )
    return report_id


def snapshot_input(snapshot: dict) -> dict[str, Any]:
    """Decode exact recorded input for rule/inference drivers without world access."""
    validated = DecisionSnapshot.model_validate(snapshot)
    return json.loads(validated.input_json)
