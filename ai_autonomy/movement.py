"""Run-local walking geometry and read-only boundary-time positions in map meters."""

from __future__ import annotations

import math
from itertools import pairwise

from .geography import CityMap


def length(points):
    return sum(math.hypot(b["x"] - a["x"], b["z"] - a["z"]) for a, b in pairwise(points))


def split_at(points, fraction):
    """Split by arc length. Both oriented halves include the shared point."""
    if fraction <= 0:
        return points[:1], points[:]
    if fraction >= 1:
        return points[:], points[-1:]
    remaining = fraction * length(points)
    for i, (a, b) in enumerate(pairwise(points)):
        span = math.hypot(b["x"] - a["x"], b["z"] - a["z"])
        if span and remaining <= span:
            if remaining == span:
                return points[: i + 2], points[i + 1 :]
            point = {
                axis: a[axis] + (b[axis] - a[axis]) * (remaining / span) for axis in ("x", "z")
            }
            return [*points[: i + 1], point], [point, *points[i + 1 :]]
        remaining -= span
    return points[:], points[-1:]


def point_along(points, fraction):
    left, _ = split_at(points, fraction)
    return dict(left[-1])


def road_geometry(city: CityMap, road, start_node):
    """An oriented edge in the run's frame, including the v1 endpoint-only form."""
    if getattr(road, "polyline", None):
        points = [p.model_dump() for p in road.polyline]
    else:
        nodes = {node.id: node.position for node in city.nodes}
        points = [nodes[road.start].model_dump(), nodes[road.end].model_dump()]
    return points if start_node == road.start else points[::-1]


def approach_geometry(city: CityMap, building):
    """Run-bound building anchor to access node, including a constructed site's approach."""
    if building.get("approach"):
        return [dict(point) for point in building["approach"]]
    node = next(node for node in city.nodes if node.id == building["node_id"])
    return [dict(building["position"]), node.position.model_dump()]


def leg_fraction(leg, sim_time):
    elapsed = sim_time - leg["departing_at"]
    duration = leg["arriving_at"] - leg["departing_at"]
    return min(1.0, max(0.0, elapsed / duration)) if duration > 0 else 1.0


def leg_position(leg, sim_time):
    points = leg.get("geometry") or [leg["from_position"], leg["to_position"]]
    return point_along(points, leg_fraction(leg, sim_time))


def resident_position(city: CityMap, state, resident_id, sim_time):
    """Resolve against the supplied state only. The routing node is a separate reference."""
    actor = state.entities[resident_id]
    leg = actor.get("activity", {})
    if leg.get("type") == "travel":
        return leg_position(leg, sim_time)
    if "position" in actor:
        return dict(actor["position"])
    node = next(node for node in city.nodes if node.id == actor["node_id"])
    return node.position.model_dump()


def interrupt_travel(city, tx, actor, reason):
    """Freeze this leg and retain the physical subsegments that lead back to a node."""
    leg = actor["activity"]
    if leg.get("type") != "travel":
        return
    point = resident_position(city, tx.state, actor["id"], tx.state.sim_time)
    before, after = split_at(leg["geometry"], leg_fraction(leg, tx.state.sim_time))
    # On a second interruption the reverse direction can include vertices from
    # before the current leg. Keep both options on the same physical track.
    exits = []
    for option in leg["entry_exits"]:
        exits.append(
            {"node": option["node"], "geometry": [*reversed(before), *option["geometry"][1:]]}
        )
    if leg["exit_node"] is not None:
        exits.append({"node": leg["exit_node"], "geometry": after})
    actor["reconnection"] = {
        "road": leg["segment_road"],
        "site": leg["segment_site"],
        "exits": exits,
    }
    actor["position"] = point
    actor["activity"] = {
        "type": "blocked",
        "reason": reason,
        "destination_id": leg["destination_id"],
        "journey_id": leg["journey_id"],
        "leg_id": leg["leg_id"],
    }
    tx.emit(
        "resident.movement_interrupted",
        {"actor_id": actor["id"], "position": point, **actor["activity"]},
        entity_refs=(actor["id"],),
    )
