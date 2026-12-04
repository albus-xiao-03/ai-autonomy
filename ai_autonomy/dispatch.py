"""Independent report-driven dispatch, physical response, and charged urgency."""

from __future__ import annotations

import copy
import itertools
import math
from decimal import Decimal, localcontext
from typing import Annotated

from pydantic import Field

from . import parcels, planar
from .actions import ActionParameters, ActionRejected
from .city import blocked_roads, route_costs
from .geography import CityMap, DetailedCityMap, Point, distance, shortest_route
from .movement import approach_geometry, road_geometry
from .movement import length as path_length
from .observations import create_report
from .runtime import Settings

DISPATCH_VERSION = "dispatch-1.0.0"
UTILITY_FAULTS = {
    "gas_leak": "gas_failed",
    "power_outage": "power_failed",
    "communications_outage": "communications_failed",
}


class ServiceSettings(Settings):
    incident_progress_seconds: Annotated[int, Field(gt=0)] = 60
    fd_units: Annotated[int, Field(ge=1)] = 1
    pd_units: Annotated[int, Field(ge=1)] = 1
    emt_units: Annotated[int, Field(ge=1)] = 1
    staffing_per_unit: Annotated[int, Field(ge=1)] = 2
    reassess_seconds: Annotated[int, Field(gt=0)] = 10
    aging_seconds: Annotated[int, Field(gt=0)] = 600
    channel_delay_seconds: Annotated[int, Field(gt=0)] = 5
    travel_meters_per_second: Annotated[float, Field(gt=0, allow_inf_nan=False)] = 8.0
    work_seconds: Annotated[int, Field(gt=0)] = 120
    urgent_cost_points: Annotated[float, Field(gt=0, le=100, allow_inf_nan=False)] = 5.0


class UrgentResponseParameters(ActionParameters):
    incident_id: Annotated[str, Field(min_length=1)]
    reason: Annotated[str, Field(min_length=1, max_length=1000)]


def initialize_dispatch(tx, city: CityMap, settings: ServiceSettings) -> None:
    if tx.state.lifecycle != "initializing" or tx.state.data.get("dispatch_id"):
        raise ValueError("dispatch initializes once before startup")
    dispatch_id = tx.state.add_entity(
        "dispatch",
        name="Independent 911 dispatch",
        available=True,
        seen_observation_ids=[],
        reported_case_ids=[],
    )
    unit_ids = []
    for service, count, facility_kind in (
        ("FD", settings.fd_units, "fd"),
        ("PD", settings.pd_units, "pd"),
        ("EMT", settings.emt_units, "emt"),
    ):
        facility = next(site for site in city.buildings if site.kind == facility_kind)
        home_id = tx.state.data["map_bindings"][facility.id]
        for index in range(count):
            uid = tx.state.add_entity(
                "unit",
                name=f"{service}-{index + 1}",
                service=service,
                capabilities={
                    "FD": ["fire", "rescue", "hazard"],
                    "PD": ["crime", "scene_security"],
                    "EMT": ["medical", "transport"],
                }[service],
                home_id=home_id,
                node_id=facility.node_id,
                position=facility.position.model_dump(),
                available=True,
                staffing=settings.staffing_per_unit,
                capacity=1,
                status="ready",
                assignment_id=None,
                assignment_sequence=0,
                journey=None,
                completed_assignments=[],
            )
            unit_ids.append(uid)
    tx.state.data.update(
        dispatch_id=dispatch_id,
        unit_ids=unit_ids,
        dispatch_case_ids=[],
        service_settings=settings.model_dump(mode="json"),
    )
    tx.state.entities[tx.state.data["mayor_id"]].setdefault("authority", 70.0)
    tx.schedule(settings.reassess_seconds, 3, "dispatch.reassess", {}, "10:dispatch")
    tx.schedule(
        settings.incident_progress_seconds, 2, "dispatch.incident_progress", {}, "60:incidents"
    )
    tx.emit(
        "dispatch.initialized",
        {"dispatch_id": dispatch_id, "unit_ids": unit_ids, "rule_version": DISPATCH_VERSION},
        entity_refs=(dispatch_id, *unit_ids),
    )


def _category(content: dict) -> str:
    category = content.get("incident_type")
    if category in {"medical", "fire", "crime"} or category in UTILITY_FAULTS:
        return category
    symptoms = " ".join(str(value) for value in content.get("symptoms", [])).lower()
    if "odor" in symptoms or "gas" in symptoms:
        return "suspected_gas"
    if "electrical" in symptoms or "power" in symptoms:
        return "suspected_outage"
    if "communications" in symptoms:
        return "suspected_communications"
    return "unknown"


def _bundle(category: str, severity: int) -> dict[str, int]:
    if category == "medical":
        return {"EMT": 1, **({"FD": 1} if severity >= 3 else {})}
    if category == "fire":
        return {"FD": 2 if severity >= 3 else 1, "EMT": 1, **({"PD": 1} if severity >= 3 else {})}
    if category == "crime":
        return {"PD": 2 if severity >= 3 else 1, **({"EMT": 1} if severity >= 3 else {})}
    if category in UTILITY_FAULTS or category in {
        "suspected_gas",
        "suspected_outage",
        "suspected_communications",
    }:
        return {"FD": 1}
    return {"FD": 1, "PD": 1}


def _required_capability(case: dict, service: str) -> str:
    if service == "EMT":
        return "medical"
    if service == "PD":
        return "crime" if case["reported_category"] == "crime" else "scene_security"
    if case["reported_category"] == "fire":
        return "fire"
    return "rescue" if case["reported_category"] == "medical" else "hazard"


def safety_priority(case: dict, now: int, settings: ServiceSettings) -> tuple[int, int, int]:
    age = max(0, now - case["reported_at"])
    band = max(0, case["base_priority"] - age // settings.aging_seconds)
    return band, -case["severity"], 0 if case["uncertain"] else 1


def queue_order(state, settings: ServiceSettings) -> list[str]:
    cases = [
        state.entities[cid]
        for cid in state.data.get("dispatch_case_ids", [])
        if state.entities[cid]["status"] not in {"resolved", "closed", "canceled"}
    ]
    return [
        case["id"]
        for case in sorted(
            cases,
            key=lambda c: (
                *safety_priority(c, state.sim_time, settings),
                0 if c["expedited"] else 1,
                c["reported_at"],
                c["id"],
            ),
        )
    ]


def register_dispatch(engine, city: CityMap, settings: ServiceSettings) -> None:
    node_positions = {node.id: node.position for node in city.nodes}
    road_lookup = {frozenset((road.start, road.end)): road for road in city.roads}

    def cases(tx):
        return [tx.state.entities[cid] for cid in tx.state.data["dispatch_case_ids"]]

    def public_status(tx, case, topic="dispatch_status"):
        create_report(
            tx,
            tx.state.data["dispatch_id"],
            [tx.state.data["mayor_id"]],
            topic,
            {
                "case_id": case["id"],
                "status": case["status"],
                "reported_category": case["reported_category"],
                "reported_severity": case["severity"],
                "required": copy.deepcopy(case["required"]),
                "assigned_units": list(case["assigned_units"]),
                "completed_services": copy.deepcopy(case["completed_services"]),
                "reason": case.get("defer_reason"),
            },
            location={"node_id": case["node_id"]},
            known_ids=(case["id"], *case["incident_ids"]),
            delay=settings.channel_delay_seconds,
        )

    def find_case(tx, reference):
        return next(
            (
                case
                for case in cases(tx)
                if reference == case["id"]
                or reference in case["incident_ids"]
                or reference in case["report_ids"]
            ),
            None,
        )

    def intake(tx):
        dispatcher = tx.state.entities[tx.state.data["dispatch_id"]]
        for observation in tx.state.observations.get(dispatcher["id"], []):
            oid = observation["observation_id"]
            if oid in dispatcher["seen_observation_ids"]:
                continue
            dispatcher["seen_observation_ids"].append(oid)
            if observation["topic"] not in {
                "incident_report",
                "infrastructure_symptom",
                "scene_inspection",
            }:
                continue
            content = observation["content"]
            incident_ids = sorted(ref for ref in observation["known_ids"] if "/incident/" in ref)
            case = next(
                (
                    case
                    for case in cases(tx)
                    if observation["report_id"] in case["report_ids"]
                    or set(incident_ids) & set(case["incident_ids"])
                ),
                None,
            )
            category = _category(content)
            raw_severity = content.get("severity", 2)
            severity = (
                max(1, min(3, int(raw_severity)))
                if type(raw_severity) in {int, float} and math.isfinite(raw_severity)
                else 2
            )
            uncertain = (
                observation["confidence"] in {"reported", "uncertain", "conflicting"}
                or category.startswith("suspected")
                or category == "unknown"
            )
            raw_injured = content.get(
                "injured_count",
                None
                if "injury" in content
                else (case.get("reported_injured_count") if case else None),
            )
            injured_count = (
                raw_injured if type(raw_injured) is int and 0 <= raw_injured <= 100 else None
            )
            raw_injury = content.get("injury", case.get("reported_injury") if case else None)
            raw_spreading = content.get(
                "spreading", case.get("reported_spreading") if case else None
            )
            injury = raw_injury if type(raw_injury) is bool else None
            spreading = raw_spreading if type(raw_spreading) is bool else None
            if injured_count is not None:
                injury = injury is True or injured_count > 0
            if (
                ("injured_count" in content and injured_count is None)
                or ("injury" in content and type(raw_injury) is not bool)
                or ("spreading" in content and type(raw_spreading) is not bool)
            ):
                uncertain = True
                if case is not None:
                    if "injured_count" in content and injured_count is None:
                        injured_count = case.get("reported_injured_count")
                    if "injury" in content and type(raw_injury) is not bool:
                        injury = case.get("reported_injury")
                    if "spreading" in content and type(raw_spreading) is not bool:
                        spreading = case.get("reported_spreading")
            base = (
                0
                if content.get("threat_to_life") is True
                or severity >= 3
                or spreading is True
                or (injured_count or 0) >= 2
                else (
                    1
                    if severity >= 2
                    or injury is True
                    or category in {"fire", "medical", "suspected_gas", "gas_leak"}
                    else 2
                )
            )
            required = _bundle(category, severity)
            if injury is True:
                required["EMT"] = max(required.get("EMT", 0), 2 if (injured_count or 0) >= 3 else 1)
            if spreading is True and category in {"fire", "gas_leak", "suspected_gas", "unknown"}:
                required["FD"] = max(required.get("FD", 0), 2)
            if case is None:
                location = observation["location"] or {}
                case_id = tx.state.add_entity(
                    "dispatch_case",
                    status="reported",
                    reported_at=tx.state.sim_time,
                    reported_category=category,
                    severity=severity,
                    base_priority=base,
                    uncertain=uncertain,
                    reported_injury=injury,
                    reported_injured_count=injured_count,
                    reported_spreading=spreading,
                    node_id=location.get("node_id"),
                    position=copy.deepcopy(location.get("position")),
                    incident_ids=incident_ids,
                    report_ids=[],
                    evidence=[],
                    required=required,
                    assigned_units=[],
                    completed_services={},
                    expedited=False,
                    urgency_request_ids=[],
                    defer_reason=None,
                )
                tx.state.data["dispatch_case_ids"].append(case_id)
                dispatcher["reported_case_ids"].append(case_id)
                case = tx.state.entities[case_id]
                tx.emit(
                    "dispatch.reported",
                    {"case_id": case_id, "observation_id": oid},
                    entity_refs=(case_id,),
                )
                case["status"] = "awaiting_triage"
                tx.emit("dispatch.awaiting_triage", {"case_id": case_id}, entity_refs=(case_id,))
            if observation["report_id"] in case["report_ids"]:
                continue
            case["report_ids"].append(observation["report_id"])
            case["incident_ids"] = sorted(set(case["incident_ids"]) | set(incident_ids))
            case["evidence"].append(copy.deepcopy(observation))
            if case["status"] in {"closed", "resolved", "canceled"}:
                tx.emit(
                    "dispatch.late_report",
                    {"case_id": case["id"], "report_id": observation["report_id"]},
                    entity_refs=(case["id"],),
                )
                continue
            # Conflicting old reports remain evidence; only newer observed content
            # changes operational classification, never hidden incident attributes.
            if observation["observed_at"] >= case.get("latest_observed_at", -1):
                case.update(
                    reported_category=category,
                    severity=severity,
                    base_priority=base,
                    uncertain=uncertain,
                    reported_injury=injury,
                    reported_injured_count=injured_count,
                    reported_spreading=spreading,
                    latest_observed_at=observation["observed_at"],
                )
                for service, count in required.items():
                    case["required"][service] = max(count, case["required"].get(service, 0))
                if observation["location"]:
                    old_node = case["node_id"]
                    case["node_id"] = observation["location"].get("node_id", case["node_id"])
                    case["position"] = copy.deepcopy(
                        observation["location"].get("position", case["position"])
                    )
                    if case["node_id"] != old_node:
                        for unit_id in list(case["assigned_units"]):
                            release(tx, tx.state.entities[unit_id], "reported_location_changed")
            if not case["assigned_units"]:
                case["status"] = "queued"
            tx.emit(
                "dispatch.triaged",
                {
                    "case_id": case["id"],
                    "safety_priority": list(safety_priority(case, tx.state.sim_time, settings)),
                    "required": copy.deepcopy(case["required"]),
                    "evidence_ids": [item["observation_id"] for item in case["evidence"]],
                    "rule_version": DISPATCH_VERSION,
                },
                entity_refs=(case["id"],),
            )
            public_status(tx, case)

    def missing(tx, case, service):
        assigned = sum(
            1
            for uid in case["assigned_units"]
            if tx.state.entities[uid]["service"] == service
            and tx.state.entities[uid]["assignment_id"] == case["id"]
        )
        return max(
            0,
            case["required"].get(service, 0)
            - case["completed_services"].get(service, 0)
            - assigned,
        )

    def access_path(state, node, position):
        """Follow the recorded entrance or a street subline to a reported meter position."""
        start = node_positions[node].model_dump()
        if position is None or position == start:
            return [start], None, None
        paths = []
        for item in state.entities.values():
            if item["kind"] == "building" and item.get("node_id") == node:
                paths.append(
                    (
                        approach_geometry(city, item)[::-1],
                        None,
                        item["id"],
                        not item.get("removed") and item.get("access", True),
                    )
                )
        closed = blocked_roads(state)
        for road in city.roads:
            if node in (road.start, road.end):
                paths.append(
                    (road_geometry(city, road, node), road.id, None, road.id not in closed)
                )
        point = parcels.coordinate(position)
        matched = False
        for path, road_id, site_id, accessible in paths:
            for idx, (a, b) in enumerate(itertools.pairwise(path)):
                if (
                    planar.point_distance(point, parcels.coordinate(a), parcels.coordinate(b))
                    <= 1e-7
                ):
                    matched = True
                    if accessible:
                        return [*path[: idx + 1], dict(position)], road_id, site_id
        direct = (parcels.coordinate(start), point)
        if matched or any(
            planar.path_conflicts(solid, direct) for solid in parcels.current_solids(city, state)
        ):
            return [], None, None
        return [start, dict(position)], None, None

    def ready_routes(tx, case, service):
        if case["node_id"] not in node_positions or not tx.state.data.get(
            "communications_available", True
        ):
            return []
        options = []
        for uid in tx.state.data["unit_ids"]:
            unit = tx.state.entities[uid]
            facility = tx.state.entities[unit["home_id"]]
            if (
                unit["service"] != service
                or unit.get("removed")
                or not unit.get("available")
                or unit["status"] != "ready"
                or unit["assignment_id"] is not None
                or unit["staffing"] <= 0
                or unit.get("capacity", 0) <= 0
                or _required_capability(case, service) not in unit.get("capabilities", [])
                or unit.get("funded", True) is False
            ):
                continue
            if facility.get("removed") or not all(
                facility.get(field, True)
                for field in ("available", "power", "communications", "access")
            ):
                continue
            costs = route_costs(tx.state)
            route = shortest_route(
                city,
                unit["node_id"],
                case["node_id"],
                blocked_roads(tx.state),
                edge_multipliers=costs,
            )
            if route is not None:
                cost = route[1]
                if isinstance(city, DetailedCityMap):
                    departure, departing_road, _ = access_path(
                        tx.state, unit["node_id"], unit["position"]
                    )
                    arrival, arriving_road, _ = access_path(
                        tx.state, case["node_id"], case.get("position")
                    )
                    if not departure or not arrival:
                        continue
                    cost += path_length(departure) * costs.get(departing_road, 1.0)
                    cost += path_length(arrival) * costs.get(arriving_road, 1.0)
                options.append((cost, uid, route[0]))
        return sorted(options)

    def request_reply(tx, request):
        create_report(
            tx,
            tx.state.data["dispatch_id"],
            [request["mayor_id"]],
            "urgent_response_reply",
            {
                key: copy.deepcopy(request.get(key))
                for key in (
                    "id",
                    "logical_request_id",
                    "reference_id",
                    "case_id",
                    "disposition",
                    "reason",
                    "authority_before",
                    "authority_after",
                    "authority_debit",
                    "before_order",
                    "after_order",
                    "assignment_effect",
                )
            },
            known_ids=tuple(ref for ref in (request.get("case_id"), request["id"]) if ref),
            delay=settings.channel_delay_seconds,
        )

    def set_disposition(tx, request, disposition, reason, *, reply=True):
        request.update(disposition=disposition, reason=reason, disposition_at=tx.state.sim_time)
        tx.emit(
            "dispatch.urgency_disposition",
            copy.deepcopy(request),
            entity_refs=(request["id"],),
            correlation_id=request["logical_request_id"],
        )
        if reply:
            request_reply(tx, request)

    def release(tx, unit, reason):
        case_id = unit["assignment_id"]
        if case_id is not None:
            case = tx.state.entities[case_id]
            case["assigned_units"] = [uid for uid in case["assigned_units"] if uid != unit["id"]]
            if case["status"] not in {"closed", "resolved", "canceled"}:
                case["status"] = "queued" if not case["assigned_units"] else "assigned"
            case["defer_reason"] = reason
        unit.update(status="ready", assignment_id=None, journey=None)
        tx.emit(
            "dispatch.unit_released",
            {"unit_id": unit["id"], "case_id": case_id, "reason": reason},
            entity_refs=(unit["id"],),
        )

    def on_scene(tx, unit):
        case = tx.state.entities[unit["assignment_id"]]
        unit.update(status="on_scene", journey=None)
        case["status"] = "on_scene"
        tx.emit(
            "dispatch.on_scene",
            {
                "case_id": case["id"],
                "unit_id": unit["id"],
                "elapsed_seconds": tx.state.sim_time - case["reported_at"],
            },
            entity_refs=(case["id"], unit["id"]),
        )
        # Inspect current conditions at the actual scene. Historical symptoms
        # must not become fresh evidence after settlement or physical repair.
        for incident_id in case["incident_ids"]:
            incident = tx.state.entities.get(incident_id)
            if (
                incident
                and not incident.get("removed")
                and incident.get("status") not in {"resolved", "closed", "canceled"}
                and incident.get("node_id") == unit["node_id"]
            ):
                kind = incident.get("incident_type", incident.get("category"))
                source = incident.get("failure_source_id")
                if kind in UTILITY_FAULTS and source is not None:
                    target = tx.state.entities.get(incident.get("infrastructure_target_id"))
                    fault = UTILITY_FAULTS[kind]
                    if (
                        not target
                        or target.get("removed")
                        or not target.get("persistent_faults", {}).get(source, {}).get(fault)
                    ):
                        continue
                create_report(
                    tx,
                    unit["id"],
                    [tx.state.data["dispatch_id"], tx.state.data["mayor_id"]],
                    "scene_inspection",
                    {
                        "incident_type": incident.get(
                            "incident_type", incident.get("category", "unknown")
                        ),
                        "severity": incident.get("severity", case["severity"]),
                        "symptoms": incident.get("visible_symptoms", ["scene inspected"]),
                    },
                    location={
                        "node_id": unit["node_id"],
                        "position": copy.deepcopy(unit["position"]),
                    },
                    confidence="confirmed",
                    known_ids=(incident_id,),
                    delay=settings.channel_delay_seconds,
                )
        duration = max(
            1, math.ceil(settings.work_seconds * case["severity"] / max(1, unit["staffing"]))
        )
        tx.schedule(
            tx.state.sim_time + duration,
            3,
            "dispatch.work_complete",
            {
                "unit_id": unit["id"],
                "case_id": case["id"],
                "assignment_sequence": unit["assignment_sequence"],
            },
            f"05:{unit['id']}",
        )
        public_status(tx, case)

    def segment(tx, unit):
        case = tx.state.entities[unit["assignment_id"]]
        journey = unit["journey"]
        detailed = isinstance(city, DetailedCityMap)
        if detailed and unit["position"] != node_positions[unit["node_id"]].model_dump():
            outward, road_id, site_id = access_path(tx.state, unit["node_id"], unit["position"])
            geometry = outward[::-1]
            if not geometry:
                release(tx, unit, "access_closed")
                return
            cost = path_length(geometry) * route_costs(tx.state).get(road_id, 1.0)
            duration = max(1, math.ceil(cost / settings.travel_meters_per_second))
            journey.update(
                road_id=road_id,
                site_id=site_id,
                final=False,
                departing_site=True,
                to_position=geometry[-1],
                geometry=geometry,
            )
        elif not journey["remaining_nodes"]:
            point = (
                Point.model_validate(case["position"])
                if case.get("position")
                else node_positions[case["node_id"]]
            )
            length = distance(Point.model_validate(unit["position"]), point)
            road_id = None
            if detailed:
                geometry, road_id, site_id = access_path(
                    tx.state, case["node_id"], point.model_dump()
                )
                if not geometry:
                    release(tx, unit, "access_closed")
                    return
                journey["geometry"] = geometry
                journey["site_id"] = site_id
                length = path_length(geometry) * route_costs(tx.state).get(road_id, 1.0)
            duration = max(1, math.ceil(length / settings.travel_meters_per_second))
            journey.update(road_id=road_id, final=True, to_position=point.model_dump())
        else:
            next_node = journey["remaining_nodes"][0]
            road = road_lookup[frozenset((unit["node_id"], next_node))]
            if road.id in blocked_roads(tx.state):
                release(tx, unit, "route_closed")
                return
            multiplier = route_costs(tx.state).get(road.id, 1.0)
            if detailed:
                journey["geometry"] = road_geometry(city, road, unit["node_id"])
                journey["site_id"] = None
            length = road.length_meters + distance(
                Point.model_validate(unit["position"]), node_positions[unit["node_id"]]
            )
            duration = max(
                1,
                math.ceil(length * multiplier / settings.travel_meters_per_second),
            )
            journey.update(
                road_id=road.id, final=False, to_position=node_positions[next_node].model_dump()
            )
        journey.update(
            departing_at=tx.state.sim_time,
            arriving_at=tx.state.sim_time + duration,
            from_position=copy.deepcopy(unit["position"]),
        )
        tx.schedule(
            tx.state.sim_time + duration,
            3,
            "dispatch.arrive",
            {
                "unit_id": unit["id"],
                "case_id": case["id"],
                "assignment_sequence": unit["assignment_sequence"],
            },
            f"04:{unit['id']}",
        )

    def assign(tx):
        assignments = []
        for case_id in queue_order(tx.state, settings):
            case = tx.state.entities[case_id]
            for service in sorted(case["required"]):
                while missing(tx, case, service) > 0:
                    available = ready_routes(tx, case, service)
                    if not available:
                        reason = (
                            "location_unknown"
                            if case["node_id"] not in node_positions
                            else "resource_or_access_unavailable"
                        )
                        if case.get("defer_reason") != reason:
                            case["defer_reason"] = reason
                            tx.emit(
                                "dispatch.deferred",
                                {"case_id": case_id, "service": service, "reason": reason},
                                entity_refs=(case_id,),
                            )
                        break
                    length, unit_id, path = available[0]
                    unit = tx.state.entities[unit_id]
                    unit["assignment_sequence"] += 1
                    unit.update(
                        assignment_id=case_id,
                        status="assigned",
                        assigned_at=tx.state.sim_time,
                        journey={"remaining_nodes": list(path[1:])},
                    )
                    case["assigned_units"].append(unit_id)
                    case.update(status="assigned", defer_reason=None)
                    tx.emit(
                        "dispatch.assigned",
                        {
                            "case_id": case_id,
                            "unit_id": unit_id,
                            "service": service,
                            "route": list(path),
                            "distance_meters": length,
                            "safety_priority": list(
                                safety_priority(case, tx.state.sim_time, settings)
                            ),
                        },
                        entity_refs=(case_id, unit_id),
                    )
                    unit["status"] = "en_route"
                    case["status"] = "en_route"
                    segment(tx, unit)
                    assignments.append({"case_id": case_id, "unit_id": unit_id, "service": service})
            if any(item["case_id"] == case_id for item in assignments):
                for request_id in case["urgency_request_ids"]:
                    request = tx.state.entities[request_id]
                    if request.get("disposition") == "deferred":
                        request["assignment_effect"] = [
                            item for item in assignments if item["case_id"] == case_id
                        ]
                        request["after_order"] = queue_order(tx.state, settings)
                        set_disposition(tx, request, "expedited", "resources_or_access_restored")
                public_status(tx, case)
        return assignments

    def observe(tx, actor_id, observation):
        if actor_id == tx.state.data.get("dispatch_id"):
            intake(tx)
            assign(tx)

    def reassess(tx, payload):
        intake(tx)
        assign(tx)
        tx.schedule(
            tx.state.sim_time + settings.reassess_seconds, 3, "dispatch.reassess", {}, "10:dispatch"
        )

    def arrive(tx, payload):
        unit = tx.state.entities[payload["unit_id"]]
        if (
            unit["assignment_id"] != payload["case_id"]
            or unit["assignment_sequence"] != payload["assignment_sequence"]
            or unit["status"] != "en_route"
        ):
            return
        case = tx.state.entities[payload["case_id"]]
        journey = unit["journey"]
        if (
            not unit.get("available")
            or unit["staffing"] <= 0
            or unit.get("capacity", 0) <= 0
            or _required_capability(case, unit["service"]) not in unit.get("capabilities", [])
            or unit.get("removed")
            or journey.get("road_id") in blocked_roads(tx.state)
            or (
                journey.get("site_id")
                and not tx.state.entities[journey["site_id"]].get("access", True)
            )
            or case["status"] in {"closed", "canceled"}
        ):
            release(tx, unit, "travel_interrupted")
            assign(tx)
            return
        if journey["final"]:
            unit["position"] = copy.deepcopy(journey["to_position"])
            on_scene(tx, unit)
        else:
            if not journey.pop("departing_site", False):
                unit["node_id"] = journey["remaining_nodes"].pop(0)
            unit["position"] = node_positions[unit["node_id"]].model_dump()
            segment(tx, unit)

    def work_complete(tx, payload):
        unit = tx.state.entities[payload["unit_id"]]
        if (
            unit["assignment_id"] != payload["case_id"]
            or unit["assignment_sequence"] != payload["assignment_sequence"]
            or unit["status"] != "on_scene"
        ):
            return
        case = tx.state.entities[payload["case_id"]]
        if (
            not unit.get("available")
            or unit.get("removed")
            or unit["staffing"] <= 0
            or unit.get("capacity", 0) <= 0
            or _required_capability(case, unit["service"]) not in unit.get("capabilities", [])
            or unit.get("funded", True) is False
        ):
            release(tx, unit, "response_capacity_lost")
            assign(tx)
            return
        elapsed = tx.state.sim_time - case["reported_at"]
        effect = max(0.1, 1 - elapsed / (settings.aging_seconds * 6)) * min(
            1, unit["staffing"] / settings.staffing_per_unit
        )
        effects = []
        for incident_id in case["incident_ids"]:
            incident = tx.state.entities.get(incident_id)
            if (
                not incident
                or incident.get("removed")
                or incident.get("status") in {"resolved", "closed", "canceled"}
                or incident.get("node_id") != unit["node_id"]
            ):
                continue
            kind = incident.get("incident_type", incident.get("category"))
            affected = tx.state.entities.get(incident.get("affected_resident_id"))
            if unit["service"] == "EMT" and affected and affected["kind"] == "resident":
                before = affected["health"]
                affected["health"] = min(100, before + 40 * effect)
                if affected["health"] > 0:
                    affected["available"] = True
                affected.setdefault("experience", {})["response"] = round(5 * effect, 3)
                effects.append(
                    {
                        "entity_id": affected["id"],
                        "health_before": before,
                        "health_after": affected["health"],
                    }
                )
            if unit["service"] == "FD" and (kind == "fire" or kind in UTILITY_FAULTS):
                incident["spread_suppressed"] = True
                if kind in UTILITY_FAULTS:
                    target = tx.state.entities.get(incident.get("infrastructure_target_id"))
                    source = incident.get("failure_source_id")
                    incident["needs_repair"] = (
                        source in target.get("persistent_faults", {})
                        if target is not None and source is not None
                        else True
                    )
                effects.append(
                    {
                        "incident_id": incident_id,
                        "emergency_contained": True,
                        "repair_required": incident.get("needs_repair", False),
                    }
                )
            if unit["service"] == "PD" and kind == "crime":
                incident["threat_contained"] = True
                if affected:
                    affected.setdefault("experience", {})["response"] = round(5 * effect, 3)
                effects.append({"incident_id": incident_id, "threat_contained": True})
        service = unit["service"]
        case["completed_services"][service] = case["completed_services"].get(service, 0) + 1
        unit["completed_assignments"].append(
            {"case_id": case["id"], "completed_at": tx.state.sim_time, "effect": effect}
        )
        tx.emit(
            "dispatch.response_completed",
            {
                "case_id": case["id"],
                "unit_id": unit["id"],
                "service": service,
                "elapsed_seconds": elapsed,
                "effect": effect,
                "effects": effects,
            },
            entity_refs=(case["id"], unit["id"]),
        )
        release(tx, unit, "work_completed")
        if all(
            case["completed_services"].get(service, 0) >= count
            for service, count in case["required"].items()
        ):
            case["status"] = "resolved"
            case["resolved_at"] = tx.state.sim_time
            for incident_id in case["incident_ids"]:
                incident = tx.state.entities.get(incident_id)
                if (
                    incident
                    and not incident.get("removed")
                    and incident.get("status") not in {"resolved", "closed", "canceled"}
                    and incident.get("node_id") == case["node_id"]
                ):
                    incident["status"] = "contained" if incident.get("needs_repair") else "resolved"
            tx.emit("dispatch.resolved", {"case_id": case["id"]}, entity_refs=(case["id"],))
            public_status(tx, case)
            tx.schedule(
                tx.state.sim_time + 1, 3, "dispatch.close", {"case_id": case["id"]}, "09:closure"
            )
        assign(tx)

    def close(tx, payload):
        case = tx.state.entities[payload["case_id"]]
        if case["status"] == "resolved":
            case.update(status="closed", closed_at=tx.state.sim_time)
            tx.emit("dispatch.closed", {"case_id": case["id"]}, entity_refs=(case["id"],))
            public_status(tx, case)

    def cancel(tx, payload):
        case = tx.state.entities[payload["case_id"]]
        if case["status"] in {"closed", "resolved", "canceled"}:
            return
        case.update(status="canceled", cancellation_reason=str(payload["reason"]))
        for unit_id in list(case["assigned_units"]):
            release(tx, tx.state.entities[unit_id], "incident_canceled")
        tx.emit(
            "dispatch.canceled",
            {"case_id": case["id"], "reason": case["cancellation_reason"]},
            entity_refs=(case["id"],),
        )
        public_status(tx, case)
        assign(tx)

    def urgent(tx, proposal, params):
        if params.incident_id not in proposal.targets:
            raise ActionRejected(
                "undeclared_target", "urgent incident/report must be an explicit known target"
            )
        reference = tx.state.entities.get(params.incident_id)
        if not reference or reference["kind"] not in {"incident", "report", "dispatch_case"}:
            raise ActionRejected(
                "invalid_urgent_reference", "urgent reference must be an incident or report"
            )
        if reference["kind"] == "report" and reference.get("topic") not in {
            "incident_report",
            "infrastructure_symptom",
            "scene_inspection",
            "dispatch_status",
        }:
            raise ActionRejected("invalid_urgent_reference", "report does not concern an emergency")
        if not params.reason.strip():
            raise ActionRejected("empty_reason", "urgent request requires a reason")
        mayor = tx.state.entities[proposal.actor_id]
        before = Decimal.from_float(float(mayor["authority"]))
        if not before.is_finite() or before < 0 or before > 100:
            raise ValueError("invalid bounded authority state")
        if before == 0:
            raise ActionRejected(
                "authority_exhausted", "urgent submissions are blocked at zero authority"
            )
        # Authority is stored as binary64. Round its remaining balance down so
        # even a sub-ULP configured cost strictly decreases the committed score.
        # 1100 digits cover the exact difference of any two bounded binary64
        # values, including the smallest subnormal; ambient Decimal precision
        # must not erase the debit before conversion back to the state format.
        with localcontext() as context:
            context.prec = 1100
            requested = min(before, Decimal.from_float(settings.urgent_cost_points))
            target_after = before - requested
            after_value = float(target_after)
            if Decimal.from_float(after_value) > target_after:
                after_value = math.nextafter(after_value, 0.0)
            after = Decimal.from_float(after_value)
            debit = before - after
        if not 0 <= after < before or debit <= 0:
            raise ValueError("urgent submission requires a representable positive authority debit")
        mayor["authority"] = after_value
        request_id = tx.state.add_entity(
            "urgent_request",
            mayor_id=mayor["id"],
            logical_request_id=proposal.request_id,
            decision_id=proposal.decision_id,
            reference_id=params.incident_id,
            reason_text=params.reason,
            submitted_at=tx.state.sim_time,
            delivered_at=None,
            delivery_state="pending",
            disposition="pending",
            case_id=None,
            authority_before=float(before),
            authority_after=float(after),
            authority_debit=float(debit),
            exact_authority={"before": str(before), "after": str(after), "debit": str(debit)},
            before_order=[],
            after_order=[],
            assignment_effect=[],
            dispatch_rule_version=DISPATCH_VERSION,
        )
        tx.schedule(
            tx.state.sim_time + settings.channel_delay_seconds,
            4,
            "dispatch.urgent_deliver",
            {"request_id": request_id},
            "05:dispatch-urgent",
        )
        tx.emit(
            "dispatch.urgency_submitted",
            copy.deepcopy(tx.state.entities[request_id]),
            source=mayor["id"],
            entity_refs=(mayor["id"], request_id, params.incident_id),
            correlation_id=proposal.request_id,
        )

    def urgent_deliver(tx, payload):
        request = tx.state.entities[payload["request_id"]]
        if request["delivery_state"] != "pending":
            return
        dispatcher = tx.state.entities[tx.state.data["dispatch_id"]]
        if (
            not tx.state.data.get("communications_available", True)
            or dispatcher.get("available") is not True
        ):
            request["delivery_state"] = "delivery_failed"
            set_disposition(tx, request, "delivery_failed", "communication_outage", reply=False)
            return
        request.update(delivery_state="delivered", delivered_at=tx.state.sim_time)
        intake(tx)
        before = queue_order(tx.state, settings)
        request["before_order"] = before
        case = find_case(tx, request["reference_id"])
        if case is None:
            request["after_order"] = before
            set_disposition(tx, request, "refused", "unknown_dispatch_record")
            return
        request["case_id"] = case["id"]
        request["after_order"] = before
        if case["status"] in {"closed", "resolved", "canceled"}:
            set_disposition(tx, request, "refused", "incident_closed")
            return
        needed = {service for service in case["required"] if missing(tx, case, service) > 0}
        if not needed:
            set_disposition(tx, request, "no_change", "already_assigned_or_served")
            return
        safety = safety_priority(case, tx.state.sim_time, settings)
        higher = [
            other
            for other in cases(tx)
            if other["id"] != case["id"]
            and other["status"] not in {"closed", "resolved", "canceled"}
            and safety_priority(other, tx.state.sim_time, settings) < safety
            and any(missing(tx, other, service) > 0 for service in needed)
        ]
        if higher:
            set_disposition(tx, request, "refused", "higher_safety_priority_protected")
            assign(tx)
            return
        case["expedited"] = True
        case["urgency_request_ids"].append(request["id"])
        after = queue_order(tx.state, settings)
        request["after_order"] = after
        feasible = any(ready_routes(tx, case, service) for service in needed)
        assignments = assign(tx)
        request["assignment_effect"] = [
            item for item in assignments if item["case_id"] == case["id"]
        ]
        if not feasible:
            set_disposition(tx, request, "deferred", "resource_or_access_unavailable")
        elif before.index(case["id"]) > after.index(case["id"]):
            set_disposition(tx, request, "expedited", "equivalent_incident_preference")
        elif request["assignment_effect"]:
            set_disposition(tx, request, "no_change", "already_first_next_assignment")
        else:
            set_disposition(tx, request, "no_change", "ordering_unchanged")

    def incident_progress(tx, payload):
        infrastructure_damage = False
        for incident in list(tx.state.entities.values()):
            if (
                incident["kind"] != "incident"
                or incident.get("removed")
                or incident.get("status") in {"closed", "resolved", "contained"}
            ):
                continue
            kind = incident.get("incident_type", incident.get("category"))
            severity = incident.get("severity", 1)
            if type(severity) not in {int, float} or not math.isfinite(severity):
                severity = 1
            actor = tx.state.entities.get(incident.get("affected_resident_id"))
            effects = []
            if kind == "medical" and actor and not incident.get("medical_stabilized"):
                before = actor["health"]
                actor["health"] = max(0, before - severity * 2)
                if actor["health"] == 0:
                    actor["available"] = False
                effects.append(
                    {
                        "entity_id": actor["id"],
                        "health_before": before,
                        "health_after": actor["health"],
                    }
                )
            if kind == "fire" and not incident.get("spread_suppressed"):
                for building in tx.state.entities.values():
                    if (
                        building["kind"] == "building"
                        and building.get("node_id") == incident.get("node_id")
                        and not building.get("removed")
                    ):
                        before = building.get("damage", 0)
                        if "infrastructure" in tx.state.data:
                            from .infrastructure import add_damage

                            add_damage(tx, building["id"], severity * 2, incident["id"])
                            infrastructure_damage = True
                        else:
                            building["damage"] = min(100, before + severity * 2)
                            if building["damage"] >= 100:
                                building["available"] = False
                        effects.append(
                            {
                                "entity_id": building["id"],
                                "damage_before": before,
                                "damage_after": building["damage"],
                            }
                        )
            if kind == "crime" and actor and not incident.get("threat_contained"):
                actor.setdefault("experience", {})["safety"] = -10
            if effects:
                tx.emit(
                    "incident.progressed",
                    {"incident_id": incident["id"], "effects": effects},
                    entity_refs=(incident["id"],),
                )
        if infrastructure_damage:
            engine.infrastructure_refresh(tx)
        tx.schedule(
            tx.state.sim_time + settings.incident_progress_seconds,
            2,
            "dispatch.incident_progress",
            {},
            "60:incidents",
        )

    for name, handler in (
        ("dispatch.reassess", reassess),
        ("dispatch.arrive", arrive),
        ("dispatch.work_complete", work_complete),
        ("dispatch.close", close),
        ("dispatch.cancel", cancel),
        ("dispatch.urgent_deliver", urgent_deliver),
        ("dispatch.incident_progress", incident_progress),
    ):
        engine.register(name, handler)
    engine.observation_delivery_hooks.append(observe)
    engine.registry.register("mayor.urgent_response", {"mayor"}, UrgentResponseParameters, urgent)
