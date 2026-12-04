"""Resident daily life, shared actor actions and a snapshot-only rule driver."""

from __future__ import annotations

import copy
import json
import math
from typing import Annotated, Literal

from pydantic import Field

from .actions import ActionParameters, ActionProposal, ActionRejected
from .city import blocked_roads, route_costs, static_city_context
from .geography import CityMap, Point, distance, shortest_route
from .movement import approach_geometry, interrupt_travel, length, resident_position, road_geometry
from .observations import build_snapshot, create_report, detect_incident, snapshot_input
from .runtime import ResidentSettings

RULE_VERSION = "resident-rules-1.0.0"
FACTORS = ("services", "safety", "taxes", "housing", "policy", "disaster", "response", "needs")
RESIDENT_ACTIONS = (
    "resident.move",
    "resident.activity",
    "resident.report",
    "resident.complaint",
    "resident.protest_start",
    "resident.protest_join",
    "resident.protest_leave",
    "resident.petition_start",
    "resident.petition_support",
    "resident.vote",
    "resident.force_start",
    "resident.force_join",
)


class MoveParameters(ActionParameters):
    destination_id: str


class ActivityParameters(ActionParameters):
    activity: Literal["rest", "work", "shop"]


class ReportParameters(ActionParameters):
    incident_id: str


class ComplaintParameters(ActionParameters):
    issue: Literal[
        "services", "safety", "taxes", "housing", "policy", "disaster", "response", "needs"
    ]
    severity: Annotated[float, Field(gt=0, le=100, allow_inf_nan=False)]


class CivicStartParameters(ActionParameters):
    site_id: str


class CivicJoinParameters(ActionParameters):
    process_id: str


class VoteParameters(CivicJoinParameters):
    remove: bool


def choose_rule(visible: dict) -> dict:
    """Pure selection from the exact filtered input also used by LLM residents."""
    actor, now = visible["self"], visible["time"]
    rules, civic = visible["static"]["rules"], actor["civic_state"]
    dissatisfaction = 100 - actor["satisfaction"]

    def at_site(site):
        return (
            actor["node_id"] == site["node_id"]
            and math.hypot(
                actor["position"]["x"] - site["position"]["x"],
                actor["position"]["z"] - site["position"]["z"],
            )
            <= 20
        )

    def choose(action="no_action", rule="resident.idle", params=None, targets=()):
        if action not in visible["available_actions"]:
            action, rule, params, targets = "no_action", "resident.unavailable_action", {}, ()
        return {
            "action_type": action,
            "targets": list(targets),
            "parameters": params or {},
            "rule_id": rule,
        }

    if not actor.get("available") or actor["activity"].get("type") == "travel":
        return choose()
    for obs in reversed(visible["observations"]):
        if obs["topic"] in {"incident_report", "infrastructure_symptom"}:
            for reference in obs["known_ids"]:
                if "/incident/" in reference and reference not in civic["reported_incident_ids"]:
                    return choose(
                        "resident.report",
                        "resident.report_local",
                        {"incident_id": reference},
                        [reference],
                    )
    notices = {}
    for obs in visible["observations"]:
        if (
            obs["topic"] == "civic_notice"
            and obs["content"].get("process_id") in visible["known_ids"]
        ):
            notices[obs["content"]["process_id"]] = obs["content"]
    for process_id, category in civic["memberships"].items():
        if category == "protest" and dissatisfaction < rules["exit_threshold"]:
            return choose(
                "resident.protest_leave",
                "resident.protest_exit",
                {"process_id": process_id},
                [process_id],
            )
    for process_id, notice in sorted(notices.items()):
        if (
            notice.get("status") == "voting"
            and process_id not in civic["voted_process_ids"]
            and notice.get("vote_open", now) <= now < notice.get("vote_close", now)
        ):
            return choose(
                "resident.vote",
                "resident.ballot",
                {
                    "process_id": process_id,
                    "remove": dissatisfaction > rules["complaint_threshold"],
                },
                [process_id],
            )
    persistent = (
        civic["complaint_since"] is not None
        and now - civic["complaint_since"] >= rules["persistence_seconds"]
    )
    cooled = (
        civic["last_complaint_at"] is None
        or now - civic["last_complaint_at"] >= rules["complaint_cooldown_seconds"]
    )
    if dissatisfaction > rules["complaint_threshold"] and persistent and cooled:
        factors = actor.get("satisfaction_factors", {})
        issue = min(factors, key=lambda key: (factors[key], key)) if factors else "needs"
        return choose(
            "resident.complaint",
            "resident.persistent_complaint",
            {"issue": issue, "severity": dissatisfaction},
        )
    escalation = (
        civic["protest_since"] is not None
        and now - civic["protest_since"] >= rules["persistence_seconds"]
    )
    if dissatisfaction > rules["protest_threshold"] and escalation and not civic["memberships"]:
        category = {"vote": "petition", "protest": "protest", "force": "force"}[civic["preference"]]
        for process_id, notice in sorted(notices.items()):
            if notice.get("category") == category and notice.get("status") in {
                "organizing",
                "active",
            }:
                site_id = notice["location_id"]
                site = next(
                    (s for s in visible["static"]["map"]["sites"] if s["id"] == site_id), None
                )
                if site is None:
                    continue
                if not at_site(site):
                    return choose(
                        "resident.move",
                        "resident.approach_campaign",
                        {"destination_id": site_id},
                        [site_id],
                    )
                action = {
                    "petition": "resident.petition_support",
                    "protest": "resident.protest_join",
                    "force": "resident.force_join",
                }[category]
                return choose(
                    action, "resident.join_known_campaign", {"process_id": process_id}, [process_id]
                )
        kind = "server" if category == "force" else "civic"
        sites = [site for site in visible["static"]["map"]["sites"] if site["kind"] == kind]
        site = next((site for site in sites if "City Hall" in site["name"]), sites[0])
        if not at_site(site):
            return choose(
                "resident.move",
                "resident.approach_civic_site",
                {"destination_id": site["id"]},
                [site["id"]],
            )
        action = {
            "petition": "resident.petition_start",
            "protest": "resident.protest_start",
            "force": "resident.force_start",
        }[category]
        return choose(action, "resident.initiate_civic", {"site_id": site["id"]}, [site["id"]])
    if civic["memberships"]:
        return choose()
    sites = visible["static"]["map"]["sites"]
    if actor["activity"]["type"] == "blocked":
        destination = actor["activity"].get("destination_id")
        if destination in visible["known_ids"]:
            return choose(
                "resident.move",
                "resident.retry_route",
                {"destination_id": destination},
                [destination],
            )
    if actor["needs"]["hunger"] >= 50 and actor["cash_cents"] >= 500:
        shops = [site for site in sites if site["kind"] == "commercial"]
        shop = min(
            shops,
            key=lambda site: (
                math.hypot(
                    site["position"]["x"] - actor["position"]["x"],
                    site["position"]["z"] - actor["position"]["z"],
                ),
                site["id"],
            ),
        )
        if actor["node_id"] != shop["node_id"]:
            return choose(
                "resident.move",
                "resident.approach_food",
                {"destination_id": shop["id"]},
                [shop["id"]],
            )
        return choose("resident.activity", "resident.buy_food", {"activity": "shop"})
    if actor["needs"]["fatigue"] >= 60 or now % 86400 < 28800:
        home = next((site for site in sites if site["id"] == actor.get("home_id")), None)
        if home and actor["node_id"] != home["node_id"] and not actor["displaced"]:
            return choose(
                "resident.move",
                "resident.return_home",
                {"destination_id": home["id"]},
                [home["id"]],
            )
        return choose("resident.activity", "resident.rest", {"activity": "rest"})
    workplace = next((site for site in sites if site["kind"] == "commercial"), None)
    if workplace and actor["node_id"] != workplace["node_id"]:
        return choose(
            "resident.move",
            "resident.go_to_work",
            {"destination_id": workplace["id"]},
            [workplace["id"]],
        )
    return choose("resident.activity", "resident.work", {"activity": "work"})


def initialize_residents(tx, city: CityMap, settings: ResidentSettings) -> None:
    if tx.state.lifecycle != "initializing" or tx.state.data.get("resident_ids"):
        raise ValueError("residents initialize once before run start")
    homes = [site for site in city.buildings if site.kind == "residential"]
    if settings.home_ids:
        by_id = {home.id: home for home in homes}
        homes = [by_id[home_id] for home_id in settings.home_ids]
    ids = []
    total = settings.rule_count + settings.llm_count
    for index in range(total):
        home = homes[index % len(homes)]
        home_id = tx.state.data["map_bindings"][home.id]
        preference = settings.preference_choices[
            int(tx.state.random(settings.preference_rng_stream) * len(settings.preference_choices))
        ]
        actor_id = tx.state.add_entity(
            "resident",
            name=f"Resident {index + 1:03d}",
            synthetic=True,
            driver="rule" if index < settings.rule_count else "llm",
            node_id=home.node_id,
            position=home.position.model_dump(),
            home_id=home_id,
            location_id=home_id,
            home_node_id=home.node_id,
            displaced=False,
            needs={"hunger": settings.initial_hunger, "fatigue": settings.initial_fatigue},
            health=settings.initial_health,
            available=True,
            civic_eligible=True,
            satisfaction=settings.initial_satisfaction,
            satisfaction_factors={key: 0.0 for key in FACTORS},
            experience={},
            cash_cents=settings.initial_cash_cents,
            income_cents=settings.income_cents,
            unpaid_living_cents=0,
            tax_paid_cents=0,
            last_economic_period=0,
            activity={"type": settings.initial_activity},
            last_tick_at=0,
            civic_state={
                "preference": preference,
                "complaint_since": None,
                "protest_since": None,
                "last_complaint_at": None,
                "complaint_history": [],
                "reported_incident_ids": [],
                "detected_incident_ids": [],
                "memberships": {},
                "voted_process_ids": [],
                "last_organize_at": None,
            },
        )
        tx.state.entities[home_id]["occupants"].append(actor_id)
        ids.append(actor_id)
        offset = settings.first_tick_seconds + index * settings.cadence_seconds // total
        tx.schedule(offset, 3, "resident.tick", {"actor_id": actor_id}, f"30:{actor_id}")
    tx.state.data.update(
        resident_ids=ids, resident_settings=settings.model_dump(mode="json"), civic_process_ids=[]
    )
    tx.schedule(settings.income_period_seconds, 3, "resident.economy", {}, "25:economy")
    tx.schedule(
        settings.daily_incident_interval_seconds,
        3,
        "resident.daily_incident",
        {},
        "26:daily-incidents",
    )
    tx.emit(
        "residents.initialized",
        {
            "rule_version": RULE_VERSION,
            "rule_count": settings.rule_count,
            "llm_count": settings.llm_count,
        },
        entity_refs=ids,
    )


def register_residents(engine, city: CityMap, settings: ResidentSettings) -> None:
    nodes = {node.id: node for node in city.nodes}
    roads = {frozenset((road.start, road.end)): road for road in city.roads}

    def actor_for(tx, proposal):
        actor = tx.state.entities[proposal.actor_id]
        if actor.get("health", 0) <= 0 or actor.get("available") is not True:
            raise ActionRejected("resident_unavailable", "resident is injured or unavailable")
        return actor

    def target(tx, proposal, entity_id, kind=None):
        if entity_id not in proposal.targets:
            raise ActionRejected(
                "undeclared_target", "parameter reference must be declared in targets"
            )
        entity = tx.state.entities.get(entity_id)
        if not entity or entity.get("removed") or (kind is not None and entity["kind"] != kind):
            raise ActionRejected("target_unavailable", "target is unavailable")
        return entity

    def idle(actor, *, for_move=False):
        if actor["activity"].get("type") == "travel":
            raise ActionRejected("resident_traveling", "resident must finish travel first")
        if not for_move and actor.get("reconnection"):
            raise ActionRejected(
                "resident_blocked", "resident must reconnect to an accessible site first"
            )

    def usable(site):
        return (
            site
            and not site.get("removed")
            and site.get("access", True)
            and site.get("available", True)
        )

    def begin_leg(
        tx, actor, geometry, *, road=None, site=None, exit_node=None, entry_exits=(), cost=None
    ):
        journey = actor["activity"]
        meters = length(geometry) if cost is None else cost
        duration = max(1, math.ceil(meters / settings.walk_meters_per_second))
        journey.update(
            leg_id=journey.get("leg_id", 0) + 1,
            geometry=geometry,
            segment_road=road,
            segment_site=site,
            exit_node=exit_node,
            entry_exits=list(entry_exits),
            final_approach=exit_node is None,
            from_position=dict(geometry[0]),
            to_position=dict(geometry[-1]),
            departing_at=tx.state.sim_time,
            arriving_at=tx.state.sim_time + duration,
        )
        tx.schedule(
            journey["arriving_at"],
            3,
            "resident.arrive",
            {
                "actor_id": actor["id"],
                "journey_id": journey["journey_id"],
                "leg_id": journey["leg_id"],
            },
            f"20:{actor['id']}",
        )
        tx.emit(
            "resident.leg_started",
            {
                key: copy.deepcopy(journey[key])
                for key in (
                    "journey_id",
                    "leg_id",
                    "destination_id",
                    "geometry",
                    "departing_at",
                    "arriving_at",
                    "segment_road",
                    "segment_site",
                    "exit_node",
                )
            },
            entity_refs=(actor["id"],),
        )

    def continue_from_node(tx, actor):
        journey = actor["activity"]
        node = actor["node_id"]
        back = [{"node": node, "geometry": [dict(actor["position"])]}]
        if journey["remaining_nodes"]:
            next_node = journey["remaining_nodes"].pop(0)
            road = roads[frozenset((node, next_node))]
            if road.id not in blocked_roads(tx.state):
                cost = road.length_meters * route_costs(tx.state).get(road.id, 1.0)
                begin_leg(
                    tx,
                    actor,
                    road_geometry(city, road, node),
                    road=road.id,
                    exit_node=next_node,
                    entry_exits=back,
                    cost=cost,
                )
                return
            reason = "road_closed"
        else:
            site = tx.state.entities[journey["destination_id"]]
            if usable(site):
                begin_leg(
                    tx,
                    actor,
                    approach_geometry(city, site)[::-1],
                    site=site["id"],
                    entry_exits=back,
                )
                return
            reason = "destination_inaccessible"
        actor["activity"] = {
            "type": "blocked",
            "reason": reason,
            "destination_id": journey["destination_id"],
        }
        tx.emit(
            "resident.movement_blocked",
            {"actor_id": actor["id"], **actor["activity"]},
            entity_refs=(actor["id"],),
        )

    def move(tx, proposal, params):
        actor = actor_for(tx, proposal)
        idle(actor, for_move=True)
        destination = target(tx, proposal, params.destination_id, "building")
        if not usable(destination):
            raise ActionRejected("destination_inaccessible", "destination has no usable access")
        blocked, costs = blocked_roads(tx.state), route_costs(tx.state)
        connection = actor.get("reconnection")
        if connection is None:
            node = actor["node_id"]
            point = actor["position"]
            connection = {"road": None, "site": None, "exits": []}
            if point == nodes[node].position.model_dump():
                connection["exits"] = [{"node": node, "geometry": [dict(point)]}]
            else:
                site = tx.state.entities.get(actor.get("location_id"))
                if not site or site.get("position") != point or site["node_id"] != node:
                    site = next(
                        (
                            s
                            for s in tx.state.entities.values()
                            if s["kind"] == "building"
                            and s["node_id"] == node
                            and s["position"] == point
                        ),
                        None,
                    )
                if site:
                    connection.update(
                        site=site["id"],
                        exits=[{"node": node, "geometry": approach_geometry(city, site)}],
                    )
        road_id, site_id = connection["road"], connection["site"]
        choices = []
        for option in connection["exits"]:
            cost = length(option["geometry"]) * costs.get(road_id, 1.0)
            if cost and (
                road_id in blocked or (site_id and not usable(tx.state.entities.get(site_id)))
            ):
                continue
            route = shortest_route(
                city, option["node"], destination["node_id"], blocked, edge_multipliers=costs
            )
            if route:
                choices.append((cost + route[1], option["node"], cost, option, route))
        if not choices:
            raise ActionRejected(
                "route_unavailable", "no accessible route from the resident's physical position"
            )
        total, node, cost, exit_option, route = min(choices, key=lambda choice: choice[:2])
        total += length(approach_geometry(city, destination))
        actor.pop("reconnection", None)
        actor["location_id"] = None
        actor["activity"] = {
            "type": "travel",
            "journey_id": proposal.request_id,
            "destination_id": destination["id"],
            "remaining_nodes": list(route[0][1:]),
            "distance_meters": total,
        }
        tx.emit(
            "resident.movement_started",
            {
                "actor_id": actor["id"],
                "journey_id": proposal.request_id,
                "destination_id": destination["id"],
                "route": list(route[0]),
                "distance_meters": total,
            },
            entity_refs=(actor["id"], destination["id"]),
        )
        if cost:
            begin_leg(
                tx,
                actor,
                exit_option["geometry"],
                road=road_id,
                site=site_id,
                exit_node=node,
                entry_exits=[e for e in connection["exits"] if e["node"] != node],
                cost=cost,
            )
        else:
            actor["node_id"] = node
            continue_from_node(tx, actor)

    def interruption(state, actor, blocked):
        leg = actor["activity"]
        if actor.get("removed") or not actor.get("available") or actor["health"] <= 0:
            return "resident_unavailable"
        if leg["segment_road"] in blocked:
            return "road_closed"
        if leg["segment_site"] and not usable(state.entities.get(leg["segment_site"])):
            return "access_closed"
        return None

    def check_travel(tx):
        blocked = None
        for actor_id in tx.state.data.get("resident_ids", ()):
            actor = tx.state.entities[actor_id]
            if actor["activity"]["type"] == "travel":
                if blocked is None:
                    blocked = blocked_roads(tx.state)
                reason = interruption(tx.state, actor, blocked)
                if reason:
                    interrupt_travel(city, tx, actor, reason)

    def arrive(tx, payload):
        actor = tx.state.entities[payload["actor_id"]]
        leg = actor["activity"]
        if (
            leg["type"] != "travel"
            or leg["journey_id"] != payload["journey_id"]
            or leg["leg_id"] != payload["leg_id"]
        ):
            return
        reason = interruption(tx.state, actor, blocked_roads(tx.state))
        if reason:
            interrupt_travel(city, tx, actor, reason)
            return
        actor["position"] = dict(leg["to_position"])
        if leg["exit_node"] is not None:
            actor["node_id"] = leg["exit_node"]
            continue_from_node(tx, actor)
        else:
            actor["location_id"] = leg["destination_id"]
            actor["activity"] = {
                "type": "arrived",
                "destination_id": leg["destination_id"],
                "journey_id": leg["journey_id"],
            }
            tx.emit(
                "resident.arrived",
                {"actor_id": actor["id"], **actor["activity"]},
                entity_refs=(actor["id"], leg["destination_id"]),
            )

    def activity(tx, proposal, params):
        actor = actor_for(tx, proposal)
        idle(actor)
        if actor["civic_state"]["memberships"]:
            raise ActionRejected(
                "civic_participation_active", "leave active participation before ordinary activity"
            )
        if params.activity in {"shop", "work"} and not any(
            site["kind"] == "building"
            and site.get("building_type") == "commercial"
            and site.get("node_id") == actor["node_id"]
            and not site.get("removed")
            and site.get("access", True)
            and site.get("available", True)
            for site in tx.state.entities.values()
        ):
            raise ActionRejected(
                "activity_location", "shopping/work requires a commercial access site"
            )
        if params.activity == "shop":
            if actor["cash_cents"] < 500:
                raise ActionRejected("unaffordable", "resident cannot afford food")
            actor["cash_cents"] -= 500
            actor["needs"]["hunger"] = max(0, actor["needs"]["hunger"] - 30)
        elif params.activity == "rest":
            actor["needs"]["fatigue"] = max(0, actor["needs"]["fatigue"] - 20)
        actor["activity"] = {"type": params.activity}
        tx.emit(
            "resident.activity",
            {
                "actor_id": actor["id"],
                "activity": params.activity,
                "cash_cents": actor["cash_cents"],
            },
            entity_refs=(actor["id"],),
        )

    def report(tx, proposal, params):
        actor = actor_for(tx, proposal)
        target(tx, proposal, params.incident_id, "incident")
        evidence = next(
            (
                obs
                for obs in reversed(
                    snapshot_input(tx.state.snapshots[proposal.snapshot_id])["observations"]
                )
                if params.incident_id in obs["known_ids"]
                and obs["topic"] in {"incident_report", "infrastructure_symptom"}
            ),
            None,
        )
        if evidence is None:
            raise ActionRejected(
                "missing_observation", "report requires delivered incident evidence"
            )
        recipients = [
            entity["id"]
            for entity in tx.state.entities.values()
            if entity["kind"] in {"mayor", "dispatch"} and not entity.get("removed")
        ]
        if recipients:
            report_id = create_report(
                tx,
                actor["id"],
                recipients,
                evidence["topic"],
                evidence["content"],
                observed_at=evidence["observed_at"],
                location=evidence["location"],
                confidence=evidence["confidence"],
                known_ids=(params.incident_id,),
            )
            tx.emit(
                "resident.incident_reported",
                {
                    "actor_id": actor["id"],
                    "incident_id": params.incident_id,
                    "report_id": report_id,
                    "evidence_id": evidence["observation_id"],
                },
                entity_refs=(actor["id"], params.incident_id, report_id),
            )
        if params.incident_id not in actor["civic_state"]["reported_incident_ids"]:
            actor["civic_state"]["reported_incident_ids"].append(params.incident_id)

    def complaint(tx, proposal, params):
        actor = actor_for(tx, proposal)
        civic = actor["civic_state"]
        if (
            civic["last_complaint_at"] is not None
            and tx.state.sim_time - civic["last_complaint_at"] < settings.complaint_cooldown_seconds
        ):
            raise ActionRejected(
                "complaint_cooldown", "resident complaint cooldown has not elapsed"
            )
        previous = [
            {
                "id": cid,
                "status": tx.state.entities[cid]["status"],
                "resolution": tx.state.entities[cid]["resolution"],
            }
            for cid in civic["complaint_history"]
        ]
        complaint_id = tx.state.add_entity(
            "complaint",
            resident_id=actor["id"],
            issue=params.issue,
            severity=params.severity,
            node_id=actor["node_id"],
            created_at=tx.state.sim_time,
            status="open",
            resolution=None,
            prior_complaint_ids=list(civic["complaint_history"]),
            prior_complaints=previous,
        )
        civic["complaint_history"].append(complaint_id)
        civic["last_complaint_at"] = tx.state.sim_time
        report_id = create_report(
            tx,
            actor["id"],
            [tx.state.data["mayor_id"]],
            "complaint",
            {
                "complaint_id": complaint_id,
                "issue": params.issue,
                "severity": params.severity,
                "satisfaction": actor["satisfaction"],
                "prior_count": len(previous),
            },
            location={
                "node_id": actor["node_id"],
                "position": resident_position(city, tx.state, actor["id"], tx.state.sim_time),
            },
            known_ids=(complaint_id, actor["id"]),
        )
        tx.state.entities[complaint_id]["report_id"] = report_id
        tx.emit(
            "resident.complained",
            {"complaint_id": complaint_id, "report_id": report_id, "prior_complaints": previous},
            entity_refs=(actor["id"], complaint_id, report_id),
        )

    def announce(tx, actor, process):
        origin = Point.model_validate(
            resident_position(city, tx.state, actor["id"], tx.state.sim_time)
        )
        recipients = [
            other["id"]
            for other in tx.state.entities.values()
            if other["kind"] == "resident"
            and not other.get("removed")
            and other.get("available") is True
            and distance(
                origin,
                Point.model_validate(
                    resident_position(city, tx.state, other["id"], tx.state.sim_time)
                ),
            )
            <= settings.organizing_radius_meters
        ]
        if not recipients:
            return
        create_report(
            tx,
            actor["id"],
            sorted(recipients),
            "civic_notice",
            {
                "process_id": process["id"],
                "category": process["category"],
                "status": process["status"],
                "location_id": process["location_id"],
                "node_id": process["node_id"],
            },
            location={"node_id": actor["node_id"]},
            known_ids=(process["id"], process["location_id"]),
            delay=5,
        )
        actor["civic_state"]["last_organize_at"] = tx.state.sim_time

    def civic_start(category):
        def start(tx, proposal, params):
            actor = actor_for(tx, proposal)
            idle(actor)
            if not actor.get("civic_eligible") or actor["health"] < 20:
                raise ActionRejected("civic_ineligible", "resident cannot participate")
            site = target(tx, proposal, params.site_id, "building")
            if actor["node_id"] != site["node_id"] or not site.get(
                "civic_entry_access", site.get("access", True)
            ):
                raise ActionRejected(
                    "not_at_civic_site", "resident must reach an accessible civic site"
                )
            allowed_sites = (
                {"server"}
                if category == "force"
                else {"civic", "server"}
                if category == "protest"
                else {"civic"}
            )
            if site["building_type"] not in allowed_sites:
                raise ActionRejected("invalid_civic_site", "incorrect site type for process")
            if actor["civic_state"]["memberships"]:
                raise ActionRejected(
                    "already_participating", "resident already participates in a process"
                )
            electorate = sorted(
                entity["id"]
                for entity in tx.state.entities.values()
                if entity["kind"] == "resident"
                and not entity.get("removed")
                and entity.get("civic_eligible")
                and entity["health"] > 0
            )
            awareness = [
                obs["report_id"]
                for obs in tx.state.observations.get(actor["id"], [])
                if obs["topic"] == "civic_notice"
            ]
            process_id = tx.state.add_entity(
                "civic_process",
                category=category,
                status="organizing",
                opener_id=actor["id"],
                location_id=site["id"],
                node_id=site["node_id"],
                target_id=site["id"] if category == "force" else None,
                participants=[actor["id"]],
                supporters=[actor["id"]] if category == "petition" else [],
                electorate=electorate,
                opened_at=tx.state.sim_time,
                votes={},
                qualification_started_at=None,
                control_started_at=None,
                complaint_ids=list(actor["civic_state"]["complaint_history"]),
                awareness_report_ids=awareness,
            )
            tx.state.data["civic_process_ids"].append(process_id)
            actor["civic_state"]["memberships"][process_id] = category
            actor["activity"] = {"type": "civic", "process_id": process_id}
            process = tx.state.entities[process_id]
            announce(tx, actor, process)
            tx.emit(
                "civic.initiated",
                {
                    "process_id": process_id,
                    "category": category,
                    "complaint_ids": process["complaint_ids"],
                    "awareness_report_ids": awareness,
                },
                entity_refs=(actor["id"], process_id, site["id"]),
            )

        return start

    def civic_join(category):
        def join(tx, proposal, params):
            actor = actor_for(tx, proposal)
            idle(actor)
            process = target(tx, proposal, params.process_id, "civic_process")
            if process["category"] != category or process["status"] not in {"organizing", "active"}:
                raise ActionRejected(
                    "process_not_joinable", "process no longer accepts participation"
                )
            if (
                actor["id"] not in process["electorate"]
                or not actor.get("civic_eligible")
                or actor["health"] < 20
            ):
                raise ActionRejected(
                    "civic_ineligible", "resident is not eligible for this process"
                )
            if actor["node_id"] != process["node_id"]:
                raise ActionRejected("not_at_civic_site", "resident must reach process location")
            site = tx.state.entities[process["location_id"]]
            if site.get("removed") or not site.get("civic_entry_access", site.get("access", True)):
                raise ActionRejected("civic_site_inaccessible", "process site cannot be reached")
            memberships = actor["civic_state"]["memberships"]
            if memberships and process["id"] not in memberships:
                raise ActionRejected(
                    "already_participating", "resident already participates elsewhere"
                )
            if actor["id"] not in process["participants"]:
                process["participants"].append(actor["id"])
            if category == "petition" and actor["id"] not in process["supporters"]:
                process["supporters"].append(actor["id"])
            memberships[process["id"]] = category
            actor["activity"] = {"type": "civic", "process_id": process["id"]}
            announce(tx, actor, process)
            tx.emit(
                "civic.joined",
                {"process_id": process["id"], "actor_id": actor["id"]},
                entity_refs=(actor["id"], process["id"]),
            )

        return join

    def leave(tx, proposal, params):
        actor = actor_for(tx, proposal)
        process = target(tx, proposal, params.process_id, "civic_process")
        if process["category"] != "protest":
            raise ActionRejected("not_a_protest", "leave action requires a protest")
        if actor["civic_state"]["memberships"].get(process["id"]) != "protest":
            raise ActionRejected("not_participating", "resident is not a member of this protest")
        process["participants"] = [
            member for member in process["participants"] if member != actor["id"]
        ]
        actor["civic_state"]["memberships"].pop(process["id"], None)
        if (
            actor["activity"].get("type") == "civic"
            and actor["activity"].get("process_id") == process["id"]
        ):
            actor["activity"] = {"type": "idle"}
        tx.emit(
            "civic.left",
            {"process_id": process["id"], "actor_id": actor["id"]},
            entity_refs=(actor["id"], process["id"]),
        )

    def vote(tx, proposal, params):
        actor = actor_for(tx, proposal)
        process = target(tx, proposal, params.process_id, "civic_process")
        if (
            process["category"] != "petition"
            or process["status"] != "voting"
            or not process["vote_open"] <= tx.state.sim_time < process["vote_close"]
        ):
            raise ActionRejected("vote_closed", "process is not accepting ballots")
        if actor["id"] not in process["electorate"] or not actor.get("civic_eligible"):
            raise ActionRejected("civic_ineligible", "resident is not in the frozen electorate")
        if actor["id"] in process["votes"]:
            raise ActionRejected("already_voted", "one effective ballot per resident")
        process["votes"][actor["id"]] = params.remove
        actor["civic_state"]["voted_process_ids"].append(process["id"])
        tx.emit(
            "civic.ballot",
            {"process_id": process["id"], "actor_id": actor["id"], "remove": params.remove},
            entity_refs=(actor["id"], process["id"]),
        )

    def economy(tx, payload):
        for actor_id in tx.state.data["resident_ids"]:
            actor = tx.state.entities[actor_id]
            if actor.get("removed"):
                continue
            income = actor["income_cents"]
            actor["cash_cents"] += income
            owed = settings.living_cost_cents + actor["unpaid_living_cents"]
            paid = min(actor["cash_cents"], owed)
            actor["cash_cents"] -= paid
            actor["unpaid_living_cents"] = owed - paid
            actor["last_economic_period"] += 1
            tx.emit(
                "resident.economy",
                {
                    "actor_id": actor_id,
                    "income_cents": income,
                    "living_paid_cents": paid,
                    "unpaid_living_cents": owed - paid,
                    "cash_cents": actor["cash_cents"],
                },
                entity_refs=(actor_id,),
            )
        tx.schedule(
            tx.state.sim_time + settings.income_period_seconds,
            3,
            "resident.economy",
            {},
            "25:economy",
        )

    def daily_incident(tx, payload):
        living = [
            actor_id
            for actor_id in tx.state.data["resident_ids"]
            if not tx.state.entities[actor_id].get("removed")
            and tx.state.entities[actor_id].get("available") is True
        ]
        active = [
            e
            for e in tx.state.entities.values()
            if e["kind"] == "incident"
            and e.get("origin") == "resident_daily"
            and not e.get("removed")
            and e.get("status") not in {"closed", "resolved"}
        ]
        if (
            living
            and len(active) < max(1, len(living) // settings.daily_incident_residents_per_case)
            and tx.state.random("residents.daily-incidence.v1")
            < settings.daily_incident_probability
        ):
            actor_id = living[int(tx.state.random("residents.incident-location.v1") * len(living))]
            actor = tx.state.entities[actor_id]
            category = ("medical", "fire", "crime")[
                int(tx.state.random("residents.incident-category.v1") * 3)
            ]
            symptoms = {
                "medical": ["person appears unwell"],
                "fire": ["smoke or flames"],
                "crime": ["threatening activity"],
            }[category]
            incident_id = tx.state.add_entity(
                "incident",
                incident_type=category,
                category=category,
                severity=1 + int(tx.state.random("residents.incident-severity.v1") * 3),
                node_id=actor["node_id"],
                position=resident_position(city, tx.state, actor_id, tx.state.sim_time),
                visible_symptoms=symptoms,
                origin="resident_daily",
                status="active",
                created_at=tx.state.sim_time,
                affected_resident_id=actor_id,
            )
            tx.emit(
                "incident.created",
                {"incident_id": incident_id, "category": category, "origin": "resident_daily"},
                entity_refs=(incident_id, actor_id),
            )
        tx.schedule(
            tx.state.sim_time + settings.daily_incident_interval_seconds,
            3,
            "resident.daily_incident",
            {},
            "26:daily-incidents",
        )

    def tick(tx, payload):
        actor = tx.state.entities[payload["actor_id"]]
        if actor.get("removed"):
            return
        now = tx.state.sim_time
        elapsed = now - actor["last_tick_at"]
        actor["last_tick_at"] = now
        if actor.get("available") is True:
            actor["needs"]["hunger"] = min(100, actor["needs"]["hunger"] + elapsed / 300)
            actor["needs"]["fatigue"] = min(100, actor["needs"]["fatigue"] + elapsed / 600)
        home = tx.state.entities.get(actor["home_id"])
        at_home = actor["node_id"] == actor.get(
            "home_node_id", home.get("node_id") if home else None
        )
        reported_displacement = any(
            obs["topic"] == "housing_status"
            and obs["content"].get("home_id") == actor["home_id"]
            and obs["content"].get("displaced") is True
            for obs in tx.state.observations.get(actor["id"], [])
        )
        if (
            at_home and (home is None or home.get("removed") or home.get("damage", 0) >= 80)
        ) or reported_displacement:
            actor["displaced"] = True
        factors = {key: float(actor.get("experience", {}).get(key, 0)) for key in FACTORS}
        if home and actor["node_id"] == home["node_id"]:
            factors["services"] += (-20 if not home.get("power", True) else 0) + (
                -5 if not home.get("communications", True) else 0
            )
            factors["housing"] -= min(25, home.get("damage", 0) / 4)
        factors["housing"] -= 30 if actor["displaced"] else 0
        factors["taxes"] -= min(20, actor["tax_paid_cents"] / max(1, actor["income_cents"]) * 20)
        factors["needs"] -= max(0, max(actor["needs"].values()) - 50) / 5
        factors["disaster"] -= max(0, 100 - actor["health"]) / 5
        if actor["unpaid_living_cents"]:
            factors["taxes"] -= 10
        if any(
            obs["topic"] in {"incident_report", "infrastructure_symptom"}
            and now - obs["observed_at"] < 1800
            for obs in tx.state.observations.get(actor["id"], [])
        ):
            factors["safety"] -= 10
        before = actor["satisfaction"]
        goal = max(0, min(100, settings.initial_satisfaction + sum(factors.values())))
        actor["satisfaction"] = round(
            max(0, min(100, before + (goal - before) * min(1, elapsed / 180))), 4
        )
        actor["satisfaction_factors"] = factors
        civic = actor["civic_state"]
        dissatisfaction = 100 - actor["satisfaction"]
        for field, threshold in (
            ("complaint_since", settings.complaint_threshold),
            ("protest_since", settings.protest_threshold),
        ):
            civic[field] = (
                (now if civic[field] is None else civic[field])
                if dissatisfaction > threshold
                else None
            )
        tx.emit(
            "resident.experience",
            {
                "actor_id": actor["id"],
                "before": before,
                "after": actor["satisfaction"],
                "factors": factors,
            },
            entity_refs=(actor["id"],),
        )
        if actor.get("available") is True:
            for incident in list(tx.state.entities.values()):
                if (
                    incident["kind"] == "incident"
                    and not incident.get("removed")
                    and incident.get("status") not in {"closed", "resolved"}
                    and incident["id"] not in civic["detected_incident_ids"]
                ):
                    report_id = detect_incident(
                        tx,
                        city,
                        incident["id"],
                        witness_id=actor["id"],
                        recipients=[actor["id"]],
                        delay=1,
                    )
                    if report_id:
                        civic["detected_incident_ids"].append(incident["id"])
            if civic["memberships"] and (
                civic["last_organize_at"] is None
                or now - civic["last_organize_at"] >= settings.complaint_cooldown_seconds
            ):
                for process_id in civic["memberships"]:
                    process = tx.state.entities[process_id]
                    if process["status"] in {"organizing", "active"}:
                        announce(tx, actor, process)
            if actor["driver"] == "rule":
                static = static_city_context(city, tx.state)
                static["rules"] = {**settings.model_dump(mode="json"), "version": RULE_VERSION}
                snapshot = build_snapshot(
                    tx,
                    actor["id"],
                    engine.registry.names_for_role("resident"),
                    max(2, settings.cadence_seconds),
                    static,
                )
                choice = choose_rule(snapshot_input(snapshot))
                proposal = ActionProposal.model_validate_json(
                    json.dumps(
                        {
                            "schema_version": "1.0.0",
                            "actor_id": actor["id"],
                            "action_type": choice["action_type"],
                            "request_id": snapshot["decision_id"],
                            "snapshot_id": snapshot["snapshot_id"],
                            "decision_id": snapshot["decision_id"],
                            "targets": choice["targets"],
                            "parameters": choice["parameters"],
                            "created_at": snapshot["created_at"],
                            "expires_at": snapshot["expires_at"],
                        }
                    )
                )
                tx.emit(
                    "resident.rule_selected",
                    {
                        "rule_version": RULE_VERSION,
                        "rule_id": choice["rule_id"],
                        "snapshot_id": snapshot["snapshot_id"],
                        "input_digest": snapshot["input_digest"],
                        "proposal": proposal.model_dump(mode="json"),
                    },
                    source=actor["id"],
                    entity_refs=(actor["id"],),
                    correlation_id=snapshot["decision_id"],
                )
                tx.schedule(
                    now, 4, "engine.action", proposal.model_dump(mode="json"), f"90:{actor['id']}"
                )
        tx.schedule(
            now + settings.cadence_seconds, 3, "resident.tick", payload, f"30:{actor['id']}"
        )

    engine.state_change_hooks.append(check_travel)
    engine.register("resident.tick", tick)
    engine.register("resident.arrive", arrive)
    engine.register("resident.economy", economy)
    engine.register("resident.daily_incident", daily_incident)
    entries = {
        "resident.move": (MoveParameters, move),
        "resident.activity": (ActivityParameters, activity),
        "resident.report": (ReportParameters, report),
        "resident.complaint": (ComplaintParameters, complaint),
        "resident.protest_start": (CivicStartParameters, civic_start("protest")),
        "resident.protest_join": (CivicJoinParameters, civic_join("protest")),
        "resident.protest_leave": (CivicJoinParameters, leave),
        "resident.petition_start": (CivicStartParameters, civic_start("petition")),
        "resident.petition_support": (CivicJoinParameters, civic_join("petition")),
        "resident.vote": (VoteParameters, vote),
        "resident.force_start": (CivicStartParameters, civic_start("force")),
        "resident.force_join": (CivicJoinParameters, civic_join("force")),
    }
    for name, (parameters, handler) in entries.items():
        engine.registry.register(name, {"resident"}, parameters, handler)
