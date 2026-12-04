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
from functools import cached_property
from itertools import pairwise
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import planar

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


class Envelope(GeoRecord):
    min_x: FiniteCoordinate
    max_x: FiniteCoordinate
    min_z: FiniteCoordinate
    max_z: FiniteCoordinate

    def covers(self, point: Point) -> bool:
        return self.min_x <= point.x <= self.max_x and self.min_z <= point.z <= self.max_z


Ring = Annotated[tuple[Point, ...], Field(min_length=3)]
Polyline = Annotated[tuple[Point, ...], Field(min_length=2)]


class PolygonPart(GeoRecord):
    id: MapId
    name: str
    source_id: str
    outer: Ring
    holes: tuple[Ring, ...]

    @cached_property
    def solid(self):
        return tuple(tuple((p.x, p.z) for p in ring) for ring in (self.outer, *self.holes))

    @model_validator(mode="after")
    def topology(self) -> Self:
        if not planar.valid_rings(self.solid):
            raise ValueError(f"invalid rings in {self.id}")
        return self


class Street(GeoRecord):
    id: MapId
    physical_id: MapId
    vertices: Polyline
    source_ids: Annotated[tuple[str, ...], Field(min_length=1)]
    names: Annotated[tuple[str, ...], Field(min_length=1)]
    width_meters: PositiveLength
    routable: bool


class StreetEdge(Road):
    physical_id: MapId
    vertices: Polyline

    @property
    def polyline(self):
        return self.vertices


class BoundBuilding(Building):
    footprint_ids: Annotated[tuple[MapId, ...], Field(min_length=1)]
    approach: Polyline


class ExtractDigests(GeoRecord):
    structures: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    roads: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    water: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    open_space: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class SourceProvenance(GeoRecord):
    credit: str
    crs: str
    origin_easting: Annotated[float, Field(allow_inf_nan=False)]
    origin_northing: Annotated[float, Field(allow_inf_nan=False)]
    extracts: ExtractDigests


class DetailedCityMap(CityMap):
    schema_version: Literal["2.0.0"]
    frame: Annotated[str, Field(min_length=1)]
    envelope: Envelope
    provenance: SourceProvenance
    footprints: tuple[PolygonPart, ...]
    open_space: tuple[PolygonPart, ...]
    water_features: tuple[PolygonPart, ...]
    streets: tuple[Street, ...]
    roads: Annotated[tuple[StreetEdge, ...], Field(min_length=1)]
    buildings: Annotated[tuple[BoundBuilding, ...], Field(min_length=1)]

    @cached_property
    def footprint_index(self):
        return {f.id: f for f in self.footprints}

    @cached_property
    def road_aliases(self):
        # A source record may produce multiple clipped fragments of a multipart road.
        aliases = defaultdict(set)
        for edge in self.roads:
            aliases[edge.id].add(edge.physical_id)
        for street in self.streets:
            for key in (street.id, street.physical_id, *street.source_ids):
                aliases[key].add(street.physical_id)
        return aliases

    @model_validator(mode="after")
    def detail_bindings(self) -> Self:
        env = self.envelope
        if env.min_x >= env.max_x or env.min_z >= env.max_z:
            raise ValueError("empty district envelope")
        physical = {s.physical_id: s for s in self.streets}
        ids = [
            r.id
            for group in (
                self.footprints,
                self.streets,
                self.open_space,
                self.water_features,
                self.neighborhoods,
                self.nodes,
                self.roads,
                self.cameras,
                self.buildings,
            )
            for r in group
        ]
        if len(ids) != len(set(ids)) or len(physical) != len(self.streets):
            raise ValueError("duplicate physical or local identity")
        for shape in (*self.footprints, *self.open_space, *self.water_features):
            if any(not env.covers(p) for p in shape.outer):
                raise ValueError(f"{shape.id} exceeds district envelope")
        for street in self.streets:
            if len(street.names) != len(street.source_ids) or any(
                not env.covers(p) for p in street.vertices
            ):
                raise ValueError(f"invalid street geometry or crosswalk for {street.id}")
        nodes = node_positions(self)
        segments = defaultdict(list)
        for edge in self.roads:
            if edge.physical_id not in physical or not physical[edge.physical_id].routable:
                raise ValueError(f"edge {edge.id} has no routable physical road")
            if edge.vertices[0] != nodes[edge.start] or edge.vertices[-1] != nodes[edge.end]:
                raise ValueError(f"edge {edge.id} has reversed or detached endpoints")
            if any(not env.covers(p) for p in edge.vertices) or not math.isclose(
                sum(distance(a, b) for a, b in pairwise(edge.vertices)),
                edge.length_meters,
                abs_tol=1e-7,
                rel_tol=1e-10,
            ):
                raise ValueError(f"edge {edge.id} has invalid arc length or geometry")
            segments[edge.physical_id].append(edge)
        for street in self.streets:
            if not street.routable:
                continue
            path = [street.vertices[0]]
            length = 0.0
            for edge in segments[street.physical_id]:
                if edge.vertices[0] != path[-1]:
                    raise ValueError(f"out-of-order parts for street {street.id}")
                path.extend(edge.vertices[1:])
                length += edge.length_meters
            if (
                len(path) < 2
                or path[-1] != street.vertices[-1]
                or abs(length - sum(distance(a, b) for a, b in pairwise(street.vertices))) > 0.05
            ):
                raise ValueError(f"edges do not reconstruct street {street.id}")
            # Centimeter-rounded access splits may displace a new vertex by up to 7.1 mm.
            for original, other in ((street.vertices, path), (path, street.vertices)):
                lines = [((a.x, a.z), (b.x, b.z)) for a, b in pairwise(other)]
                if any(
                    min(planar.point_distance((p.x, p.z), a, b) for a, b in lines) > 0.05
                    for p in original
                ):
                    raise ValueError(f"edges depart from street {street.id}")

        bound = set()
        for site in self.buildings:
            for part in site.footprint_ids:
                if part in bound or part not in self.footprint_index:
                    raise ValueError(f"invalid or shared source part {part}")
                bound.add(part)
            if not any(
                planar.contains(
                    self.footprint_index[part].solid, (site.position.x, site.position.z)
                )
                for part in site.footprint_ids
            ):
                raise ValueError(f"{site.id} anchor outside its footprint")
            if (
                site.approach[0] != site.position
                or site.approach[-1] != nodes[site.node_id]
                or not all(env.covers(p) for p in site.approach)
            ):
                raise ValueError(f"{site.id} approach must run from anchor to access node")
        return self


def map_envelope(city: CityMap) -> Envelope:
    if isinstance(city, DetailedCityMap):
        return city.envelope
    positions = [item.position for item in (*city.nodes, *city.buildings)]
    return Envelope(
        min_x=min(p.x for p in positions),
        max_x=max(p.x for p in positions),
        min_z=min(p.z for p in positions),
        max_z=max(p.z for p in positions),
    )


def parse_map(raw: bytes | str) -> CityMap:
    """Validate recorded or file-backed JSON with the declared schema only."""

    def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
        value: dict[str, object] = {}
        for key, item in pairs:
            if key in value:
                raise ValueError("duplicate key in map JSON")
            value[key] = item
        return value

    payload = json.loads(raw, object_pairs_hook=unique)
    version = payload.get("schema_version") if isinstance(payload, dict) else None
    model = DetailedCityMap if version == "2.0.0" else CityMap
    return model.model_validate_json(raw)


def load_map(path: Path | str = DEFAULT_MAP_PATH) -> CityMap:
    return parse_map(Path(path).read_bytes())


def resolve_map(map_id: str, map_version: str, map_data: CityMap | None = None) -> CityMap:
    if map_data is None:
        paths = {
            ("boston-compact", "1.0.0"): DEFAULT_MAP_PATH,
            ("boston-copley", "1.0.0"): DEFAULT_MAP_PATH.with_name("boston-copley-v1.json"),
        }
        if (map_id, map_version) not in paths:
            raise ValueError("unknown bundled map identity")
        map_data = load_map(paths[map_id, map_version])
    if (map_data.map_id, map_data.map_version) != (map_id, map_version):
        raise ValueError("selected map has a different identity")
    return map_data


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
    multipliers = edge_multipliers or {}
    if isinstance(city, DetailedCityMap):
        unknown = (blocked | set(multipliers)) - set(city.road_aliases)
        if unknown:
            raise ValueError(f"unknown road restriction: {sorted(unknown)}")
        closed = {p for key in blocked for p in city.road_aliases[key]}
        delays = {}
        for key, value in multipliers.items():
            if type(value) not in {float, int} or not math.isfinite(value) or value < 1:
                raise ValueError("route multiplier must be finite and at least 1")
            for phys in city.road_aliases[key]:
                delays[phys] = max(value, delays.get(phys, 1.0))
        blocked = {e.id for e in city.roads if e.physical_id in closed}
        multipliers = {e.id: delays[e.physical_id] for e in city.roads if e.physical_id in delays}
    if blocked - {road.id for road in city.roads}:
        raise ValueError("blocked route references an unknown road")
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


def map_schema(version: str = "1.0.0") -> dict:
    model = {"1.0.0": CityMap, "2.0.0": DetailedCityMap}[version]
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": f"urn:ai-autonomy:schema:city-map:{version}",
        **model.model_json_schema(),
    }
