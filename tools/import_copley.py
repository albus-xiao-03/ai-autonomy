"""Offline conversion of the pinned MassGIS district to the detailed map schema."""

import argparse
import gzip
import hashlib
import itertools
import json
import math
from collections import defaultdict
from pathlib import Path

from copley_sources import ORIGIN
from shapely import STRtree
from shapely.affinity import translate
from shapely.geometry import LineString, Point, Polygon, box, shape
from shapely.ops import substring

ROOT = Path(__file__).resolve().parents[1]
EXTRACTS = {
    "structures": "1cac6e6ccabe8e4ede49ac0bedd27db2e76b47bd46391bed975599fdb2007f24",
    "roads": "396a16ff4ea7e6ebe1159aaf217236e5f1e22d962ad8a1cc1d4a31f205276e9a",
    "open_space": "c27006dad25bab22074e91a800594d61e1a17caeb3da16eede3b62539feac8a7",
    "water": "5b7f8d2d171c0f019f6fb2676a7c01d6df0ae2c18da1f3ea22a1e122ced579b7",
}
CLIP = box(-400, -350, 400, 350)
CREDIT = (
    "Bureau of Geographic Information (MassGIS), Commonwealth of Massachusetts, "
    "Executive Office of Technology and Security Services"
)


def xy(coord):
    return tuple(round(float(v), 2) or 0.0 for v in coord)


def point(coord):
    x, z = xy(coord)
    return {"x": x, "z": z}


def coords(points):
    return [(p["x"], p["z"]) for p in points]


def vertices(seq):
    result = []
    for coord in seq:
        item = point(coord)
        if not result or item != result[-1]:
            result.append(item)
    return result


def parts(geom, kind):
    if geom.is_empty:
        return
    if geom.geom_type == kind:
        yield geom
    elif hasattr(geom, "geoms"):
        for part in geom.geoms:
            yield from parts(part, kind)


def features(source, layer):
    data = (source / f"{layer}.json.gz").read_bytes()
    if hashlib.sha256(data).hexdigest() != EXTRACTS[layer]:
        raise ValueError(f"unexpected {layer} reference extract")
    for record in json.loads(gzip.decompress(data))["features"]:
        fields = record["fields"]
        key = {"structures": "STRUCT_ID", "roads": "RCL_UNQ_ID", "open_space": "POLY_ID"}.get(layer)
        source_id = str(fields[key]) if key else f"row-{record['row']}"
        original = translate(shape(record["geometry"]), -ORIGIN[0], -ORIGIN[1])
        if not original.is_valid:
            raise ValueError(f"{layer}/{source_id} requires documented geometry repair")
        yield source_id, fields, original.intersection(CLIP)


def polygons(source, layer, prefix):
    result = []
    for key, fields, geom in sorted(features(source, layer), key=lambda item: item[0]):
        for i, p in enumerate(parts(geom, "Polygon")):
            result.append(
                {
                    "id": f"{prefix}_{key.replace('-', '_')}_{i}",
                    "source_id": key,
                    "name": fields.get("SITE_NAME") or fields.get("NAME") or key,
                    "outer": vertices(p.exterior.coords)[:-1],
                    "holes": [vertices(r.coords)[:-1] for r in p.interiors],
                }
            )
    return result


def streets(records):
    """Group co-aligned source aliases that share a MassGIS base segment identity."""
    groups = {}
    for key, fields, geom in sorted(records, key=lambda item: item[0]):
        base = fields["BASESEG_ID"].strip("{}").lower()
        for i, line in enumerate(parts(geom, "LineString")):
            phys = f"street_{base}_{i}"
            path = vertices(line.coords)
            name = fields["ST_NAME_ST"]
            if phys in groups:
                old = groups[phys]
                if path not in (old["vertices"], old["vertices"][::-1]):
                    raise ValueError(f"source base segment {base} has different alignments")
                old["source_ids"].append(key)
                old["names"].append(name)
            else:
                cls = fields["ROAD_CLASS"]
                groups[phys] = {
                    "id": phys,
                    "physical_id": phys,
                    "vertices": path,
                    "source_ids": [key],
                    "names": [name],
                    "width_meters": {"1": 12, "3": 10, "4": 8}.get(cls, 5),
                    "routable": cls in {"3", "4", "5", "8", "9"},
                }
    for street in groups.values():
        if any(n.startswith("RAMP") for n in street["names"]):
            street["routable"] = False
    return sorted(groups.values(), key=lambda s: s["id"])


def connected_network(streets):
    """Join source-segment endpoints only. Retain other clipped components for drawing."""
    adjacency = defaultdict(set)
    for s in streets:
        if s["routable"]:
            a, b = (tuple(p.values()) for p in (s["vertices"][0], s["vertices"][-1]))
            adjacency[a].add(b)
            adjacency[b].add(a)
    left = set(adjacency)
    components = []
    while left:
        seen = {min(left)}
        queue = list(seen)
        while queue:
            new = adjacency[queue.pop()] - seen
            queue.extend(new)
            seen.update(new)
        components.append(seen)
        left -= seen
    largest = max(components, key=len)
    for s in streets:
        s["routable"] &= tuple(s["vertices"][0].values()) in largest


def node_id(coord):
    x, z = xy(coord)
    return f"node_{round(x * 100)}_{round(z * 100)}"


def routing_edges(streets, access_cuts):
    """Subdivide along the source, preserving each bend, orientation and physical ID."""
    edges = []
    nodes = {}
    pairs = set()

    def add(street, line):
        points = vertices(line.coords)
        a, b = coords([points[0], points[-1]])
        pair = tuple(sorted((a, b)))
        if a == b:
            # In an isolated closed loop two distinct interior cuts are essential.
            bends = list(dict.fromkeys(c for c in line.coords[1:-1] if xy(c) != a))
            if len(bends) < 2:
                raise ValueError("closed road requires distinct interior positions")
            cuts = sorted(line.project(Point(c)) for c in (bends[0], bends[-1]))
        elif pair in pairs:
            cuts = [line.length / 2]
        else:
            pairs.add(pair)
            for coord in pair:
                key = node_id(coord)
                nodes[key] = {
                    "id": key,
                    "name": "Street access",
                    "neighborhood_id": "back_bay",
                    "position": point(coord),
                }
            edges.append(
                {
                    "id": f"edge_{len(edges):04d}",
                    "physical_id": street["physical_id"],
                    "start": node_id(a),
                    "end": node_id(b),
                    "length_meters": LineString(coords(points)).length,
                    "width_meters": street["width_meters"],
                    "connection_kind": "street",
                    "vertices": points,
                }
            )
            return
        for lo, hi in zip([0, *cuts], [*cuts, line.length]):
            if hi <= lo or hi - lo < 0.01:
                raise ValueError("routing subdivision below coordinate resolution")
            add(street, substring(line, lo, hi))

    for street in streets:
        if not street["routable"]:
            continue
        line = LineString(coords(street["vertices"]))
        cuts = sorted({0, line.length, *access_cuts.get(street["id"], ())})
        for lo, hi in itertools.pairwise(cuts):
            add(street, substring(line, lo, hi))
    return list(nodes.values()), edges


def bind_sites(footprints, streets):
    """Distribute synthetic sites; only use unobstructed approaches to the active network."""
    polygons = [Polygon(coords(f["outer"]), [coords(r) for r in f["holes"]]) for f in footprints]
    tree = STRtree(polygons)
    routes = [(s, LineString(coords(s["vertices"]))) for s in streets if s["routable"]]
    sources = defaultdict(list)
    for idx, f in enumerate(footprints):
        sources[f["source_id"]].append(idx)
    sites = []
    cuts = defaultdict(set)
    used = set()
    roles = (
        ["residential"] * 12
        + ["commercial"] * 2
        + ["civic", "fd", "pd", "emt", "server", "power", "communications", "gas"]
    )
    for index, role in enumerate(roles):
        target = Point(-310 + (index % 5) * 149, -245 + (index // 5) * 115)
        for i in sorted(range(len(polygons)), key=lambda i: (polygons[i].distance(target), i)):
            p = polygons[i]
            f = footprints[i]
            if f["source_id"] in used or p.area < 70 or p.intersects(CLIP.boundary):
                continue
            anchor = Point(xy(p.representative_point().coords[0]))
            if not p.contains(anchor):
                continue
            peers = set(sources[f["source_id"]])
            for s, line in sorted(routes, key=lambda item: item[1].distance(anchor)):
                along = line.project(anchor)
                foot = Point(xy(line.interpolate(along).coords[0]))
                if anchor.distance(foot) > 45:
                    break
                approach = LineString([anchor, foot])
                if p.covers(foot) or any(
                    j not in peers for j in tree.query(approach, predicate="intersects")
                ):
                    continue
                inside = approach.intersection(p)
                if inside.geom_type != "LineString" or not inside.intersects(anchor):
                    continue
                if any(
                    q.distance(foot) < 0.03
                    for q in (Point(c) for c in (line.coords[0], line.coords[-1]))
                ) and along not in {0, line.length}:
                    continue
                cuts[s["id"]].add(along)
                used.add(f["source_id"])
                minx, miny, maxx, maxy = p.bounds
                site_id = (
                    f"home_{index + 1:02d}" if role == "residential" else f"site_{index + 1:02d}"
                )
                sites.append(
                    {
                        "id": site_id,
                        "name": f"Simulation {role} {index + 1}",
                        "kind": role,
                        "position": point(anchor.coords[0]),
                        "neighborhood_id": "back_bay",
                        "node_id": node_id(foot.coords[0]),
                        "approach": vertices(approach.coords),
                        "footprint_ids": [footprints[j]["id"] for j in sorted(peers)],
                        "width_meters": maxx - minx,
                        "depth_meters": maxy - miny,
                        "height_meters": 12.0,
                        "elevation_meters": 8.0,
                        "coastal": False,
                    }
                )
                break
            else:
                continue
            if f["source_id"] in used:
                break
        else:
            raise ValueError(f"no accessible {role} site near {target}")
    return sites, cuts


def build(source):
    roofs = polygons(source, "structures", "roof")
    roads = streets(features(source, "roads"))
    connected_network(roads)
    sites, cuts = bind_sites(roofs, roads)
    nodes, edges = routing_edges(roads, cuts)
    by_kind = {s["kind"]: s for s in sites}
    cameras = [
        {
            "id": "camera_public",
            "node_id": sites[0]["node_id"],
            "position": sites[0]["approach"][-1],
            "radius_meters": 32.0,
        }
    ]
    hidden = max(
        sites[:12], key=lambda s: math.dist(s["position"].values(), cameras[0]["position"].values())
    )
    deps = []
    for service in ("power", "communications", "gas"):
        provider = by_kind[service]["id"]
        for consumer in [*sites, *cameras]:
            if consumer["id"] == provider or (
                service != "power" and consumer.get("kind") in {"power", "gas", "communications"}
            ):
                continue
            deps.append(
                {"provider_id": provider, "consumer_id": consumer["id"], "service": service}
            )
    return {
        "schema_version": "2.0.0",
        "map_id": "boston-copley",
        "map_version": "1.0.0",
        "name": "Copley Square · Back Bay study area",
        "units": "meters",
        "frame": "epsg26986-copley-grid-meters",
        "envelope": {"min_x": -400, "max_x": 400, "min_z": -350, "max_z": 350},
        "provenance": {
            "credit": CREDIT,
            "crs": "EPSG:26986",
            "origin_easting": ORIGIN[0],
            "origin_northing": ORIGIN[1],
            "extracts": EXTRACTS,
        },
        "neighborhoods": [
            {
                "id": "back_bay",
                "name": "Back Bay study area",
                "polygon": vertices(CLIP.exterior.coords)[:-1],
            }
        ],
        "footprints": roofs,
        "open_space": polygons(source, "open_space", "park"),
        "water_features": polygons(source, "water", "water"),
        "streets": roads,
        "nodes": nodes,
        "roads": edges,
        "buildings": sites,
        "dependencies": deps,
        "cameras": cameras,
        "hidden_site_id": hidden["id"],
        "server_building_id": by_kind["server"]["id"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--source", type=Path, default=ROOT / "maps/copley-sources")
    args = parser.parse_args()
    city = build(args.source)
    args.output.write_text(
        json.dumps(city, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":"))
        + "\n"
    )
