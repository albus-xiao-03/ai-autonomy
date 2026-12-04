"""Physical parcels and reservations reconstructed from the immutable map and a run."""

from itertools import pairwise
from math import dist

from . import planar
from .city import blocked_roads
from .geography import Point, shortest_route


def coordinate(point):
    return point["x"], point["z"]


def ring_solid(polygon):
    return tuple(tuple(map(coordinate, ring)) for ring in (polygon["outer"], *polygon["holes"]))


def rectangle(position, width, depth):
    x, z = coordinate(position)
    return {
        "outer": [
            {"x": x + a * width / 2, "z": z + b * depth / 2}
            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))
        ],
        "holes": [],
    }


def site_solids(city, site):
    if site.get("footprint"):
        return [ring_solid(site["footprint"])]
    if site.get("footprint_ids"):
        return [city.footprint_index[key].solid for key in site["footprint_ids"]]
    return [
        ring_solid(
            rectangle(site["position"], site.get("width_meters", 20), site.get("depth_meters", 20))
        )
    ]


def current_solids(city, state):
    suppressed = set()
    dynamic = []
    for entity in state.entities.values():
        if entity["kind"] == "building":
            if entity.get("removed"):
                suppressed.update(entity.get("footprint_ids", ()))
            elif entity.get("footprint"):
                dynamic.append(ring_solid(entity["footprint"]))
    return [f.solid for f in city.footprints if f.id not in suppressed] + dynamic


def available_placement(city, state, footprint, approach, *, ignore=None):
    """Check the entire annex and its connector against the current boundary and uses."""
    solid = ring_solid(footprint)
    path = tuple(map(coordinate, approach))
    if not all(city.envelope.covers(Point(**p)) for p in [*footprint["outer"], *approach]):
        return False
    for other in current_solids(city, state):
        if planar.solids_conflict(solid, other, 2) or planar.path_conflicts(other, path):
            return False
    for entity in state.entities.values():
        if entity.get("removed") or entity["id"] == ignore:
            continue
        if entity["kind"] == "project" and entity["status"] not in {"completed", "canceled"}:
            if other_footprint := entity.get("construction_footprint"):
                other = ring_solid(other_footprint)
                if planar.solids_conflict(solid, other, 2) or planar.path_conflicts(other, path):
                    return False
                reserved = tuple(map(coordinate, entity["construction_approach"]))
                if planar.path_conflicts(solid, reserved):
                    return False
                for a, b in pairwise(path):
                    for c, d in pairwise(reserved):
                        shared_node = (
                            b == path[-1] == d == reserved[-1]
                            and not planar.on_segment(a, c, d)
                            and not planar.on_segment(c, a, b)
                        )
                        if not shared_node and planar.intersects(a, b, c, d):
                            return False
        elif (
            entity["kind"] == "building"
            and entity.get("approach")
            and planar.path_conflicts(solid, tuple(map(coordinate, entity["approach"])))
        ):
            return False
    # An annex must leave the shared centerlines open for travel.
    return all(
        not planar.path_conflicts(solid, tuple((p.x, p.z) for p in road.vertices))
        for road in city.roads
    )


def choose_placement(city, state, site):
    x, z = coordinate(site["position"])
    origin_node = site.get("node_id", site.get("map_id"))
    blocked = blocked_roads(state)
    for dx, dz in ((1, 0), (0, 1), (-1, 0), (0, -1)):
        pos = {
            "x": x + dx * (site.get("width_meters", 0) / 2 + 19),
            "z": z + dz * (site.get("depth_meters", 0) / 2 + 19),
        }
        footprint = rectangle(pos, 18, 18)
        for node in sorted(
            city.nodes, key=lambda n: (dist(coordinate(pos), (n.position.x, n.position.z)), n.id)
        ):
            approach = [pos, node.position.model_dump()]
            if dist(*map(coordinate, approach)) > 250:
                break
            if (
                available_placement(city, state, footprint, approach)
                and shortest_route(city, origin_node, node.id, blocked) is not None
            ):
                return {
                    "construction_position": pos,
                    "construction_footprint": footprint,
                    "construction_approach": approach,
                    "node_id": node.id,
                }
    return None


def clearance_node(city, state, site):
    solids = current_solids(city, state)
    nodes = sorted(
        city.nodes,
        key=lambda n: (
            n.id != site["node_id"],
            dist(coordinate(site["position"]), (n.position.x, n.position.z)),
            n.id,
        ),
    )
    return next(
        (
            n
            for n in nodes
            if not any(planar.contains(s, (n.position.x, n.position.z)) for s in solids)
            and shortest_route(city, site["node_id"], n.id, blocked_roads(state)) is not None
        ),
        None,
    )
