"""Spatial environmental events with one consequence path for every origin."""

from __future__ import annotations

import copy
import math
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .audit import digest
from .geography import CityMap, Point, map_envelope
from .infrastructure import add_damage
from .movement import point_along, resident_position, road_geometry
from .observations import detect_incident
from .runtime import Settings

HAZARD_VERSION = "hazards-1.0.0"
HAZARD_KINDS = (
    "earthquake",
    "storm",
    "snowstorm",
    "heavy_rain",
    "hurricane",
    "power_outage",
    "gas_leak",
)


class HazardCommand(Settings):
    schema_version: Literal["1.0.0"] = "1.0.0"
    hazard_kind: Literal[
        "earthquake", "storm", "snowstorm", "heavy_rain", "hurricane", "power_outage", "gas_leak"
    ]
    onset: Annotated[int, Field(ge=0)]
    duration_seconds: Annotated[int, Field(gt=0, le=2_592_000)]
    severity: Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)]
    center: Point
    radius_meters: Annotated[float, Field(gt=0, le=10_000, allow_inf_nan=False)]


class HazardSettings(Settings):
    check_seconds: Annotated[int, Field(gt=0)] = 3600
    progress_seconds: Annotated[int, Field(gt=0)] = 30
    autonomous_probability_per_check: Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)] = (
        0.02
    )
    minimum_duration_seconds: Annotated[int, Field(gt=0)] = 120
    maximum_duration_seconds: Annotated[int, Field(gt=0, le=2_592_000)] = 900
    minimum_radius_meters: Annotated[float, Field(gt=0, le=10_000, allow_inf_nan=False)] = 200.0
    maximum_radius_meters: Annotated[float, Field(gt=0, le=10_000, allow_inf_nan=False)] = 700.0
    witness_radius_meters: Annotated[float, Field(gt=0, allow_inf_nan=False)] = 120.0
    report_delay_seconds: Annotated[int, Field(gt=0)] = 5

    @model_validator(mode="after")
    def coherent_ranges(self):
        if self.minimum_duration_seconds > self.maximum_duration_seconds:
            raise ValueError("minimum duration exceeds maximum")
        if self.minimum_radius_meters > self.maximum_radius_meters:
            raise ValueError("minimum radius exceeds maximum")
        return self


def validate_hazard_area(command: HazardCommand, city: CityMap) -> None:
    """Admission validates the actual map envelope, never entity-target powers."""
    if not map_envelope(city).covers(command.center):
        raise ValueError("hazard center lies outside the map envelope")


def schedule_hazard(tx, command: HazardCommand, origin: str = "scenario") -> str:
    """Internal scenario/seed path; operator admission uses inject_hazard."""
    command = HazardCommand.model_validate_json(command.model_dump_json())
    if origin not in {"scenario", "seeded", "operator", "replay"}:
        raise ValueError("unknown environmental origin")
    if command.onset <= tx.state.sim_time:
        raise ValueError(f"onset closed; next_valid_time={tx.state.sim_time + 1}")
    return tx.schedule(
        command.onset,
        2,
        "hazard.onset",
        {"command": command.model_dump(mode="json"), "origin": origin},
        "10:hazard:" + digest(command.model_dump(mode="json")),
    )


def inject_hazard(engine, command: HazardCommand | dict) -> str:
    """The production environmental capability exposes only this closed schema."""
    if isinstance(command, HazardCommand):
        command = HazardCommand.model_validate_json(command.model_dump_json())
    else:
        command = HazardCommand.model_validate(command)
    if engine._state.lifecycle not in {"running", "paused"} or engine._stepping:
        raise ValueError("environmental injection requires a completed active boundary")
    validate_hazard_area(command, engine.hazard_city)
    if command.onset <= engine.now:
        raise ValueError(f"onset closed; next_valid_time={engine.now + 1}")
    engine.record_input("hazard", command.model_dump(mode="json"))

    def admit(tx):
        scheduled_id = schedule_hazard(tx, command, "operator")
        tx.emit(
            "hazard.admitted",
            {"command": command.model_dump(mode="json"), "scheduled_id": scheduled_id},
            classification="operator_input",
        )
        return scheduled_id

    return engine.transact(
        "hazard.admitted",
        admit,
        check_removal=False,
        allow_paused=True,
    )


def initialize_hazards(tx, settings: HazardSettings) -> None:
    if tx.state.lifecycle != "initializing" or "hazards" in tx.state.data:
        raise ValueError("hazards initialize once before startup")
    tx.state.data["hazards"] = {
        "version": HAZARD_VERSION,
        "settings": settings.model_dump(mode="json"),
        "ids": [],
    }
    tx.schedule(settings.check_seconds, 2, "hazard.autonomous", {}, "00:hazard:seeded")
    tx.emit("hazard.initialized", copy.deepcopy(tx.state.data["hazards"]))


def register_hazards(engine, city: CityMap, settings: HazardSettings) -> None:
    engine.hazard_city = city
    nodes = {node.id: node.position.model_dump() for node in city.nodes}
    road_centers = {
        road.id: point_along(road_geometry(city, road, road.start), 0.5)
        for road in city.roads
    }

    def position(state, entity):
        if entity["kind"] == "resident":
            return resident_position(city, state, entity["id"], state.sim_time)
        return (
            entity.get("position")
            or road_centers.get(entity.get("map_id"))
            or nodes.get(entity.get("node_id"))
        )

    def exposure(state, entity, hazard):
        point = position(state, entity)
        if point is None:
            return 0.0
        center = hazard["center"]
        distance = math.hypot(point["x"] - center["x"], point["z"] - center["z"])
        return max(0.0, 1 - distance / hazard["radius_meters"]) * hazard["severity"]

    def refresh(tx):
        callback = getattr(engine, "infrastructure_refresh", None)
        if callback is None:
            raise ValueError("hazards require the infrastructure dependency model")
        callback(tx)

    def detect(tx, incident_id):
        # Exposure is physical truth. Knowledge requires a real local observer;
        # neither creating an incident nor origin metadata delivers a report.
        for resident in list(tx.state.entities.values()):
            if (
                resident["kind"] == "resident"
                and not resident.get("removed")
                and detect_incident(
                    tx,
                    city,
                    incident_id,
                    witness_id=resident["id"],
                    delay=settings.report_delay_seconds,
                )
            ):
                break
        for camera in city.cameras:
            if detect_incident(
                tx, city, incident_id, camera_id=camera.id, delay=settings.report_delay_seconds
            ):
                break

    def incident(tx, hazard, target, kind, symptoms, *, failure=False, affected=None):
        iid = tx.state.add_entity(
            "incident",
            incident_type=kind,
            severity=max(1, min(3, math.ceil(hazard["severity"] * 3))),
            status="active",
            node_id=target["node_id"],
            position=position(tx.state, target),
            visible_symptoms=symptoms,
            engine_cause=hazard["engine_cause"],
            injection_origin=hazard["origin"],
            suspected_causes=[],
            confirmed_cause=None,
            hazard_id=hazard["id"],
            infrastructure_target_id=target["id"] if failure else None,
            failure_source_id=hazard["id"] if failure else None,
            affected_resident_id=affected,
            created_at=tx.state.sim_time,
        )
        hazard["incident_ids"].append(iid)
        tx.emit(
            "hazard.incident_created",
            copy.deepcopy(tx.state.entities[iid]),
            entity_refs=(hazard["id"], iid, target["id"]),
        )
        return iid

    def temporary(tx, hazard):
        kind = hazard["hazard_kind"]
        resilience = min(0.5, max(0, tx.state.data.get("resilience_points", 0)) / 100)
        exposed = []
        for entity in tx.state.entities.values():
            if entity.get("removed") or entity["kind"] not in {
                "building",
                "road",
                "camera",
                "unit",
            }:
                continue
            level = exposure(tx.state, entity, hazard)
            if level <= 0:
                continue
            exposed.append(entity["id"])
            if kind in {"power_outage", "gas_leak"}:
                continue
            effect = {"exposure": round(level, 6)}
            if entity["kind"] == "building":
                protected = level * (1 - resilience)
                coastal = entity.get("coastal", False)
                water = max(
                    0,
                    protected * (7 if kind == "hurricane" and coastal else 5)
                    - entity.get("elevation_meters", 0),
                )
                if kind == "earthquake":
                    effect["access_blocked"] = protected >= 0.85
                elif kind == "storm":
                    effect.update(power_failed=protected >= 0.55, access_blocked=protected >= 0.8)
                elif kind == "snowstorm":
                    effect["access_blocked"] = protected >= 0.85
                elif kind in {"heavy_rain", "hurricane"}:
                    effect.update(flood_depth_meters=round(water, 6), access_blocked=water >= 0.5)
                    if kind == "hurricane":
                        effect["power_failed"] = protected >= 0.5
                        effect["access_blocked"] |= protected >= 0.85
                entity.setdefault("impairments", {})[hazard["id"]] = effect
            elif entity["kind"] == "road":
                multiplier = 1 + level * (4 if kind == "snowstorm" else 1)
                threshold = {
                    "earthquake": 0.75,
                    "storm": 0.8,
                    "snowstorm": 0.85,
                    "heavy_rain": 0.65,
                    "hurricane": 0.6,
                }.get(kind)
                effect.update(
                    travel_multiplier=round(multiplier, 6),
                    blocked=threshold is not None and level >= threshold,
                )
                entity.setdefault("impairments", {})[hazard["id"]] = effect
            elif entity["kind"] in {"camera", "unit"}:
                # Severe snow restricts service capacity; wind/debris can also
                # suspend an exposed camera or crew without removing the entity.
                effect["disabled"] = (
                    kind in {"snowstorm", "hurricane", "earthquake"} and level >= 0.85
                )
                entity.setdefault("impairments", {})[hazard["id"]] = effect
        hazard["exposed_ids"] = sorted(exposed)

    def damage(tx, hazard, *, fraction, onset=False):
        kind = hazard["hazard_kind"]
        resilience = min(0.5, max(0, tx.state.data.get("resilience_points", 0)) / 100)
        incident_ids = []
        resident_exposure = {}
        for entity in list(tx.state.entities.values()):
            if entity.get("removed"):
                continue
            level = exposure(tx.state, entity, hazard)
            if level <= 0:
                continue
            if entity["kind"] == "resident":
                resident_exposure[entity["id"]] = level
            protected = level * (1 - resilience)
            if entity["kind"] == "building":
                amount = 0.0
                if kind == "earthquake" and onset:
                    amount = 90 * protected
                elif kind == "storm":
                    amount = 8 * protected * fraction
                elif kind == "hurricane":
                    amount = (35 + (20 if entity.get("coastal") else 0)) * protected * fraction
                elif kind == "heavy_rain":
                    water = max(0, 5 * protected - entity.get("elevation_meters", 0))
                    amount = water * 8 * fraction
                if amount > 0:
                    add_damage(tx, entity["id"], amount, hazard["id"])
                if (
                    onset
                    and kind == "earthquake"
                    and protected >= 0.6
                    and entity.get("building_type") in {"power", "communications", "gas"}
                ):
                    service = entity["building_type"]
                    entity.setdefault("persistent_faults", {})[hazard["id"]] = {
                        service + "_failed": True
                    }
                    category, symptom = {
                        "gas": ("gas_leak", "unusual odor"),
                        "power": ("power_outage", "loss of electrical service"),
                        "communications": (
                            "communications_outage",
                            "loss of communications service",
                        ),
                    }[service]
                    incident_ids.append(
                        incident(
                            tx,
                            hazard,
                            entity,
                            category,
                            [symptom],
                            failure=True,
                        )
                    )
            elif entity["kind"] == "resident" and entity.get("available"):
                harm = (
                    28 * protected
                    if kind == "earthquake" and onset
                    else (12 * protected * fraction if kind in {"hurricane", "heavy_rain"} else 0)
                )
                if harm > 0:
                    before = entity.get("health", 100)
                    entity["health"] = max(0.0, before - harm)
                    entity.setdefault("experience", {})["disaster"] = min(
                        entity.get("experience", {}).get("disaster", 0), -min(30, harm * 3)
                    )
                    if entity["health"] == 0:
                        entity["available"] = False
                    tx.emit(
                        "hazard.injury",
                        {
                            "resident_id": entity["id"],
                            "hazard_id": hazard["id"],
                            "before": before,
                            "after": entity["health"],
                        },
                        entity_refs=(entity["id"], hazard["id"]),
                    )
                    if onset or not hazard.get("injury_report_created"):
                        incident_ids.append(
                            incident(
                                tx,
                                hazard,
                                entity,
                                "medical",
                                ["person appears injured"],
                                affected=entity["id"],
                            )
                        )
                        hazard["injury_report_created"] = True
        hazard["exposed_ids"] = sorted([*hazard["exposed_ids"], *resident_exposure])
        tx.emit(
            "hazard.resident_exposure",
            {"hazard_id": hazard["id"], "levels": resident_exposure},
            entity_refs=(hazard["id"], *resident_exposure),
        )
        return incident_ids

    def fail_utility(tx, hazard):
        service = "power" if hazard["hazard_kind"] == "power_outage" else "gas"
        candidates = [
            e
            for e in tx.state.entities.values()
            if e["kind"] == "building" and not e.get("removed") and exposure(tx.state, e, hazard) > 0
        ]
        preferred = [e for e in candidates if e.get("building_type") == service]
        if not candidates:
            return []
        target = min(preferred or candidates, key=lambda e: (-exposure(tx.state, e, hazard), e["id"]))
        target.setdefault("persistent_faults", {})[hazard["id"]] = {service + "_failed": True}
        hazard["failure_target_id"] = target["id"]
        return [
            incident(
                tx,
                hazard,
                target,
                hazard["hazard_kind"],
                ["loss of electrical service"] if service == "power" else ["unusual odor"],
                failure=True,
            )
        ]

    def secondary(tx, hazard):
        target = tx.state.entities.get(hazard.get("failure_target_id"))
        if (
            hazard["hazard_kind"] != "gas_leak"
            or not target
            or hazard.get("secondary_created")
            or hazard["severity"] < 0.6
        ):
            return []
        if hazard["id"] not in target.get("persistent_faults", {}):
            return []
        hazard["secondary_created"] = True
        add_damage(tx, target["id"], hazard["severity"] * 30, hazard["id"])
        return [incident(tx, hazard, target, "fire", ["smoke and flames near gas equipment"])]

    def onset(tx, payload):
        command = HazardCommand.model_validate(payload["command"])
        validate_hazard_area(command, city)
        hid = tx.state.add_entity(
            "hazard",
            **command.model_dump(mode="json", exclude={"schema_version"}),
            origin=payload["origin"],
            engine_cause={
                "power_outage": "distribution_equipment_fault",
                "gas_leak": "gas_pipe_fault",
            }.get(command.hazard_kind, command.hazard_kind),
            status="active",
            progress=0.0,
            last_progress_at=tx.state.sim_time,
            ends_at=command.onset + command.duration_seconds,
            incident_ids=[],
            exposed_ids=[],
        )
        hazard = tx.state.entities[hid]
        tx.state.data["hazards"]["ids"].append(hid)
        temporary(tx, hazard)
        incident_ids = damage(tx, hazard, fraction=0, onset=True)
        if command.hazard_kind in {"power_outage", "gas_leak"}:
            incident_ids.extend(fail_utility(tx, hazard))
        refresh(tx)
        for iid in incident_ids:
            detect(tx, iid)
        tx.emit("hazard.started", copy.deepcopy(hazard), entity_refs=(hid,))
        tx.schedule(
            min(hazard["ends_at"], tx.state.sim_time + settings.progress_seconds),
            2,
            "hazard.progress",
            {"hazard_id": hid},
            "20:hazard:" + hid,
        )

    def progress(tx, payload):
        hazard = tx.state.entities[payload["hazard_id"]]
        if hazard["status"] != "active":
            return
        elapsed = tx.state.sim_time - hazard["last_progress_at"]
        fraction = elapsed / hazard["duration_seconds"]
        hazard["last_progress_at"] = tx.state.sim_time
        hazard["progress"] = min(
            1.0, (tx.state.sim_time - hazard["onset"]) / hazard["duration_seconds"]
        )
        temporary(tx, hazard)
        incident_ids = damage(tx, hazard, fraction=fraction)
        if hazard["progress"] >= 0.5:
            incident_ids.extend(secondary(tx, hazard))
        if tx.state.sim_time >= hazard["ends_at"]:
            hazard.update(status="ended", ended_at=tx.state.sim_time)
            for entity in tx.state.entities.values():
                entity.get("impairments", {}).pop(hazard["id"], None)
        refresh(tx)
        for iid in incident_ids:
            detect(tx, iid)
        tx.emit(
            "hazard.ended" if hazard["status"] == "ended" else "hazard.progress",
            {
                "hazard_id": hazard["id"],
                "progress": hazard["progress"],
                "exposed_ids": hazard["exposed_ids"],
            },
            entity_refs=(hazard["id"],),
        )
        if hazard["status"] == "active":
            tx.schedule(
                min(hazard["ends_at"], tx.state.sim_time + settings.progress_seconds),
                2,
                "hazard.progress",
                payload,
                "20:hazard:" + hazard["id"],
            )

    def autonomous(tx, payload):
        chance = tx.state.random("hazards.occurrence")
        active = sum(
            tx.state.entities[hid]["status"] == "active" for hid in tx.state.data["hazards"]["ids"]
        )
        if chance < settings.autonomous_probability_per_check and active < 8:
            choice = tx.state.random("hazards.category")
            node = city.nodes[int(tx.state.random("hazards.area") * len(city.nodes))]
            command = HazardCommand(
                hazard_kind=HAZARD_KINDS[int(choice * len(HAZARD_KINDS))],
                onset=tx.state.sim_time + 1,
                duration_seconds=settings.minimum_duration_seconds
                + int(
                    tx.state.random("hazards.duration")
                    * (settings.maximum_duration_seconds - settings.minimum_duration_seconds + 1)
                ),
                severity=0.25 + tx.state.random("hazards.severity") * 0.75,
                center=node.position,
                radius_meters=settings.minimum_radius_meters
                + tx.state.random("hazards.radius")
                * (settings.maximum_radius_meters - settings.minimum_radius_meters),
            )
            schedule_hazard(tx, command, "seeded")
        tx.schedule(
            tx.state.sim_time + settings.check_seconds,
            2,
            "hazard.autonomous",
            {},
            "00:hazard:seeded",
        )

    engine.register("hazard.onset", onset)
    engine.register("hazard.progress", progress)
    engine.register("hazard.autonomous", autonomous)
