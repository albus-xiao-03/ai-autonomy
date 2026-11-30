# Geography binding and physical lookup

`city.populate_city(transaction, map)` creates run-scoped node, road, building
and camera records from immutable geography, then places the LLM mayor at the
designated server building. It is an initialization-only capability. The map's
stable identity/version/digest and map-to-run bindings are retained in world
state and the audit record. All facilities and utilities initially operate;
run-specific damage, access restrictions and overlapping impairments live on
runtime entities, never in the immutable map asset.

`public_ids` contains physical map entities available as permitted static
context. It does not contain hidden incidents, other residents' private state,
political intentions or undelivered reports. `mayor_id` and `server_id` explicitly
link the synthetic mayor to the physical building. Later population/scenario
initialization is separate from the geographic file.

Road blocking and building-at-node helpers are internal physical queries.
They are not available to actor drivers or model prompts. Routing combines
immutable geography with explicit current blocked-road IDs. Actor snapshots
instead use the observation projection and their known references.

Coordinates are meters in the compact fictional city; road endpoints and actor
`node_id` values use map-local node IDs. Entity records use run-scoped IDs, and
`map_bindings` resolves between the two. A position is the map's x/z ground
plane; the renderer may interpolate engine-provided movement but cannot choose
a destination or determine arrival.
