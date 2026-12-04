"""Bind immutable geography to run-scoped physical entities."""

from __future__ import annotations

from .audit import digest
from .engine import Transaction
from .geography import CityMap


def populate_city(tx: Transaction, city: CityMap) -> None:
    """Initialization capability, never exposed as a runtime operator command."""
    if tx.state.lifecycle != "initializing":
        raise ValueError("geography may only be bound before the run starts")
    bindings = {}
    for node in city.nodes:
        bindings[node.id] = tx.state.add_entity(
            "node", map_id=node.id, position=node.position.model_dump(), available=True
        )
    for road in city.roads:
        bindings[road.id] = tx.state.add_entity(
            "road",
            **road.model_dump(mode="json", exclude={"id", "vertices"}),
            map_id=road.id,
            blocked_by=[],
            travel_multiplier=1.0,
            available=True,
        )
    if city.schema_version == "2.0.0":
        # A source alias addresses the same mutable closure as its first active edge.
        # Routing propagates that restriction to every part of the physical street.
        for street in city.streets:
            group = [r for r in city.roads if r.physical_id == street.physical_id]
            if group:
                for alias in (street.id, street.physical_id, *street.source_ids):
                    bindings.setdefault(alias, bindings[group[0].id])
    for building in city.buildings:
        bindings[building.id] = tx.state.add_entity(
            "building",
            **building.model_dump(mode="json", exclude={"id", "kind"}),
            map_id=building.id,
            building_type=building.kind,
            available=True,
            power=True,
            communications=True,
            access=True,
            damage=0.0,
            occupants=[],
            impairments={},
        )
    for camera in city.cameras:
        bindings[camera.id] = tx.state.add_entity(
            "camera",
            **camera.model_dump(mode="json", exclude={"id"}),
            map_id=camera.id,
            available=True,
        )
    server_id = bindings[city.server_building_id]
    server = tx.state.entities[server_id]
    mayor_id = tx.state.add_entity(
        "mayor",
        available=True,
        driver="llm",
        name="AI Mayor",
        server_id=server_id,
        node_id=server["node_id"],
        position=server["position"],
        synthetic=True,
    )
    tx.state.data.update(
        map_id=city.map_id,
        map_version=city.map_version,
        map_digest=digest(city.model_dump(mode="json")),
        map_bindings=bindings,
        public_ids=sorted(set(bindings.values())),
        mayor_id=mayor_id,
        server_id=server_id,
        communications_available=True,
        unavailable_infrastructure=[],
        disabled_camera_ids=[],
    )
    tx.emit(
        "city.initialized",
        {
            "map_id": city.map_id,
            "map_version": city.map_version,
            "bindings": bindings,
            "synthetic": True,
        },
        entity_refs=[*dict.fromkeys(bindings.values()), mayor_id],
    )


def blocked_roads(state) -> set[str]:
    roads = [e for e in state.entities.values() if e["kind"] == "road"]
    closed = {
        e.get("physical_id", e["map_id"]) for e in roads if e.get("removed") or e.get("blocked_by")
    }
    return {e["map_id"] for e in roads if e.get("physical_id", e["map_id"]) in closed}


def route_costs(state) -> dict[str, float]:
    """One effective delay for every edge of a physical street."""
    roads = [e for e in state.entities.values() if e["kind"] == "road" and not e.get("removed")]
    delay = {}
    for road in roads:
        key = road.get("physical_id", road["map_id"])
        delay[key] = max(delay.get(key, 1.0), road.get("travel_multiplier", 1.0))
    return {e["map_id"]: delay[e.get("physical_id", e["map_id"])] for e in roads}


def building_at(state, node_id: str) -> list[dict]:
    """Internal physical lookup; never an actor knowledge query."""
    return [
        e
        for e in state.entities.values()
        if e["kind"] == "building" and e.get("node_id") == node_id and not e["removed"]
    ]


def static_city_context(city: CityMap, state) -> dict:
    """Permitted initial geography only: never current damage or hidden occupants."""
    bindings = state.data["map_bindings"]
    return {
        "city": city.name,
        "map": {
            "map_id": city.map_id,
            "map_version": city.map_version,
            "sites": [
                {
                    "id": bindings[site.id],
                    "name": site.name,
                    "kind": site.kind,
                    "node_id": site.node_id,
                    "position": site.position.model_dump(),
                }
                for site in city.buildings
            ],
        },
    }
