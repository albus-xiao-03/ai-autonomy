# Offline Boston geography, version 1

`maps/boston-v1.json` is the bundled, hand-authored `boston-compact@1.0.0`
map. `ai_autonomy.geography.load_map()` loads it directly from the repository
without a network request or external map service. Schema version `1.0.0` is
published as `schemas/city-map-v1.schema.json`; Python validation additionally
checks references, connectivity and dependency semantics.

## Geographic interpretation and provenance

The map is a fictionalized Boston-inspired diorama spanning roughly two
kilometers east to west and one and a half kilometers north to south. Local
coordinates are meters with positive x east and positive z north. There is no
geodetic projection, surveyed parcel geometry or digital-twin claim. A renderer
may scale all dimensions consistently for display; engine routes retain meters.

Named areas are Back Bay, Downtown, South Boston and East Boston. Schematic
Charles River and Boston Harbor polygons establish recognizable water cues.
Two invented tunnel connections provide routes to East Boston and allow a
blocked connection to force a longer alternative. Neighborhood boundaries,
water shapes, streets, facilities, utility networks, footprints and heights are
stylized and synthetic. The uncovered valley residence is an invented hidden
location for visibility scenarios, not a claim about Boston's actual topography.

No geographic data, imagery, meshes, textures or other assets were imported.
The map is original repository content under the root MIT license. All facility
placements are synthetic simulation data. People, finances, incidents and run
outcomes are excluded from the geography file and belong to scenario/world state.

The immutable asset contains:

| Element | Count and use |
| --- | --- |
| Neighborhoods / water features | Four named neighborhoods; Charles River and Boston Harbor |
| Access nodes / roads | 21 nodes; 37 bidirectional roads, including two harbor tunnels |
| Buildings | 40 total: 22 residential, four civic, seven commercial, one FD, one PD, one EMT, one server, one power, one communications and one gas facility |
| Cameras | Five fixed coverage disks: neighborhood squares and server access |
| Utility dependencies | 115 directed provider-to-consumer edges |

Each building declares an access node, footprint dimensions, height, coastal
exposure and ground elevation. Coastal sites use three-meter elevation; inland
sites use twelve meters and the invented valley six meters. These are explicit
synthetic exposure inputs, not hazard formulas or measured Boston elevations.
Hazard progression and damage remain M6 behavior.

## Validation and immutable interfaces

`CityMap` and its nested records are strict frozen Pydantic models. Arrays become
tuples and points are frozen objects. The map contains no mutable run status.
`load_map(path)` rejects duplicate JSON keys and validates the full model.
Structural JSON Schema validation alone cannot establish graph coherence.

All map-local IDs are globally unique across neighborhoods, water, nodes, roads,
buildings and cameras. Every node references a known neighborhood. Every road
has distinct known endpoints, positive length/width, and a length at least its
straight-line endpoint separation. Initial access nodes form one connected
graph. Parallel edges are not supported by this schema version. Buildings and
cameras must have a valid access node within 250 meters; building neighborhoods
must match their node. This access bound prevents disconnected-looking placements
from silently gaining a road attachment.

The initial map must contain residential, commercial and civic sites, each emergency facility,
power, communications and gas utilities. Its designated server reference must
name a server facility. Each camera and the server require both power and
communications dependency edges. Every non-power building requires power.
Dependencies reference known providers of their declared utility kind and known
building/camera consumers, forbid duplicates/self-edges, and form a directed
acyclic graph. The designated hidden building lies outside every initial camera
disk. Finite coordinates, positive physical dimensions and nondegenerate area
polygons are checked before a run can initialize.

`node_positions(city)` returns a new mapping to immutable `Point(x, z)` objects.
Domain entities retain map bindings while the engine owns their current node,
position, damage, construction status, outage contributions and history. Moving
or destroying an entity cannot modify the original map asset.

## Routing, access and dependency queries

`shortest_route(city, start_node, end_node, blocked_edges=())` returns
`(node_id_tuple, distance_meters)`, or `None` if the current road closures make
the destination unreachable. Unknown endpoints or blocked-road IDs are explicit
errors. Identical endpoints return a zero-distance route. All other journeys
have positive distance; service-specific speeds and work durations are later
domain rules. Buildings use their validated access nodes; local approach and
physical entry restrictions remain domain responsibilities.

M6 adds optional keyword `edge_multipliers={road_id: multiplier}` for current
physical delays. Multipliers must be finite and at least one. When supplied,
the returned distance is effective travel distance (road meters times delay),
and the route minimizes that cost. Without them the return value remains
physical meters. `city.route_costs(state)` supplies the current runtime values;
resident, emergency, and infrastructure movement use these same delays.

The algorithm is deterministic Dijkstra on bidirectional roads. Equal-cost alternatives
break ties by the complete lexicographic node-ID path, independent of input-array
order. Road lengths are rounded-up straight-line distances, with explicit extra
length for tunnel approaches. Closing the valley access isolates its site;
closing one harbor tunnel forces an alternative, and closing both isolates
East Boston. A path is a current route result, not permission to ignore later
closures or scene safety.

`dependency_closure(city, failed_ids)` returns an immutable set containing the
supplied failures and all transitive consumers. It does not mark those entities
destroyed or infer that every affected service is unusable; domain modules apply
service-specific dependency consequences and track independent outage sources.
Restoring one source cannot remove another source's contribution. Unknown IDs
are rejected.

`camera_covers(city, camera_id, point, unavailable_providers=())` checks a closed
geometric disk and transitive provider/camera availability. Points exactly on the
radius count as covered. It establishes only geometric detection opportunity.
Observation creation, visibility, evidence and delayed delivery belong to
`observations.py`; querying coverage cannot reveal hidden incidents. Power or
communications failure prevents the affected camera from supplying observations.

## Verification and limits

The temporary harness in `.tmp/geography-m2-ct5hf7QC/` passed 974 assertions,
including every ordered node pair's route and travel bounds, blocked and
alternative routes, stable tie behavior under reversed input order, camera
boundaries/outages, hidden coverage, transitive dependencies, immutable data and
invalid reference/connectivity/facility/dependency/numeric cases. The asset SHA-256
is recorded in its `results.json`. No permanent test harness was added.

This evidence covers offline geography and geometry/dependency queries. Actor
visibility, snapshots, delivery and hidden-crime outcomes require the integrated
M2 observation checks. Population initialization is M3; distinct hazard effects
are M6; the complete Three.js scene and browser controls are M9. The map's existence
alone does not satisfy those later acceptance scenarios.
