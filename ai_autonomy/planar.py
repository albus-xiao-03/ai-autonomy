"""Planar solid predicates for construction, clearance and detailed map validation.

Coordinates are (east, north) meter pairs. Rings omit the repeated closing point.
Solid boundaries, including the boundary of a courtyard, belong to the building.
"""

from itertools import pairwise
from math import dist

EPS = 1e-9


def sides(ring):
    yield from pairwise(ring)
    yield ring[-1], ring[0]


def cross(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def on_segment(p, a, b):
    return abs(cross(a, b, p)) <= EPS and all(
        min(x, y) - EPS <= v <= max(x, y) + EPS for v, x, y in zip(p, a, b)
    )


def intersects(a, b, c, d):
    if on_segment(c, a, b) or on_segment(d, a, b) or on_segment(a, c, d) or on_segment(b, c, d):
        return True
    return cross(a, b, c) * cross(a, b, d) < 0 and cross(c, d, a) * cross(c, d, b) < 0


def ring_location(p, ring):
    """Return -1 outside, 0 on boundary, 1 inside using half-open ray crossings."""
    inside = False
    for a, b in sides(ring):
        if on_segment(p, a, b):
            return 0
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < a[0] + (p[1] - a[1]) * (b[0] - a[0]) / (
            b[1] - a[1]
        ):
            inside = not inside
    return 1 if inside else -1


def contains(solid, p):
    outer, *holes = solid
    return ring_location(p, outer) >= 0 and all(ring_location(p, r) != 1 for r in holes)


def point_distance(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    span = dx * dx + dy * dy
    if not span:
        return dist(p, a)
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / span))
    return dist(p, (a[0] + t * dx, a[1] + t * dy))


def segments_conflict(a, b, c, d, spacing):
    return intersects(a, b, c, d) or (
        spacing > 0
        and min(
            point_distance(a, c, d),
            point_distance(b, c, d),
            point_distance(c, a, b),
            point_distance(d, a, b),
        )
        < spacing - EPS
    )


def bounds(points):
    xs, ys = zip(*points)
    return min(xs), min(ys), max(xs), max(ys)


def bounds_overlap(a, b, margin=0):
    return not (
        a[2] + margin < b[0] or b[2] + margin < a[0] or a[3] + margin < b[1] or b[3] + margin < a[1]
    )


def path_conflicts(solid, path, spacing=0.0):
    if not bounds_overlap(bounds(solid[0]), bounds(path), spacing):
        return False
    return any(contains(solid, p) for p in path) or any(
        segments_conflict(a, b, c, d, spacing)
        for a, b in pairwise(path)
        for ring in solid
        for c, d in sides(ring)
    )


def solids_conflict(first, second, spacing=0.0):
    if not bounds_overlap(bounds(first[0]), bounds(second[0]), spacing):
        return False
    return contains(first, second[0][0]) or path_conflicts(
        second, (*first[0], first[0][0]), spacing
    )


def valid_rings(solid):
    for ring in solid:
        if (
            len(set(ring)) != len(ring)
            or abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in sides(ring))) < EPS
        ):
            return False
        edges = list(sides(ring))
        for i, (a, b) in enumerate(edges):
            for j in range(i + 2, len(edges)):
                if (i or j != len(edges) - 1) and intersects(a, b, *edges[j]):
                    return False
    outer, *holes = solid
    for i, hole in enumerate(holes):
        if ring_location(hole[0], outer) != 1:
            return False
        for other in [outer, *holes[:i]]:
            if any(intersects(a, b, c, d) for a, b in sides(hole) for c, d in sides(other)):
                return False
        if any(
            ring_location(hole[0], other) >= 0 or ring_location(other[0], hole) >= 0
            for other in holes[:i]
        ):
            return False
    return True
