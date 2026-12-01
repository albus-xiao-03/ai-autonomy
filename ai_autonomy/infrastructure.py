"""Infrastructure dependency effects, physical server availability and funded crews."""

from __future__ import annotations

import copy
import math
from typing import Annotated

from pydantic import Field, model_validator

from .city import blocked_roads, route_costs
from .finance import available_funds, pay, reserve, treasury
from .geography import CityMap, shortest_route
from .observations import create_report
from .runtime import Settings

INFRASTRUCTURE_VERSION = "infrastructure-1.0.0"


class InfrastructureSettings(Settings):
    check_seconds: Annotated[int, Field(gt=0)] = 30
    crew_capacity: Annotated[int, Field(gt=0)] = 2
    repair_work_seconds: Annotated[int, Field(gt=0)] = 300
    repair_cost_cents: Annotated[int, Field(gt=0)] = 100_000
    preauthorized_budget_cents: Annotated[int, Field(ge=0)] = 500_000
    backup_capacity_seconds: Annotated[int, Field(ge=0)] = 120
    backup_cost_cents: Annotated[int, Field(ge=0)] = 50_000
    crew_speed_meters_per_second: Annotated[float, Field(gt=0, allow_inf_nan=False)] = 8.0
    structure_failure_damage: Annotated[float, Field(gt=0, le=100, allow_inf_nan=False)] = 80.0
    report_delay_seconds: Annotated[int, Field(gt=0)] = 5

    @model_validator(mode="after")
    def backup_has_cost(self):
        if self.backup_capacity_seconds and not self.backup_cost_cents:
            raise ValueError("positive backup capacity requires positive purchase funding")
        return self


def add_damage(tx, entity_id: str, amount: float, source_id: str) -> None:
    if type(amount) not in {int, float} or not math.isfinite(amount) or amount < 0 or not source_id:
        raise ValueError("damage requires nonnegative finite amount and a source")
    entity = tx.state.entities[entity_id]
    components = entity.setdefault("damage_sources", {})
    expected = min(100, sum(components.values()))
    if entity.get("damage", 0) > expected:
        components["unattributed_prior_damage"] = (
            components.get("unattributed_prior_damage", 0) + entity["damage"] - expected
        )
    components[source_id] = round(components.get(source_id, 0) + amount, 6)
    before = entity.get("damage", 0)
    entity["damage"] = min(100.0, sum(components.values()))
    tx.emit(
        "infrastructure.damage",
        {
            "entity_id": entity_id,
            "source_id": source_id,
            "amount": amount,
            "before": before,
            "after": entity["damage"],
        },
        entity_refs=(entity_id,),
    )


def initialize_infrastructure(tx, city: CityMap, settings: InfrastructureSettings) -> None:
    if tx.state.lifecycle != "initializing" or "infrastructure" in tx.state.data:
        raise ValueError("infrastructure initializes once after treasury and geography")
    treasury(tx.state)
    backup = 0
    if settings.backup_capacity_seconds and settings.backup_cost_cents <= available_funds(tx.state):
        if settings.backup_cost_cents == 0:
            raise ValueError("positive backup capacity must have positive funding cost")
        pay(tx, settings.backup_cost_cents, "server.backup_purchase", tx.state.data["server_id"])
        backup = settings.backup_capacity_seconds
    commitment_id = tx.state.allocate("repair_budget")
    budget = min(settings.preauthorized_budget_cents, available_funds(tx.state))
    reserve(tx, commitment_id, budget, "infrastructure.preauthorized_recovery")
    depot = next(
        (b for b in city.buildings if b.id == "public-works"),
        next(b for b in city.buildings if b.kind == "civic"),
    )
    department_id = tx.state.add_entity(
        "department",
        name="Independent infrastructure recovery",
        available=True,
        node_id=depot.node_id,
        position=depot.position.model_dump(),
        crew_capacity=settings.crew_capacity,
    )
    tx.state.data["infrastructure"] = {
        "version": INFRASTRUCTURE_VERSION,
        "settings": settings.model_dump(mode="json"),
        "department_id": department_id,
        "budget_commitment_id": commitment_id,
        "initial_budget_cents": budget,
        "backup_capacity_seconds": backup,
        "backup_remaining_seconds": backup,
        "backup_last_at": tx.state.sim_time,
        "backup_drawing": False,
        "repair_ids": [],
        "unfunded_targets": [],
        "server_status": "online",
    }
    for entity in tx.state.entities.values():
        if entity["kind"] in {"building", "camera", "unit", "road"}:
            entity.setdefault("impairments", {})
            entity.setdefault("persistent_faults", {})
            entity.setdefault("base_available", entity.get("available", True))
        if entity["kind"] == "road":
            entity.setdefault("base_blocked_by", list(entity.get("blocked_by", [])))
    tx.schedule(settings.check_seconds, 3, "infrastructure.check", {}, "15:infrastructure")
    tx.emit(
        "infrastructure.initialized",
        copy.deepcopy(tx.state.data["infrastructure"]),
        entity_refs=(department_id, tx.state.data["server_id"]),
    )


def register_infrastructure(engine, city: CityMap, settings: InfrastructureSettings) -> None:
    def refresh(tx):
        data = tx.state.data.get("infrastructure")
        if data is None:
            return
        now = tx.state.sim_time
        previous = tx.state.mayor_available
        bindings = tx.state.data["map_bindings"]
        buildings = [
            entity for entity in tx.state.entities.values() if entity["kind"] == "building"
        ]
        utilities = {service: [] for service in ("power", "communications", "gas")}
        physical = {}
        for building in buildings:
            effects = list(building.get("impairments", {}).values()) + list(
                building.get("persistent_faults", {}).values()
            )
            structure = (
                not building.get("removed")
                and building.get("damage", 0) < settings.structure_failure_damage
            )
            physical_access = not building.get("removed") and not any(
                effect.get("access_blocked", False) for effect in effects
            )
            # Public demolition closure does not make a funded crew lose its own
            # physical access. Independent hazard/civic obstructions still do.
            building["civic_entry_access"] = (
                structure and physical_access and not bool(building.get("public_closed"))
            )
            building["crew_access"] = physical_access and not building.get(
                "civic_access_blocked", False
            )
            building["access"] = building["civic_entry_access"] and not building.get(
                "civic_access_blocked", False
            )
            building["available"] = (
                structure and building["access"] and building.get("base_available", True)
            )
            physical[building["id"]] = {
                "structure": structure,
                "power": not any(e.get("power_failed", False) for e in effects),
                "communications": not any(e.get("communications_failed", False) for e in effects),
                "gas": not any(e.get("gas_failed", False) for e in effects),
            }
            if building.get("building_type") in utilities:
                utilities[building["building_type"]].append(building["id"])
        # Fixed point on the validated acyclic utility graph. Service flags are
        # separate from public access and from persistent physical structure.
        for building in buildings:
            own = physical[building["id"]]
            for service in utilities:
                building[service] = own[service] and own["structure"]
        for _ in range(len(buildings) + 1):
            changed = False
            for edge in city.dependencies:
                provider = tx.state.entities[bindings[edge.provider_id]]
                consumer = tx.state.entities[bindings[edge.consumer_id]]
                if consumer["kind"] != "building":
                    continue
                powered = provider.get("power", False)
                available = (
                    not provider.get("removed")
                    and provider.get("damage", 0) < settings.structure_failure_damage
                    and provider.get(edge.service, False)
                    and (powered if edge.service != "power" else True)
                )
                if not available and consumer.get(edge.service, True):
                    consumer[edge.service] = False
                    changed = True
            if not changed:
                break
        # New construction binds to the current city utilities without changing
        # immutable geography; a missing utility never gives it free service.
        for building in buildings:
            if building.get("constructed_by"):
                for service, provider_ids in utilities.items():
                    building[service] = physical[building["id"]][service] and any(
                        tx.state.entities[pid].get(service, False) for pid in provider_ids
                    )
        failed = []
        for service, provider_ids in utilities.items():
            failed.extend(
                pid for pid in provider_ids if not tx.state.entities[pid].get(service, False)
            )
        tx.state.data["unavailable_infrastructure"] = sorted(set(failed))
        tx.state.data["communications_available"] = bool(utilities["communications"]) and any(
            tx.state.entities[uid].get("communications", False)
            and tx.state.entities[uid].get("power", False)
            for uid in utilities["communications"]
        )
        disabled = []
        for camera in city.cameras:
            entity = tx.state.entities[bindings[camera.id]]
            effects = list(entity.get("impairments", {}).values()) + list(
                entity.get("persistent_faults", {}).values()
            )
            providers = [
                tx.state.entities[bindings[edge.provider_id]]
                for edge in city.dependencies
                if edge.consumer_id == camera.id
            ]
            entity["available"] = (
                not entity.get("removed")
                and entity.get("base_available", True)
                and not any(e.get("disabled", False) for e in effects)
                and all(
                    provider.get("power", False)
                    and (
                        provider.get("communications", True)
                        if provider.get("building_type") == "communications"
                        else True
                    )
                    for provider in providers
                )
            )
            if not entity["available"]:
                disabled.append(entity["id"])
        tx.state.data["disabled_camera_ids"] = disabled
        for entity in tx.state.entities.values():
            if entity["kind"] == "road":
                effects = entity.get("impairments", {})
                entity["blocked_by"] = sorted(
                    set(entity.get("base_blocked_by", []))
                    | {source for source, effect in effects.items() if effect.get("blocked", False)}
                )
                entity["travel_multiplier"] = max(
                    [1.0, *[effect.get("travel_multiplier", 1.0) for effect in effects.values()]]
                )
                entity["available"] = not entity.get("removed") and not entity["blocked_by"]
            elif entity["kind"] == "unit":
                effects = list(entity.get("impairments", {}).values())
                entity["available"] = (
                    not entity.get("removed")
                    and entity.get("base_available", True)
                    and not any(effect.get("disabled", False) for effect in effects)
                )
        server = tx.state.entities[tx.state.data["server_id"]]
        elapsed = max(0, now - data["backup_last_at"])
        if data["backup_drawing"]:
            data["backup_remaining_seconds"] = max(0, data["backup_remaining_seconds"] - elapsed)
        data["backup_last_at"] = now
        own_effects = list(server.get("impairments", {}).values()) + list(
            server.get("persistent_faults", {}).values()
        )
        explicit_power_failure = any(e.get("backup_disabled", False) for e in own_effects)
        power = server.get("power", False)
        backup = not power and data["backup_remaining_seconds"] > 0 and not explicit_power_failure
        data["backup_drawing"] = backup
        if backup and not any(
            task["kind"] == "infrastructure.backup_expiry" for task in tx.state.queue
        ):
            tx.schedule(
                now + data["backup_remaining_seconds"],
                2,
                "infrastructure.backup_expiry",
                {},
                "90:backup",
            )
        structural = (
            not server.get("removed")
            and server.get("damage", 0) < settings.structure_failure_damage
        )
        operational = (
            structural
            and (power or backup)
            and server.get("communications", False)
            and not server.get("public_closed")
        )
        tx.state.mayor_available = bool(operational)
        mayor = tx.state.entities[tx.state.data["mayor_id"]]
        mayor["available"] = bool(operational)
        status = (
            "offline"
            if not operational
            else (
                "backup"
                if backup
                else ("access_degraded" if not server.get("crew_access", True) else "online")
            )
        )
        if previous and not operational:
            tx.state.server_epoch += 1
        if data["server_status"] != status or previous != operational:
            data["server_status"] = status
            tx.emit(
                "server.availability",
                {
                    "available": operational,
                    "status": status,
                    "power": power,
                    "communications": server.get("communications", False),
                    "structure": structural,
                    "crew_access": server.get("crew_access", False),
                    "backup_remaining_seconds": data["backup_remaining_seconds"],
                    "server_epoch": tx.state.server_epoch,
                },
                entity_refs=(server["id"], mayor["id"]),
            )

    def requirements(tx, target):
        fault_sources = sorted(target.get("persistent_faults", {}))
        damage_sources = copy.deepcopy(target.get("damage_sources", {}))
        if target.get("damage", 0) > min(100, sum(damage_sources.values())):
            amount = target["damage"] - min(100, sum(damage_sources.values()))
            target.setdefault("damage_sources", {})["unattributed_prior_damage"] = (
                target.get("damage_sources", {}).get("unattributed_prior_damage", 0) + amount
            )
            damage_sources = copy.deepcopy(target["damage_sources"])
        return fault_sources, damage_sources

    def queue_repairs(tx):
        data = tx.state.data["infrastructure"]
        active_targets = {
            tx.state.entities[rid]["target_id"]
            for rid in data["repair_ids"]
            if tx.state.entities[rid]["status"] in {"queued", "traveling", "working", "paused"}
        }
        remaining = treasury(tx.state)["reservations"].get(data["budget_commitment_id"], 0)
        promised = sum(
            tx.state.entities[rid]["cost_cents"] - tx.state.entities[rid]["spent_cents"]
            for rid in data["repair_ids"]
            if tx.state.entities[rid]["status"] in {"queued", "traveling", "working", "paused"}
        )
        for target in sorted(
            tx.state.entities.values(),
            key=lambda e: (
                0
                if e["id"] == tx.state.data["server_id"]
                else 1
                if e.get("building_type") in {"power", "communications", "gas"}
                else 2,
                e["id"],
            ),
        ):
            if (
                target["kind"] != "building"
                or target.get("removed")
                or target["id"] in active_targets
            ):
                continue
            faults, damage = requirements(tx, target)
            if not faults and not damage:
                continue
            if remaining - promised < settings.repair_cost_cents:
                if target["id"] not in data["unfunded_targets"]:
                    data["unfunded_targets"].append(target["id"])
                    tx.emit(
                        "repair.unfunded",
                        {
                            "target_id": target["id"],
                            "required_cents": settings.repair_cost_cents,
                            "reserved_available_cents": remaining - promised,
                        },
                        entity_refs=(target["id"],),
                    )
                continue
            rid = tx.state.add_entity(
                "repair",
                target_id=target["id"],
                status="queued",
                created_at=tx.state.sim_time,
                cost_cents=settings.repair_cost_cents,
                spent_cents=0,
                work_seconds=0,
                last_progress_at=tx.state.sim_time,
                captured_fault_sources=faults,
                captured_damage_sources=damage,
                arrives_at=None,
                route=[],
                cause="preauthorized_recovery",
            )
            data["repair_ids"].append(rid)
            promised += settings.repair_cost_cents
            tx.emit(
                "repair.queued",
                copy.deepcopy(tx.state.entities[rid]),
                entity_refs=(rid, target["id"]),
            )

    def check(tx, payload):
        refresh(tx)
        queue_repairs(tx)
        data = tx.state.data["infrastructure"]
        department = tx.state.entities[data["department_id"]]
        slots = settings.crew_capacity if department.get("available", True) else 0
        for rid in data["repair_ids"]:
            job = tx.state.entities[rid]
            if job["status"] in {"completed", "canceled"}:
                continue
            target = tx.state.entities[job["target_id"]]
            if target.get("removed"):
                job["status"] = "canceled"
                tx.emit(
                    "repair.canceled",
                    {"repair_id": rid, "reason": "target_removed"},
                    entity_refs=(rid, target["id"]),
                )
                continue
            route = shortest_route(
                city,
                department["node_id"],
                target["node_id"],
                blocked_roads(tx.state),
                edge_multipliers=route_costs(tx.state),
            )
            accessible = target.get("crew_access", target.get("access", True)) and route is not None
            if slots <= 0 or not accessible:
                if job["status"] != "paused":
                    tx.emit(
                        "repair.paused",
                        {
                            "repair_id": rid,
                            "reason": "crew_capacity" if slots <= 0 else "access_unavailable",
                        },
                        entity_refs=(rid, target["id"]),
                    )
                job.update(status="paused", last_progress_at=tx.state.sim_time)
                continue
            slots -= 1
            if job["status"] in {"queued", "paused"}:
                duration = max(1, math.ceil(route[1] / settings.crew_speed_meters_per_second))
                job.update(
                    status="traveling",
                    arrives_at=tx.state.sim_time + duration,
                    route=list(route[0]),
                    last_progress_at=tx.state.sim_time,
                )
                tx.emit(
                    "repair.traveling",
                    {"repair_id": rid, "arrives_at": job["arrives_at"], "route": job["route"]},
                    entity_refs=(rid, target["id"]),
                )
                continue
            if job["status"] == "traveling":
                if tx.state.sim_time < job["arrives_at"]:
                    continue
                job.update(status="working", last_progress_at=tx.state.sim_time)
                inspected_ids = []
                causes = []
                for incident in tx.state.entities.values():
                    if (
                        incident["kind"] == "incident"
                        and incident.get("infrastructure_target_id") == target["id"]
                        and incident.get("failure_source_id") in job["captured_fault_sources"]
                    ):
                        incident["confirmed_cause"] = incident.get("engine_cause")
                        inspected_ids.append(incident["id"])
                        if incident.get("confirmed_cause"):
                            causes.append(incident["confirmed_cause"])
                job["confirmed_causes"] = sorted(set(causes))
                if inspected_ids:
                    create_report(
                        tx,
                        department["id"],
                        [
                            tx.state.data["mayor_id"],
                            *(
                                [tx.state.data["dispatch_id"]]
                                if "dispatch_id" in tx.state.data
                                else []
                            ),
                        ],
                        "infrastructure_inspection",
                        {
                            "repair_id": rid,
                            "target_id": target["id"],
                            "confirmed_causes": job["confirmed_causes"],
                        },
                        location={"node_id": target["node_id"]},
                        confidence="confirmed",
                        known_ids=(rid, target["id"], *inspected_ids),
                        delay=settings.report_delay_seconds,
                    )
                tx.emit(
                    "repair.inspected",
                    {
                        "repair_id": rid,
                        "target_id": target["id"],
                        "fault_sources": job["captured_fault_sources"],
                    },
                    entity_refs=(rid, target["id"]),
                )
                continue
            elapsed = tx.state.sim_time - job["last_progress_at"]
            job["last_progress_at"] = tx.state.sim_time
            job["work_seconds"] = min(settings.repair_work_seconds, job["work_seconds"] + elapsed)
            due = job["cost_cents"] * job["work_seconds"] // settings.repair_work_seconds
            amount = due - job["spent_cents"]
            pay(tx, amount, "repair.progress", rid, data["budget_commitment_id"])
            job["spent_cents"] = due
            tx.emit(
                "repair.progress",
                {"repair_id": rid, "work_seconds": job["work_seconds"], "spent_cents": due},
                entity_refs=(rid, target["id"]),
            )
            if job["work_seconds"] == settings.repair_work_seconds:
                for source in job["captured_fault_sources"]:
                    target.get("persistent_faults", {}).pop(source, None)
                for source, captured in job["captured_damage_sources"].items():
                    current = target.get("damage_sources", {}).get(source, 0)
                    remainder = max(0, current - captured)
                    if remainder:
                        target["damage_sources"][source] = remainder
                    else:
                        target.get("damage_sources", {}).pop(source, None)
                target["damage"] = min(100, sum(target.get("damage_sources", {}).values()))
                job.update(status="completed", completed_at=tx.state.sim_time)
                for entity in tx.state.entities.values():
                    if (
                        entity["kind"] == "incident"
                        and entity.get("infrastructure_target_id") == target["id"]
                        and entity.get("failure_source_id") in job["captured_fault_sources"]
                    ):
                        entity.update(
                            status="resolved", needs_repair=False, resolved_at=tx.state.sim_time
                        )
                refresh(tx)
                create_report(
                    tx,
                    department["id"],
                    [tx.state.data["mayor_id"]],
                    "infrastructure_repair",
                    {
                        "repair_id": rid,
                        "target_id": target["id"],
                        "status": "completed",
                        "spent_cents": due,
                        "confirmed_causes": job.get("confirmed_causes", []),
                    },
                    location={"node_id": target["node_id"]},
                    confidence="confirmed",
                    known_ids=(rid, target["id"]),
                    delay=settings.report_delay_seconds,
                )
                tx.emit("repair.completed", copy.deepcopy(job), entity_refs=(rid, target["id"]))
        tx.schedule(
            tx.state.sim_time + settings.check_seconds,
            3,
            "infrastructure.check",
            {},
            "15:infrastructure",
        )

    def backup_expiry(tx, payload):
        refresh(tx)

    engine.infrastructure_refresh = refresh
    engine.register("infrastructure.check", check)
    engine.register("infrastructure.backup_expiry", backup_expiry)
