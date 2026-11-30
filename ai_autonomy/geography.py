"""Immutable offline geography, deterministic routes, and utility dependencies.

Run-specific outages, construction, movement and camera availability remain in
the authoritative world state. These helpers only interpret immutable map data
and explicit current restrictions passed by their caller.
"""

from __future__ import annotations

import heapq
import json
import math
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

MapId = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]*$", max_length=128)]
FiniteCoordinate = Annotated[float, Field(allow_inf_nan=False, ge=-100_000, le=100_000)]
PositiveLength = Annotated[float, Field(gt=0, allow_inf_nan=False)]
NonNegativeLength = Annotated[float, Field(ge=0, allow_inf_nan=False)]
Version = Annotated[str, Field(pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$")]
DEFAULT_MAP_PATH = Path(__file__).resolve().parent.parent / "maps" / "boston-v1.json"


class GeoRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, hide_input_in_errors=True)


class Point(GeoRecord):
    x: FiniteCoordinate
    z: FiniteCoordinate


class Provenance(GeoRecord):
    method: Literal["hand_authored_synthetic"]
    license: Literal["MIT"]
    imported_assets: tuple[str, ...]
    scope: str
    simplifications: tuple[str, ...]
    synthetic_data_notice: str


class Area(GeoRecord):
    id: MapId
    name: Annotated[str, Field(min_length=1)]
    polygon: Annotated[tuple[Point, ...], Field(min_length=3)]

    @model_validator(mode="after")
    def polygon_has_area(self) -> Self:
        points = self.polygon
        area = abs(
            sum(
                p.x * points[(i + 1) % len(points)].z - points[(i + 1) % len(points)].x * p.z
                for i, p in enumerate(points)
            )
        )
        if area == 0:
            raise ValueError("polygon must enclose nonzero area")
        return self


class Node(GeoRecord):
    id: MapId
    name: str
    neighborhood_id: MapId
    position: Point


class Road(GeoRecord):
    id: MapId
    start: MapId
    end: MapId
    length_meters: PositiveLength
    width_meters: PositiveLength
    connection_kind: Literal["street", "bridge", "tunnel"]


class Building(GeoRecord):
    id: MapId
    name: str
    kind: Literal[
        "residential",
        "civic",
        "commercial",
        "fd",
        "pd",
        "emt",
        "server",
        "power",
        "communications",
        "gas",
    ]
    neighborhood_id: MapId
    node_id: MapId
    position: Point
    width_meters: PositiveLength
    depth_meters: PositiveLength
    height_meters: PositiveLength
    elevation_meters: NonNegativeLength
    coastal: bool


class Camera(GeoRecord):
    id: MapId
    node_id: MapId
    position: Point
    radius_meters: PositiveLength


class Dependency(GeoRecord):
    provider_id: MapId
    consumer_id: MapId
    service: Literal["power", "communications", "gas"]


class CityMap(GeoRecord):
    schema_version: Literal["1.0.0"]
    map_id: MapId
    map_version: Version
    name: str
    units: Literal["meters"]
    provenance: Provenance
    neighborhoods: Annotated[tuple[Area, ...], Field(min_length=1)]
    water_features: Annotated[tuple[Area, ...], Field(min_length=1)]
    nodes: Annotated[tuple[Node, ...], Field(min_length=2)]
    roads: Annotated[tuple[Road, ...], Field(min_length=1)]
    buildings: Annotated[tuple[Building, ...], Field(min_length=1)]
    cameras: Annotated[tuple[Camera, ...], Field(min_length=1)]
    dependencies: tuple[Dependency, ...]
    hidden_site_id: MapId
    server_building_id: MapId

    @model_validator(mode="after")
    def coherent_geography(self) -> Self:
        groups = (
            self.neighborhoods,
            self.water_features,
            self.nodes,
            self.roads,
            self.buildings,
            self.cameras,
        )
        ids = [item.id for group in groups for item in group]
        if len(ids) != len(set(ids)):
            raise ValueError("map-local IDs must be unique across all entity kinds")
        neighborhoods = {item.id for item in self.neighborhoods}
        nodes = {item.id: item for item in self.nodes}
        buildings = {item.id: item for item in self.buildings}
        cameras = {item.id: item for item in self.cameras}
        for node in self.nodes:
            if node.neighborhood_id not in neighborhoods:
                raise ValueError(f"node {node.id} references an unknown neighborhood")

        adjacency: dict[str, set[str]] = defaultdict(set)
        road_pairs: set[tuple[str, str]] = set()
        for road in self.roads:
            if road.start not in nodes or road.end not in nodes or road.start == road.end:
                raise ValueError(f"road {road.id} has an invalid endpoint")
            pair = tuple(sorted((road.start, road.end)))
            if pair in road_pairs:
                raise ValueError("parallel road endpoint pairs require a future map schema")
            road_pairs.add(pair)
            straight = distance(nodes[road.start].position, nodes[road.end].position)
            if straight == 0 or road.length_meters + 1e-9 < straight:
                raise ValueError(f"road {road.id} is shorter than its endpoint separation")
            adjacency[road.start].add(road.end)
            adjacency[road.end].add(road.start)
        visited: set[str] = set()
        pending = [self.nodes[0].id]
        while pending:
            current = pending.pop()
            if current not in visited:
                visited.add(current)
                pending.extend(adjacency[current] - visited)
        if visited != set(nodes):
            raise ValueError(f"initial road graph is disconnected: {sorted(set(nodes) - visited)}")

        for building in self.buildings:
            if building.node_id not in nodes or building.neighborhood_id not in neighborhoods:
                raise ValueError(f"building {building.id} has an unknown node/neighborhood")
            if nodes[building.node_id].neighborhood_id != building.neighborhood_id:
                raise ValueError(f"building {building.id} and access node disagree on neighborhood")
            if distance(building.position, nodes[building.node_id].position) > 250:
                raise ValueError(f"building {building.id} is over 250 meters from its access node")
        if not {
            "residential",
            "commercial",
            "civic",
            "fd",
            "pd",
            "emt",
            "power",
            "communications",
            "gas",
        } <= {item.kind for item in self.buildings}:
            raise ValueError(
                "map lacks a required residential, commercial, civic, service or utility facility"
            )
        server = buildings.get(self.server_building_id)
        if server is None or server.kind != "server":
            raise ValueError("designated server building must reference a server facility")
        hidden = buildings.get(self.hidden_site_id)
        if hidden is None:
            raise ValueError("hidden site must reference a building")
        for camera in self.cameras:
            if camera.node_id not in nodes:
                raise ValueError(f"camera {camera.id} references an unknown node")
            if distance(camera.position, nodes[camera.node_id].position) > 250:
                raise ValueError(f"camera {camera.id} is over 250 meters from its access node")
            if distance(camera.position, hidden.position) <= camera.radius_meters:
                raise ValueError("hidden site must lie outside all initial camera coverage")

        consumers = set(buildings) | set(cameras)
        seen_dependencies: set[tuple[str, str, str]] = set()
        graph: dict[str, set[str]] = defaultdict(set)
        services: dict[str, set[str]] = defaultdict(set)
        for edge in self.dependencies:
            provider = buildings.get(edge.provider_id)
            if provider is None or provider.kind != edge.service:
                raise ValueError("dependency provider must be a utility of the declared service")
            if edge.consumer_id not in consumers or edge.provider_id == edge.consumer_id:
                raise ValueError("dependency has an unknown or self-referencing consumer")
            identity = (edge.provider_id, edge.consumer_id, edge.service)
            if identity in seen_dependencies:
                raise ValueError("duplicate utility dependency")
            seen_dependencies.add(identity)
            graph[edge.provider_id].add(edge.consumer_id)
            services[edge.consumer_id].add(edge.service)
        for consumer in (*cameras, self.server_building_id):
            if not {"power", "communications"} <= services[consumer]:
                raise ValueError(
                    f"{consumer} requires declared power and communication dependencies"
                )
        for building in self.buildings:
            if building.kind != "power" and "power" not in services[building.id]:
                raise ValueError(f"building {building.id} lacks a power dependency")
        visiting: set[str] = set()
        done: set[str] = set()

        def visit(node: str) -> None:
            if node in visiting:
                raise ValueError("utility dependency graph contains a cycle")
            if node in done:
                return
            visiting.add(node)
            for child in sorted(graph[node]):
                visit(child)
            visiting.remove(node)
            done.add(node)

        for node in sorted(consumers):
            visit(node)
        return self


def distance(first: Point, second: Point) -> float:
    return math.hypot(first.x - second.x, first.z - second.z)


def load_map(path: Path | str = DEFAULT_MAP_PATH) -> CityMap:
    """Load the bundled map offline, rejecting duplicate keys before validation."""

    def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
        value: dict[str, object] = {}
        for key, item in pairs:
            if key in value:
                raise ValueError("duplicate key in map JSON")
            value[key] = item
        return value

    raw = Path(path).read_bytes()
    json.loads(raw, object_pairs_hook=unique)
    return CityMap.model_validate_json(raw)


def node_positions(city: CityMap) -> dict[str, Point]:
    return {node.id: node.position for node in city.nodes}


def shortest_route(
    city: CityMap,
    start_node: str,
    end_node: str,
    blocked_edges: Iterable[str] = (),
    *,
    edge_multipliers: dict[str, float] | None = None,
) -> tuple[tuple[str, ...], float] | None:
    """Dijkstra on bidirectional roads; return nodes and effective travel distance.

    Without multipliers this is physical meters. With multipliers each road's
    length is scaled by its current travel delay; ties use complete node paths.
    """
    node_ids = {node.id for node in city.nodes}
    if start_node not in node_ids or end_node not in node_ids:
        raise ValueError("route endpoints must be known map nodes")
    blocked = set(blocked_edges)
    if blocked - {road.id for road in city.roads}:
        raise ValueError("blocked route references an unknown road")
    multipliers = edge_multipliers or {}
    if set(multipliers) - {road.id for road in city.roads} or any(
        type(value) not in {int, float} or not math.isfinite(value) or value < 1
        for value in multipliers.values()
    ):
        raise ValueError("route multipliers require known roads and finite values >=1")
    adjacency: dict[str, list[tuple[str, float]]] = defaultdict(list)
    for road in city.roads:
        if road.id not in blocked:
            length = road.length_meters * multipliers.get(road.id, 1.0)
            adjacency[road.start].append((road.end, length))
            adjacency[road.end].append((road.start, length))
    queue = [(0.0, (start_node,), start_node)]
    best: dict[str, tuple[float, tuple[str, ...]]] = {start_node: (0.0, (start_node,))}
    while queue:
        total, path, node = heapq.heappop(queue)
        if best.get(node) != (total, path):
            continue
        if node == end_node:
            return path, total
        for next_node, length in sorted(adjacency[node]):
            candidate = (total + length, (*path, next_node))
            if next_node not in best or candidate < best[next_node]:
                best[next_node] = candidate
                heapq.heappush(queue, (*candidate, next_node))
    return None


def dependency_closure(city: CityMap, failed_ids: Iterable[str]) -> frozenset[str]:
    """Return failures plus their transitive consumers without mutating geography."""
    failed = set(failed_ids)
    known = {item.id for item in (*city.buildings, *city.cameras)}
    if failed - known:
        raise ValueError("failure references an unknown dependency entity")
    downstream: dict[str, set[str]] = defaultdict(set)
    for edge in city.dependencies:
        downstream[edge.provider_id].add(edge.consumer_id)
    pending = list(failed)
    while pending:
        provider = pending.pop()
        for consumer in downstream[provider] - failed:
            failed.add(consumer)
            pending.append(consumer)
    return frozenset(failed)


def camera_covers(
    city: CityMap,
    camera_id: str,
    point: Point,
    unavailable_providers: Iterable[str] = (),
) -> bool:
    """Geometric opportunity only; caller still owns observation/delivery rules."""
    camera = next((item for item in city.cameras if item.id == camera_id), None)
    if camera is None:
        raise ValueError("unknown camera")
    unavailable = dependency_closure(city, unavailable_providers)
    return camera_id not in unavailable and distance(camera.position, point) <= camera.radius_meters


def map_schema() -> dict:
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "urn:ai-autonomy:schema:city-map:1.0.0",
        **CityMap.model_json_schema(),
    }
