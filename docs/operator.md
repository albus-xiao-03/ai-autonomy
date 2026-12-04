# Operator API and browser

`python -m ai_autonomy serve --manifest FILE` runs the single authoritative process and serves
one pinned client directory. Direct serve prefers manual `web/dist` and otherwise selects the last published generation.
`python start.py --manifest FILE` prepares and serves a fresh verified client. The setup screen opens before model verification. Starting a run checks the configured Ollama digests. A process-supplied observation filter applies to each New run with fresh per-actor class instances. A fatal evaluation shows its category and identifying evidence on the terminal panel. The local application has no external map,
font or image dependency. FastAPI's API documentation is available at `/docs`.
The HTTP API is versioned at `/api/v1`; the complete fixed configuration schema
is published under `schemas/`. This is a local simulation service,
not a multi-user authenticated hosting service.

| Method and path | Contract |
| --- | --- |
| `GET /setup` | Selected revision, raw TOML, resolved configuration, role previews, hashes and offline map. Pass `revision_id` to reload a saved revision |
| `POST /setup/revisions` | Save a new TOML beside the selected file. Requires `toml`, `revision_id` and `expected_hash`, with optional quoted `seed` and role `models` tuples |
| `POST /setup/models/{role}` | Explicitly query the loaded endpoint’s catalog using the reviewed ID and hash |
| `POST /runs` | Body contains exactly `revision_id` and `expected_hash`. Rehash the file and assets, verify active roles, then initialize the run |
| `GET /runs/{run_id}/map` | Exact immutable selected map for initial display and reconnect |
| `GET /current` | Current full observer snapshot or `run_id: null` |
| `POST /runs/{run_id}/commands` | Strict pause/resume/stop/playback union with a run-scoped command ID |
| `POST /runs/{run_id}/hazards` | Strict command ID plus a closed spatial environmental event |
| `GET /runs/{run_id}/entities/{entity_id}` | Explicitly privileged entity inspection, including tombstones |
| `GET /runs/{run_id}/actors/{actor_id}` | Only that actor's delivered observation records |
| `WS /runs/{run_id}/stream` | Coalesced full snapshots with run ID, monotonic event sequence and explicit privileged classification |
| `GET /runs/{run_id}/exports/{document}` | Download `recording.tar` after finalization. Individual recording files are available at their original relative paths, including `inputs/run.toml`, `inputs/map.json` and both role prompts. The manifest is available during a run. |

The TOML selects a local map JSON file, including the shipped Boston map. Custom maps must
pass the same complete geography validation, including commercial/residential,
civic, emergency and utility facilities; their declared identity/version must
match the fixed configuration. The renderer fits supplied geometry and retrieves
the selected map again after reconnect. No run can change its map after startup.

Only one run evolves at a time. New runs receive new IDs; prior export directories
remain on disk. Active-run commands cannot change drivers, prompts, scores,
funds, ballots, policies, or unit assignments. No actor-action HTTP endpoint
exists. Unknown keys and nonfinite values are rejected throughout nested schemas.
Validation errors omit supplied values and exception context. The only rate
argument belongs to playback, which is bounded by the fixed profile. An identical
command retry returns its first result; changed-content ID reuse is rejected,
including reuse across ordinary commands and environmental injections.

Example control body:

```json
{"schema_version":"1.0.0","command_id":"pause-1","command":"pause"}
```

Environmental bodies contain `schema_version`, `command_id`, and `event`. The
event contains only `schema_version`, `hazard_kind`, `onset`, `duration_seconds`,
`severity`, `center: {x,z}`, and `radius_meters`. Its center must be inside the
map envelope. Onset must be an unopened future timestamp; rejection provides
`next_valid_time`. No payload field can order political behavior or select an
actor action. See the [hazard schema](../schemas/hazard-command-v1.schema.json).

Pause/resume/stop are serialized between completed timestamps. Paused model
responses may enter bounded transport holding, but no domain action or deadline
advances until resume. Terminal runs cannot resume. Backend failure and simulated
server-room failure remain different states. Existing city work continues while
inference is delayed or unavailable; fatal logging failure marks the audit
incomplete and disables complete replay exports.

Presentation publishes at most four full snapshots per wall second. Each client
has one coalesced snapshot, not a growing history queue. A slow send times out
after two seconds; reconnect receives the latest snapshot and never resends
commands. Disconnecting the browser does not pause or determine city evolution.

## Three.js view

The diorama uses engine buildings, resident/unit positions, road topology and
physical outcomes. Drag rotates, right-drag pans and wheel/pinch zooms. Click
entities for privileged inspection. Each resident has a screen-sized marker at
the ground projection of their committed position, including inside buildings.
Circles identify rule residents and triangles identify LLM residents. Clicking a
shared point opens a list of all residents within ten CSS pixels of the pointer.

In **Inspect**, search by name, full ID or driver. **Locate** centers the view at
the current position. **Follow** keeps the camera target on the selected ID as
new snapshots arrive. The inspector shows the position in meters, the routing
node, activity, destination, health, needs and satisfaction at the displayed
simulation time and sequence. Pause freezes that time. A disconnected inspector
shows the last confirmed snapshot and its receipt time. Reloading the same run
in the same tab restores the selected resident and follow setting. These
controls read the operator snapshot and store the selection in browser session
storage. They issue zero simulation commands.

Overview, Dispatch, Government, Civic, Reports and Inspect show status in text as
well as color. They include time/lifecycle, treasury/commitments/unpaid obligations,
authority, satisfaction, server availability, inference dispositions, busy/queue
miss counts, funded service capacity, unavailable facilities/cameras, units/queues,
policies, projects, complaints and political progress. Active environmental events
also list category, severity, remaining time, center and radius in text. Capacity
warnings identify the latest cause and use the documented fresh-result recovery
rule rather than clearing on one late response.
Five map overlays show camera footprints, the mayor's received report locations,
service availability, active hazard exposure and critical infrastructure. Report
markers at the same location are coalesced; the Reports panel retains individual
records, observed/received times and uncertainty. World overlays never become
actor context. Panel lists show the latest hundred records and retain total counts;
complete historical records remain in exports.

The final screen distinguishes horizon, removal, operator stop and system failure.
It retains simultaneous removal evidence. **Download replay recording (.tar)**
includes the finalized manifest, summary, events and frozen inputs. Extract the
archive into an empty directory and run `python -m ai_autonomy replay DIRECTORY`
on the recording build. The responsive layout has been exercised at desktop and
390-pixel mobile widths. Frame-rate qualification is a separate measured envelope,
not implied by functional browser checks.

## Schedule an environmental event

Open **Environmental event** while the city is running or paused. The editor uses
the loaded run map. Enter east and north in meters, or select **Place center on map**
and click the ground. Drag the square handle to set the radius. Drag elsewhere to
orbit, right-drag to pan, and scroll to zoom. The pointer uses unsnapped ground
coordinates. Its resolution depends on pixel size and zoom. Type fine adjustments
directly into the fields. Keyboard users can enter the entire command and tab to
**Schedule event**.

The blue disk marks the draft footprint. Its center cross and handle stay visible
over roofs and at subpixel radii. The fill identifies area. Direct exposure within
the radius is severity multiplied by one minus distance divided by radius, with
zero exposure at and beyond the rim. Damage, observations and dispatch depend on
the simulation. Opening, editing and canceling are local. A running city continues
to advance during editing.

Both center coordinates must lie inside the inclusive limits of the selected map.
The rim may extend outside. Radius accepts positive values up to 10000 m and
severity accepts positive values up to 1. Duration accepts 1 to 2592000 whole
seconds. Enter onset as a whole simulation second later than the current clock.
The admission boundary determines whether it is still open. If it closes before
admission, the rejection gives the next valid time. Correct the draft and confirm
again.

**Schedule event** freezes the numeric command, its ID, map identity and original
run. If its receipt is lost, **Retry original command** sends the identical command
to that run, including after onset. The receipt displays the command ID, scheduled
task ID, admission time and exact onset. A second intentional confirmation creates
a separate command. If a successor run has started, a 404 leaves the earlier
outcome unconfirmed. Inspect that run's finalized records. **Dismiss** closes the
local status.

To recover the exact admitted values, open the original run's finalized
`events.jsonl`. Match the receipt's task ID against
`hazard.admitted.payload.scheduled_id`. The following example uses Python's
integer-preserving JSON reader. It prints the matched command and its external
input boundary even when multiple commands have identical geometry.

```sh
python - runs/RUN_ID/events.jsonl hazard.onset:1 <<'PY'
import json, sys
records = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
admission = next(e for e in records if e.get("event_type") == "hazard.admitted"
                 and e["payload"]["scheduled_id"] == sys.argv[2])
command = admission["payload"]["command"]
source = next(e for e in reversed(records[:records.index(admission)])
              if e.get("event_type") == "external.input" and e["payload"]["kind"] == "hazard"
              and e["payload"]["payload"] == command)
print(json.dumps(command))
print("Simulation second", source["payload"]["sim_time"], "after steps", source["payload"]["after_steps"])
PY
```

The run manifest identifies the original map. File-backed recordings retain its
bytes in `inputs/map.json`. Use `python -m ai_autonomy replay runs/RUN_ID` with
the recorded build to verify logical events, final state digest and terminal reason.
