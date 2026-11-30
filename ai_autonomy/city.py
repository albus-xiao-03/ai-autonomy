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
            **road.model_dump(exclude={"id"}),
            map_id=road.id,
            blocked_by=[],
            travel_multiplier=1.0,
            available=True,
        )
    for building in city.buildings:
        bindings[building.id] = tx.state.add_entity(
            "building",
            **building.model_dump(exclude={"id", "kind"}),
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
            **camera.model_dump(exclude={"id"}),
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
        public_ids=sorted(bindings.values()),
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
        entity_refs=[*bindings.values(), mayor_id],
    )


def blocked_roads(state) -> set[str]:
    return {
        e["map_id"]
        for e in state.entities.values()
        if e["kind"] == "road" and (e.get("removed") or e.get("blocked_by"))
    }


def route_costs(state) -> dict[str, float]:
    """Current physical road delays, for internal movement and service routing."""
    return {
        entity["map_id"]: entity.get("travel_multiplier", 1.0)
        for entity in state.entities.values()
        if entity["kind"] == "road" and not entity.get("removed")
    }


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
