# Offline Boston geography

The standard run manifest selects **Copley Square, Back Bay**, an 800 × 700 m district with 584 mapped building parts, 164 physical street segments and ten open-space polygons. The map identity is `boston-copley@1.0.0`, wire schema `2.0.0`. The scenario revision is `boston-copley-r1@1.1.0`. A setup preview and a connected run expose the geometry selected by their respective file revisions. [Map](../maps/boston-copley-v1.json) · [Schema](../schemas/city-map-v2.schema.json) · [Standard manifest](../scenarios/boston-run.toml) · [Scenario JSON](../scenarios/boston-copley-v1.json)

The file SHA-256 is `e680f6cc0421fe35c19104115ca1fcc245952a973911c6b7f151ee620f88be5c`. The validated canonical map digest is `6951d4be184c0ea3c68b1216f3184e6a6b5d74039e271682e552227bc75ae77b`. File-backed runs retain both the original bytes and the validated map. The engine and replay operate offline with respect to mapping services. The historical compact identity and its separate schema are documented below.

![Boston regional locator showing the study rectangle southwest of the harbor and south of the Charles River](copley/copley-locator.png)

## Coordinate frame

The frame is `epsg26986-copley-grid-meters`. The input center is longitude −71.0775°, latitude 42.3500° in WGS84. Project longitude first to NAD83 / Massachusetts Mainland (EPSG:26986). Subtract (234810.7134661753, 900031.0225396152) m to obtain local grid east `x` and grid north `z`. Add that origin before applying the inverse projection. The inclusive district and hazard-center envelope is x ∈ [−400, 400], z ∈ [−350, 350] m. Roof overhangs, camera framing and circle radii do not alter this rectangle.

| Corner | Local x, z (m) | State Plane east, north (m) | WGS84 longitude, latitude (°) |
| --- | --- | --- | --- |
| SW | −400, −350 | 234410.713466, 899681.022540 | −71.082375548, 42.346866791 |
| SE | 400, −350 | 235210.713466, 899681.022540 | −71.072666536, 42.346831118 |
| NE | 400, 350 | 235210.713466, 900381.022540 | −71.072623969, 42.353133000 |
| NW | −400, 350 | 234410.713466, 900381.022540 | −71.082333948, 42.353168677 |

The reference conversion used pyproj 3.8.0, PROJ 9.8.1 and EPSG database v12.029. PROJ chose inverse NAD83-to-WGS84 (1) followed by Massachusetts Mainland Lambert Conformal Conic on GRS80. This operation uses no external transformation grid. Source shapefiles already use the projected CRS. [Numeric survey](copley/survey.json)

## Source inventory and terms

Source credit: **Bureau of Geographic Information (MassGIS), Commonwealth of Massachusetts, Executive Office of Technology and Security Services**. MassGIS permits free redistribution and integration into commercial products and derivative works. Its individual layers have different collection dates, scales and accuracy. [MassGIS data use policy](https://www.mass.gov/info-details/learn-about-massgis-data)

| Layer and release | Origin and interpretation | Padded records | Matched in clip | Outside | Published parts | Maximum deviation |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| [Structures, May 2026](https://www.mass.gov/info-details/massgis-data-building-structures-2-d) | Boston town 35. MassGIS describes 2-D roofprints and records the incorporation of City of Boston structure polygons. These outlines represent the simulated solids. | 1,112 | 581 | 531 | 584 | 0.007005 m |
| [Roads, October 2026](https://www.mass.gov/info-details/massgis-data-massgis-roads) | MassGIS street centerlines with original names, base segments, address-record aliases and functional classes. | 308 | 214 | 94 | 164 | 0.006261 m |
| [Open space, July 2026](https://www.mass.gov/info-details/massgis-data-protected-and-recreational-openspace) | Protected and recreational polygons, including Copley Square, Commonwealth Avenue Mall and Southwest Corridor Park. Boundaries follow the source parcels. | 15 | 10 | 5 | 10 | 0.006152 m |
| [Surface water, December 2019](https://www.mass.gov/info-details/massgis-data-massdep-hydrography-125000) | MassDEP 1:25,000 hydrography polygons. The one feature in the padded extract lies outside the district. The regional locator uses the statewide layer. | 1 | 0 | 1 | 0 | — |

Acquired on 2026-12-04. The acquisition script records each download URL, shapefile member and upstream archive SHA-256. Each frozen gzip contains full uncut source geometry and attribute values, original row ordinal, CRS WKT, upstream URL and digest, and padded query rectangle. The map records all four compressed extract SHA-256 values in `provenance.extracts`. [Acquisition and archive hashes](../tools/copley_sources.py) · [Frozen source records](../maps/copley-sources) · [Every matched or excluded source key](copley/source-inventory.csv)

## Offline import and verification

The reference host ran CPython 3.14.10, pyshp 3.1.11, Shapely 2.2.0 (GEOS 3.14.1) and pyproj 3.8.0. Only the maintainer import needs those GIS packages. From the repository root, build into a fresh directory and compare the exact result.

```sh
attempt=$(mktemp -d .tmp/copley-import-XXXXXX)
uv venv --python 3.14 "$attempt/venv"
uv pip install --python "$attempt/venv/bin/python" pyproj==3.8.0 pyshp==3.1.11 shapely==2.2.0
"$attempt/venv/bin/python" tools/import_copley.py "$attempt/copley.json"
cmp maps/boston-copley-v1.json "$attempt/copley.json"
```

To independently reacquire the inputs in that directory, run the following commands. The first command checks upstream bytes before it extracts the shapefiles. A changed statewide release requires a new inventory, comparison and map revision.

```sh
"$attempt/venv/bin/python" tools/copley_sources.py "$attempt/archives" "$attempt/work" "$attempt/extracts"
"$attempt/venv/bin/python" tools/import_copley.py --source "$attempt/extracts" "$attempt/reacquired.json"
cmp "$attempt/reacquired.json" maps/boston-copley-v1.json
```

The spatial source query expands the district rectangle by 100 m on all four sides. Eligibility requires positive polygon area or street length inside the closed district. The parser preserves alleys, curved alignments, crossing fragments, source parts and holes. The shapefile types delivered here contain only straight segments between vertices, with curves already represented by multiple segments. The importer translates projected coordinates to the local origin, clips and rounds to 0.01 m. Rings omit their repeated closing point. No smoothing, polygon repair or generalization was necessary. Polygon keys use `STRUCT_ID`, `POLY_ID`, or the water record ordinal for this pinned release. Street aliases retain `RCL_UNQ_ID` values and names, grouped by `BASESEG_ID` and identical alignment up to reversal. Sorted source keys and deterministic part indices define the asset order. [Importer](../tools/import_copley.py)

The comparison read the map returned by the application's setup route, independently projected the origin, clipped the original records in absolute State Plane coordinates, and joined by source key. It checked component and hole counts, symmetric boundary/centerline Hausdorff deviation sampled at vertices and ten subdivisions per input segment, endpoint displacement and incidence against the graph. The predeclared ceiling was 0.05 m. There were zero unexplained omissions, zero component/hole mismatches and zero incidence changes at the 62 degree-three-or-higher routing junctions. The largest endpoint displacement was 0.006237 m. Rejoining routing edges changed a rounded street's length by at most 0.0000041 m. The smallest observed increments between distinct projected ordinates in the padded extracts were approximately 0.0001 m for structures and open space, 0.0002 m for roads and 0.0156 m for water. These figures describe digital coordinates. Ground accuracy depends on the source imagery, mapping scale and vintage. [Survey values](copley/survey.json)

![Six panels of independently clipped source outlines over the served map, with block details, junctions and a routed trip including both approaches](copley/copley-overlay.png)

## Routing and run-scoped solids

The route graph has 131 nodes and 163 edges on 141 physical segments. The remaining 23 segments stay visible. Simulated walking and service vehicles share the largest connected network of conventional local streets. The importer considers classes 3, 4, 5, 8 and 9 and excludes named ramps. It joins shared source endpoints. An interior line crossing alone creates no junction. This preserves grade separation around the Turnpike. The simulator treats eligible streets as bidirectional and infers widths by class (12 m for class 1, 10 m for class 3, 8 m for class 4 and 5 m otherwise). These rules omit real turn, vehicle and sidewalk restrictions.

Access points split a street along its source line. The importer also subdivides loops and parallel edges to keep graph endpoint pairs unique. An oriented edge preserves its intervening vertices and arc length. Source-name aliases bind to the same physical ID. A closure or delay on any bound part applies to the other parts of that street. An independently identified carriageway remains separately routable. Synthetic regression imports produced a single-junction 30/40/50 m cycle, and a separate 32.31 m carriageway remained usable after the 30 m street closed.

The 22 active sites comprise twelve homes, two commercial sites, a civic site, three service facilities, a server and three utilities. Candidate roofprints are selected near distributed scenario anchors. Each building uses an interior representative point with an unobstructed approach to a nearby routable street. Only these bound sites become active buildings. Every other roofprint remains scenery and occupies its polygon for placement checks. The simulation infers a 12 m building height, an 8 m elevation and noncoastal status. All facility uses, entrances, personnel, cameras, utilities and their dependencies are synthetic. The `streets`, `footprints`, `open_space` and `water_features` collections carry immutable physical data independently of these bindings.

A run-owned building retains its source footprint IDs. A demolition tombstone suppresses every bound part. Clearance is evaluated again at the work boundary, using the resident's current position along the committed leg. A courtyard interior is open space. A person inside the solid moves to an unobstructed reachable graph node and any active leg is interrupted. An absent household member loses housing at their current location. Both sets share one unique-person relocation charge.

Annex funding reserves the 18 × 18 m polygon, its approach and reachable node. Detailed-map checks cover the whole district boundary, a 2 m separation from solids and reserved annexes, existing entrances, road centerlines and other reservations. If a footprint or connector becomes obstructed, work pauses. Cancellation releases the reservation. Completion creates a selectable building with its own polygon and approach. Subsequent snapshots and replay can reconstruct the same occupancy. A fresh run restores the original geometry and bindings.

## Exercised behavior

The setup and run-map API returned identical district geometry for the 100-resident scenario, including the two LLM-driven residents. The map bytes rebuilt identically from a fresh extraction of all four pinned upstream archives. A historical compact recording replayed on its matching build to the original horizon and final digest.

The route in the overlay follows `home_12` to `site_14`. A controlled, admitted resident decision produced the same six committed legs, including both approaches, across 499.008277 m. The resident arrived at the destination anchor and the recorded run replayed to the same digest. The JSON contains each leg's actual vertices, departure and arrival. [Committed trip](copley/trip.json)

The parcel fixture rejected annexes overlapping scenery, an active solid, a reservation or the district edge, and rejected an out-of-bounds connector. An independent obstruction paused funded work, and cancellation released the reservation. In a multipart demolition fixture, the visitor inside the second part was cleared, the courtyard visitor stayed put and the absent household member lost housing at their existing position. Reassessment charged the two affected residents 10,000 cents total. A separately recorded district run completed an annex and demolition, archived the original map bytes and replayed all 182 events with matching tombstone, live annex and terminal state.

A delivered synthetic medical report dispatched an EMT over eight committed legs, including a bent street and both approaches. In a separate case, closing a road interrupted a 78.598 m partial-edge approach. Reopening it allowed arrival at the reported point. Disrupting the synthetic power provider affected the dependent server and camera. An incident outside the camera and witnesses' range generated no detection. Introducing a local witness produced the configured delayed dispatch observation.

# Historical compact map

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
