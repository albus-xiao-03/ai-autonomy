"""Funded, time-consuming construction and demolition with retained history."""

from __future__ import annotations

from typing import Literal

from . import parcels, planar
from .actions import ActionParameters, ActionRejected
from .city import blocked_roads
from .finance import available_funds, pay, release, reserve
from .geography import DetailedCityMap, shortest_route
from .movement import interrupt_travel, resident_position
from .observations import create_report
from .runtime import NonNegativeInt, PositiveInt, Settings


class ProjectSettings(Settings):
    construction_cost_cents: PositiveInt = 250_000
    demolition_cost_cents: PositiveInt = 100_000
    construction_seconds: PositiveInt = 3_600
    demolition_seconds: PositiveInt = 1_800
    progress_seconds: PositiveInt = 60
    capacity: PositiveInt = 2
    relocation_cost_per_resident_cents: NonNegativeInt = 5_000
    new_building_operating_cost_cents: NonNegativeInt = 1_000
    report_delay_seconds: PositiveInt = 5


class ProjectParameters(ActionParameters):
    kind: Literal["construction", "demolition"]
    site_id: str
    reason: str
    building_type: Literal["residential", "commercial", "civic"] = "residential"


class CancelProjectParameters(ActionParameters):
    project_id: str


def _clearance_residents(state, site, city=None):
    """Separate households losing their home from people physically on the parcel."""
    residents = {
        entity["id"]: entity
        for entity in state.entities.values()
        if entity["kind"] == "resident" and not entity.get("removed")
    }
    households = sorted(
        resident_id
        for resident_id in set(site.get("occupants", []))
        if resident_id in residents and residents[resident_id].get("home_id") == site["id"]
    )
    solids = parcels.site_solids(city, site)
    inside = []
    for resident_id, resident in residents.items():
        point = (
            resident_position(city, state, resident_id, state.sim_time)
            if city
            else resident["position"]
        )
        if any(planar.contains(solid, parcels.coordinate(point)) for solid in solids):
            inside.append(resident_id)
    inside.sort()
    return households, inside


def register_projects(engine, settings: ProjectSettings):
    def report(tx, project, transition):
        create_report(
            tx,
            "public_works",
            [tx.state.data["mayor_id"]],
            "project_status",
            {
                "project_id": project["id"],
                "status": project["status"],
                "progress": project["progress"],
                "spent_cents": project["spent_cents"],
                "transition": transition,
                "completed_building_id": project["completed_building_id"],
            },
            known_ids=[
                project["id"],
                project["site_id"],
                *([project["completed_building_id"]] if project["completed_building_id"] else []),
            ],
            confidence="confirmed",
            delay=settings.report_delay_seconds,
        )

    def order(tx, proposal, parameters):
        if parameters.site_id not in proposal.targets:
            raise ActionRejected("undeclared_target", "project site must be a declared target")
        site = tx.state.entities.get(parameters.site_id)
        if not site or site["kind"] not in {"building", "node"} or site.get("removed"):
            raise ActionRejected("invalid_site", "project requires a live public site")
        if not parameters.reason.strip():
            raise ActionRejected("missing_reason", "project requires a reason")
        if not site.get("access", True) or not site.get("available", True):
            raise ActionRejected("site_inaccessible", "site is not currently accessible")
        active = [
            p
            for p in tx.state.entities.values()
            if p["kind"] == "project" and p["status"] not in {"completed", "canceled"}
        ]
        if any(p["site_id"] == site["id"] for p in active):
            raise ActionRejected("site_busy", "site already has unfinished work")
        if parameters.kind == "demolition" and site["kind"] != "building":
            raise ActionRejected("invalid_demolition", "demolition requires a building")
        construction_position = None
        placement = {}
        city = getattr(engine, "city", None)
        if parameters.kind == "construction" and isinstance(city, DetailedCityMap):
            if any(
                e.get("construction_site_id") == site["id"] and not e.get("removed")
                for e in tx.state.entities.values()
            ):
                raise ActionRejected("parcel_occupied", "this site's annex parcel is occupied")
            placement = parcels.choose_placement(city, tx.state, site)
            if placement is None:
                raise ActionRejected(
                    "parcel_occupied", "no clear and accessible annex footprint at this site"
                )
            construction_position = placement["construction_position"]
        elif parameters.kind == "construction":
            buildings = [
                b
                for b in tx.state.entities.values()
                if b["kind"] == "building" and not b.get("removed")
            ]
            if any(b.get("construction_site_id") == site["id"] for b in buildings):
                raise ActionRejected("parcel_occupied", "this site's annex parcel is occupied")
            occupied = buildings + [
                {"position": p["construction_position"], "width_meters": 18, "depth_meters": 18}
                for p in active
                if p["project_type"] == "construction"
            ]
            # One annex parcel per anchor. Choose an actually clear footprint,
            # persist that choice, and never stack later completed buildings.
            for dx, dz in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                candidate = {
                    "x": site["position"]["x"] + dx * (site.get("width_meters", 0) / 2 + 19),
                    "z": site["position"]["z"] + dz * (site.get("depth_meters", 0) / 2 + 19),
                }
                if all(
                    abs(candidate["x"] - b["position"]["x"]) >= 9 + b["width_meters"] / 2 + 2
                    or abs(candidate["z"] - b["position"]["z"]) >= 9 + b["depth_meters"] / 2 + 2
                    for b in occupied
                ):
                    construction_position = candidate
                    break
            if construction_position is None:
                raise ActionRejected("parcel_occupied", "no clear annex footprint at this site")
        occupants, visitors = (
            _clearance_residents(tx.state, site, getattr(engine, "city", None))
            if parameters.kind == "demolition"
            else ([], [])
        )
        relocation = (
            len(set(occupants) | set(visitors)) * settings.relocation_cost_per_resident_cents
        )
        cost = (
            settings.construction_cost_cents
            if parameters.kind == "construction"
            else settings.demolition_cost_cents
        ) + relocation
        if cost > available_funds(tx.state):
            raise ActionRejected("insufficient_funds", "project and relocation are not funded")
        project_id = tx.state.add_entity(
            "project",
            project_type=parameters.kind,
            site_id=site["id"],
            node_id=site.get("node_id", site.get("map_id")),
            position=dict(site["position"]),
            building_type=parameters.building_type,
            status="queued",
            progress=0.0,
            cost_cents=cost,
            spent_cents=0,
            relocation_cents=relocation,
            duration_seconds=(
                settings.construction_seconds
                if parameters.kind == "construction"
                else settings.demolition_seconds
            ),
            elapsed_work_seconds=0,
            created_at=tx.state.sim_time,
            last_progress_at=tx.state.sim_time,
            actor_id=proposal.actor_id,
            decision_id=proposal.decision_id,
            reason=parameters.reason,
            displaced_ids=occupants,
            cleared_ids=[],
            completed_building_id=None,
            construction_position=construction_position,
        )
        tx.state.entities[project_id].update(placement)
        reserve(tx, project_id, cost, "project.commitment", project_id)
        tx.state.data.setdefault("project_ids", []).append(project_id)
        tx.schedule(
            tx.state.sim_time + settings.progress_seconds,
            3,
            "project.progress",
            {"project_id": project_id},
            f"40:{project_id}",
        )
        tx.emit(
            "project.queued",
            dict(tx.state.entities[project_id]),
            entity_refs=[project_id, site["id"]],
            correlation_id=proposal.decision_id,
        )
        report(tx, tx.state.entities[project_id], "funded")

    def cancel(tx, proposal, parameters):
        if parameters.project_id not in proposal.targets:
            raise ActionRejected("undeclared_target", "project must be a declared target")
        project = tx.state.entities.get(parameters.project_id)
        if (
            not project
            or project["kind"] != "project"
            or project["status"] in {"completed", "canceled"}
        ):
            raise ActionRejected("inactive_project", "project is not cancelable")
        unspent = release(tx, project["id"], "project.cancellation")
        project.update(status="canceled", canceled_at=tx.state.sim_time)
        site = tx.state.entities[project["site_id"]]
        # Clearance costs and displacement remain sunk. An untouched structure
        # may reopen; a partially demolished structure stays closed for safety.
        if site.get("public_closed") == project["id"] and project["elapsed_work_seconds"] == 0:
            site.pop("public_closed", None)
            site["access"] = site.pop("crew_access", True)
            site["available"] = site["access"] and site.get("damage", 0) < 80
            refresh = getattr(engine, "infrastructure_refresh", None)
            if refresh:
                refresh(tx)
        tx.emit(
            "project.canceled",
            {
                "project_id": project["id"],
                "released_cents": unspent,
                "sunk_cents": project["spent_cents"],
            },
            entity_refs=[project["id"]],
        )
        report(tx, project, "canceled")

    def progress(tx, payload):
        project = tx.state.entities[payload["project_id"]]
        if project["status"] in {"completed", "canceled"}:
            return
        now = tx.state.sim_time
        site = tx.state.entities[project["site_id"]]
        active = sorted(
            p["id"]
            for p in tx.state.entities.values()
            if p["kind"] == "project" and p["status"] == "active" and p["id"] != project["id"]
        )
        reason = None
        crew_access = (
            site.get("crew_access", True)
            if site.get("public_closed") == project["id"]
            else site.get("access", True)
        )
        if site.get("removed") or not crew_access or site.get("damage", 0) >= 80:
            reason = "site_inaccessible"
        elif len(active) >= settings.capacity:
            reason = "work_capacity"
        elif tx.state.data.get("service_level", 1.0) < 0.25:
            reason = "department_unfunded"
        elif project["id"] not in tx.state.data["treasury"]["reservations"]:
            reason = "funding_interrupted"
        city = getattr(engine, "city", None)
        clearance_point = None
        if reason is None and project.get("construction_footprint"):
            origin = site.get("node_id", site.get("map_id"))
            if (
                not parcels.available_placement(
                    city,
                    tx.state,
                    project["construction_footprint"],
                    project["construction_approach"],
                    ignore=project["id"],
                )
                or shortest_route(city, origin, project["node_id"], blocked_roads(tx.state)) is None
            ):
                reason = "parcel_unavailable"
        clearance = None
        if (
            reason is None
            and project["project_type"] == "demolition"
            and not project.get("clearance_done")
        ):
            # The queued site remains open until a crew can clear it. Recheck
            # actual arrivals/departures before spending or starting any work.
            clearance = _clearance_residents(tx.state, site, getattr(engine, "city", None))
            relocation = len(set(clearance[0]) | set(clearance[1])) * (
                settings.relocation_cost_per_resident_cents
            )
            extra = relocation - project["relocation_cents"]
            if clearance[1] and isinstance(city, DetailedCityMap):
                clearance_point = parcels.clearance_node(city, tx.state, site)
            if clearance[1] and isinstance(city, DetailedCityMap) and clearance_point is None:
                reason = "clearance_unavailable"
            elif extra > available_funds(tx.state):
                reason = "relocation_unfunded"
            elif extra:
                remaining = release(tx, project["id"], "project.clearance_reassessment")
                reserve(
                    tx,
                    project["id"],
                    remaining + extra,
                    "project.clearance_reassessment",
                    project["id"],
                )
                project["cost_cents"] += extra
                project["relocation_cents"] = relocation
        if reason:
            project.update(status="paused", pause_reason=reason, last_progress_at=now)
            tx.emit(
                "project.paused",
                {"project_id": project["id"], "reason": reason},
                entity_refs=[project["id"]],
            )
        else:
            if project["status"] != "active":
                project.update(status="active", last_progress_at=now)
                if project["project_type"] == "demolition" and not project.get("clearance_done"):
                    households, inside = clearance
                    project["displaced_ids"] = households
                    project["cleared_ids"] = inside
                    # Households lose housing even when away. Visitors only
                    # leave this parcel; their existing home and housing score
                    # remain intact. Charge each person once, and retain sunk
                    # clearance cost if the project is later canceled.
                    for resident_id in sorted(set(households) | set(inside)):
                        resident = tx.state.entities[resident_id]
                        displaced = resident_id in households
                        if displaced:
                            resident["displaced"] = True
                            resident["experience"]["housing"] = -10
                        prior_position = (
                            resident_position(city, tx.state, resident_id, now)
                            if city
                            else dict(resident["position"])
                        )
                        # The funded crew clears the parcel over the queued
                        # progress interval. Occupants still inside move to an
                        # explicit temporary shelter outside the old footprint;
                        # residents already elsewhere are not teleported home.
                        if resident_id in inside:
                            if city and resident["activity"]["type"] == "travel":
                                interrupt_travel(city, tx, resident, "demolition_clearance")
                            resident.pop("reconnection", None)
                            resident["location_id"] = None
                            if clearance_point is not None:
                                resident["node_id"] = clearance_point.id
                            resident["position"] = (
                                clearance_point.position.model_dump()
                                if clearance_point
                                else {
                                    "x": site["position"]["x"]
                                    + site.get("width_meters", 20) / 2
                                    + 10,
                                    "z": site["position"]["z"]
                                    + site.get("depth_meters", 20) / 2
                                    + 10,
                                }
                            )
                            resident["activity"] = {
                                "type": "temporary_shelter" if displaced else "idle"
                            }
                        tx.emit(
                            "resident.relocated",
                            {
                                "resident_id": resident_id,
                                "project_id": project["id"],
                                "temporary_shelter": displaced,
                                "from_position": prior_position,
                                "to_position": dict(resident["position"])
                                if resident_id in inside
                                else prior_position,
                                "clearance_seconds": now - project["created_at"],
                            },
                            entity_refs=[resident_id, project["id"]],
                        )
                    site["occupants"] = []
                    site.update(
                        public_closed=project["id"],
                        crew_access=site.get("access", True),
                        access=False,
                        available=False,
                    )
                    refresh = getattr(engine, "infrastructure_refresh", None)
                    if refresh:
                        refresh(tx)
                    relocation = project["relocation_cents"]
                    if relocation:
                        pay(tx, relocation, "project.relocation", project["id"], project["id"])
                        project["spent_cents"] += relocation
                    project["clearance_done"] = True
                tx.emit(
                    "project.active", {"project_id": project["id"]}, entity_refs=[project["id"]]
                )
            else:
                elapsed = now - project["last_progress_at"]
                project["elapsed_work_seconds"] = min(
                    project["duration_seconds"], project["elapsed_work_seconds"] + elapsed
                )
                project["last_progress_at"] = now
                project["progress"] = project["elapsed_work_seconds"] / project["duration_seconds"]
                work_cost = project["cost_cents"] - project["relocation_cents"]
                due = (
                    project["relocation_cents"]
                    + work_cost * project["elapsed_work_seconds"] // project["duration_seconds"]
                )
                payment = due - project["spent_cents"]
                pay(tx, payment, "project.progress", project["id"], project["id"])
                project["spent_cents"] += payment
                tx.emit(
                    "project.progress",
                    {
                        "project_id": project["id"],
                        "progress": project["progress"],
                        "paid_cents": payment,
                    },
                    entity_refs=[project["id"]],
                )
                if project["progress"] == 1:
                    if project["project_type"] == "construction":
                        new_id = tx.state.add_entity(
                            "building",
                            building_type=project["building_type"],
                            name="New civic project",
                            node_id=project["node_id"],
                            position=dict(project["construction_position"]),
                            width_meters=18.0,
                            depth_meters=18.0,
                            height_meters=16.0,
                            elevation_meters=site.get("elevation_meters", 12.0),
                            coastal=site.get("coastal", False),
                            power=site.get("power", True),
                            communications=site.get("communications", True),
                            access=True,
                            available=True,
                            damage=0.0,
                            occupants=[],
                            impairments={},
                            constructed_by=project["id"],
                            construction_site_id=site["id"],
                            operating_cost_cents=settings.new_building_operating_cost_cents,
                        )
                        if project.get("construction_footprint"):
                            tx.state.entities[new_id].update(
                                footprint=project["construction_footprint"],
                                approach=project["construction_approach"],
                            )
                            tx.state.data["public_ids"].append(new_id)
                        project["completed_building_id"] = new_id
                        tx.state.data.setdefault("dynamic_building_ids", []).append(new_id)
                        tx.state.data["treasury"]["operating_budget_cents"] += (
                            settings.new_building_operating_cost_cents
                        )
                    else:
                        tx.state.data["treasury"]["operating_budget_cents"] = max(
                            0,
                            tx.state.data["treasury"]["operating_budget_cents"]
                            - site.get("operating_cost_cents", 0),
                        )
                        tx.state.remove_entity(site["id"], "funded_demolition:" + project["id"])
                        site.update(available=False, access=False)
                        if site["id"] == tx.state.data["server_id"]:
                            if tx.state.mayor_available:
                                tx.state.server_epoch += 1
                            tx.state.mayor_available = False
                    project.update(status="completed", completed_at=now)
                    release(tx, project["id"], "project.completed")
                    refresh = getattr(engine, "infrastructure_refresh", None)
                    if refresh:
                        refresh(tx)
                    report(tx, project, "completed")
                    tx.emit(
                        "project.completed", dict(project), entity_refs=[project["id"], site["id"]]
                    )
                    return
        tx.schedule(
            now + settings.progress_seconds,
            3,
            "project.progress",
            {"project_id": project["id"]},
            f"40:{project['id']}",
        )

    engine.registry.register("mayor.project", {"mayor"}, ProjectParameters, order)
    engine.registry.register("mayor.cancel_project", {"mayor"}, CancelProjectParameters, cancel)
    engine.register("project.progress", progress)
