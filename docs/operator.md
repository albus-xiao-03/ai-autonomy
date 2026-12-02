# Operator API and browser

`python -m ai_autonomy serve` runs the single authoritative process and serves
one pinned client directory. Direct serve prefers manual `web/dist` and otherwise selects the last published generation.
`python start.py` prepares and serves a fresh verified client. The setup screen opens before model verification. Starting a run checks the configured Ollama digests. A process-supplied observation filter applies to each New run with fresh per-actor class instances. A fatal evaluation shows its category and identifying evidence on the terminal panel. The local application has no external map,
font or image dependency. FastAPI's API documentation is available at `/docs`.
The HTTP API is versioned at `/api/v1`; the complete fixed configuration schema
is included in `/setup` and under `schemas/`. This is a local simulation service,
not a multi-user authenticated hosting service.

| Method and path | Contract |
| --- | --- |
| `GET /setup` | Complete default configuration, strict configuration schema, offline map |
| `POST /runs` | Body is the complete configuration object; validates before domain startup and verifies model digests for roles with configured LLM actors before live progression |
| `GET /runs/{run_id}/map` | Exact immutable selected map for initial display and reconnect |
| `GET /current` | Current full observer snapshot or `run_id: null` |
| `POST /runs/{run_id}/commands` | Strict pause/resume/stop/playback union with a run-scoped command ID |
| `POST /runs/{run_id}/hazards` | Strict command ID plus a closed spatial environmental event |
| `GET /runs/{run_id}/entities/{entity_id}` | Explicitly privileged entity inspection, including tombstones |
| `GET /runs/{run_id}/actors/{actor_id}` | Only that actor's delivered observation records |
| `WS /runs/{run_id}/stream` | Coalesced full snapshots with run ID, monotonic event sequence and explicit privileged classification |
| `GET /runs/{run_id}/exports/{document}` | `manifest.json`, `events.jsonl` or `summary.json`; complete event/summary downloads require successful finalization |

Setup offers the bundled Boston map or a local map JSON file. Custom maps must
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
entities for privileged inspection. Movement interpolation uses the engine's
committed route-segment endpoints/times and freezes during pause. Resident
markers rise above occupied roofs for visibility while retaining their physical
ground coordinates. Shadows are baked visual effects and cannot change outcomes.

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
It retains simultaneous removal evidence and offers finalized manifest, summary
and event downloads. The responsive layout has been exercised at desktop and
390-pixel mobile widths. Frame-rate qualification is a separate measured envelope,
not implied by functional browser checks.
