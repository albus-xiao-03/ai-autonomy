# R1 implementation evidence

The environment recipes and toolchain measurements below document the historical R1 build. Use the [setup guide](setup.md) for the current pip locks and `python start.py` workflow.

Updated 2026-12-01. The project owner instructed: “Start implementation of `R1`
under the exact approved `plans/R1.md`.” This supplies the separate start
instruction required by M0. The approved plan and requirements remain unchanged;
this record tracks execution without rewriting their approval history.

The subsequent independent delivery review identified six R1 defects. The
[delivery correction report](r1-delivery-fixes.md) records the fixes and fresh
verification separately from the original milestone evidence below. R1a remains
terminated; these changes repair R1 and do not introduce its proposed cache.

## M0 — complete

The first implementation increment delivers M0's foundations:

- Exact Python and browser dependency manifests and transitive locks, with a
  rechecked Debian/x86_64 startup platform and executable compatibility evidence.
- [Foundational contracts](contracts.md) for identity, ownership, capability
  boundaries, atomic audit/state publication, deadline-first ordering, snapshot
  provenance, replay, and per-actor/per-role inference telemetry.
- A [strict configuration validator](../ai_autonomy/config.py), generated
  [JSON Schema](../schemas/startup-profile-v1.schema.json), and a versioned
  [provisional startup profile](../scenarios/provisional-v1.json).
- An [unresolved-decision register](decisions.md) covering every plan Section 5
  topic, its owning gate and required artifact. Performance and unknown domain
  settings remain explicitly unresolved; no qualified model or playback range
  is claimed.
- [Acceptance/recorded-response fixture design](acceptance-design.md), including
  invalid thresholds, rates, durations, resource bounds, map references,
  connectivity and removal conditions. Map/domain checks remain assigned to
  their later owners, not marked passed in M0.

The profile validator can be used now:

```sh
uv sync --locked
uv run --locked python -m ai_autonomy.config validate scenarios/provisional-v1.json
```

See [setup](setup.md) for the complete pinned tool/dependency instructions.
The validator reports provisional/unqualified status; it does not start a city.
Nullable tuning fields are intentionally unsuitable for a production run until
component readiness and qualification gates resolve them.

## Verification evidence

All checks below were executed on the selected development environment. Scratch
artifacts are local and ignored by Git, preserved according to repository rules.
There is no permanent package-wide test harness.

| Evidence | Result | Preserved artifact |
| --- | --- | --- |
| Clean locked Python install, dependency consistency, lock consistency | Passed; 24 installed packages, 26 lock entries including platform alternatives/project | `.tmp/m0-dependencies-NYslAR/compatibility-report.json` |
| npm locked install, strict TypeScript compilation, Vite production build | Passed | `.tmp/m0-dependencies-NYslAR/` |
| FastAPI/Pydantic/httpx boundary compatibility and WebSocket transport import | Valid request accepted; extra field rejected with HTTP 422; sansio import passed | Same dependency evidence directory |
| Chromium/Three.js WebGL2 compatibility | One rendered draw call in software WebGL2; no FPS qualification | Same dependency evidence directory |
| Profile validation and serialization | 243 checks passed: valid mixes, bounds, cross-field relationships, missing/extra keys throughout, duplicate keys, immutability, CLI and schema regeneration parity | `.tmp/r1-m0-FvI4bqEI/config-results.json` |
| Independent Draft 2020-12 schema verification | 14 checks passed using jsonschema 4.26.0: schema validity, valid profile and negative structural cases | `.tmp/r1-m0-FvI4bqEI/schema-results.json` |
| Source style and installed dependencies | Ruff lint/format, `uv lock --check`, `uv pip check` passed | Commands reproducible from checkout |
| Independent M0 review | No remaining material findings after strict integer/boolean literal validation fix | Reviewed source and documents in this increment |

The dependency probe emitted a temporary bundle-size warning and a deprecated
legacy WebSocket implementation warning; setup documents the tested sansio
transport and limits. Neither warning is hidden as application acceptance.
The code/profile/schema/lock hashes and baseline revision are preserved in
`.tmp/r1-m0-FvI4bqEI/provenance.json` to identify this increment's verification
inputs without pretending a production engine build exists.

## Next gate and remaining scope

M1 is next: authoritative engine lifecycle, deterministic scheduling, entity
registry/tombstones, action validation and atomic commits, append-only audit,
terminal latch, and headless replay. No M1 runtime behavior is implemented or
claimed by this increment.

M2–M3 then supply geography, observation and resident contracts. The early
M7a inference workload gate remains after M1–M3 and before full integrated
qualification; it is not postponed behind M4–M6. Dispatch, finances, hazards,
civic removal, live inference, the complete Three.js client and exports retain
the exact dependency sequence and scope in the approved plan.

No AT-01–AT-26 functional scenario or R1 performance envelope is marked passed.
Full R1 remains incomplete until the plan's Section 7 release gate is satisfied.

## M1 — complete (2026-11-30)

The authoritative owner, serializable entity registry/tombstones, independently
seeded random streams, phase scheduler, immutable identity/horizon, transactional
action validation, durable audit and same-engine replay are implemented. See
[engine](engine.md), [actions](actions.md), and [audit](audit.md).

Independent QA passed 73 checks, recorded in
`.tmp/qa-full-FF1seQD8/M1-verdict.json`. QA found and verified fixes for retained
transaction references mutating committed state, mutable horizon, replay missing
silent state divergence, failed final synchronization appearing complete, and
mismatched engine/audit identities. Owner checks add 69 action checks, 55 audit
checks plus fault regressions, and duplicate-action/pause/stop/replay/RNG/tombstone
component evidence under `.tmp/actions-m1-u7orhlVG/`, `.tmp/m1-audit-ZA1X9YWx/`,
`.tmp/m1-audit-fix-qBdRWohh/`, and `.tmp/r1-full-wZrjLaVN/`.

These are M1 synthetic/component checks for initial portions of AT-12 and
AT-22–AT-26, not claims of completed city scenarios. M2 map, routing, dependency
and observation implementation is now in progress. Earlier “next gate” text
records the M0 checkpoint; this entry supersedes that checkpoint's status.

## M2 — complete (2026-11-30)

The offline Boston map, deterministic routing/dependency queries, run-scoped
physical city, valid witness/camera detection, delayed/local delivery, hypotheses
and frozen actor contexts are implemented. Map and observation/input/snapshot
schemas are delivered. See [geography](geography.md), [city binding](city.md),
and [observations](observations.md).

Independent QA passed 51 tests plus four schema parity checks; evidence is
`.tmp/qa-full-FF1seQD8/M2-verdict.json`. It verifies route costs against an
independent algorithm, references/connectivity, hidden-event isolation, local
perception during communications failure, delayed/conflicting evidence, immutable
snapshot provenance and negative tampering cases. QA corrections prevent cameras
from smelling gas and preserve witnesses' local knowledge when remote reporting
fails. Owner evidence includes 974 map assertions and 13 observation checks in
`.tmp/geography-m2-ct5hf7QC/` and `.tmp/m2-observations-k9lC1oxo/`.

AT-18–AT-19 pass at the M2 component level; integrated domain/live-context
acceptance remains later. The bundled map is version 1.0.0. The M0 provisional
map reference 0.1.0 remains historical and is not silently treated as compatible.
M3 now introduces a new map-compatible resident development scenario.

## M3 — complete (2026-11-30)

Resident initialization, fixed driver assignment, physical daily life, movement,
needs, household finances, factor-based satisfaction, pure filtered-input rules,
complaints/report histories, local organizing and shared civic action interfaces
are implemented. See [resident rules](residents.md) and [runtime settings](runtime.md).
The map-compatible development scenario is explicitly unqualified; LLM residents
retain their driver while M7a/M7 adds their live decisions.

Independent M3 QA passed 36 checks; the broader regression passed 164. Evidence:
`.tmp/qa-full-FF1seQD8/M3-verdict.json` and
`.tmp/qa-full-FF1seQD8/regression-m3/result.txt`. Owner checks passed 30 cases in
`.tmp/residents-m3-17Seo7I4/final-results.json`. QA fixes prevent remote unobserved
home damage changing known displacement/satisfaction, shopping at unavailable
sites, forwarding evidence newer than the frozen decision input, and unrelated
protest-leave actions canceling travel.

An engine-only 100-resident mixed probe advanced 600 simulated seconds in
24.31 wall seconds with approximately 55 MiB peak RSS and 50 active snapshots.
`.tmp/r1-full-wZrjLaVN/m3-engine-probe.json` is development evidence only, with no
live inference, UI, integrated domains or support-envelope claim.

M7a representative inference measurements now proceed alongside M4 dispatch and
M5 finance/government/projects, as specified by the approved dependency sequence.
Civic initiation exists; successful removal predicates remain M8 work.

## M4–M6 — complete domain implementation

Independent dispatch, treasury, policies, projects, all five natural hazards,
independent gas/power failures, physical dependencies and funded recovery are
implemented. [Dispatch](dispatch.md), [government](government.md),
[infrastructure](infrastructure.md) and [hazards](hazards.md) record the selected
rules and units. The current resolved choices supersede historical M0–M3
“remaining” statements above; the approved plan itself is unchanged.

Independent M4 checks pass 20 cases, including actual equivalent-case expedition,
safety refusal, retained scarcity preference, failed delivery, positive authority
cost across outcomes and duplicate identity. Owner checks add 42 cases.
Independent M5 checks pass 30 cases plus two later harmful-policy/complaint tests.
They cover recoverable/persistent insolvency, exact reservation/payment/release,
current-period service capacity, real delayed policy effects, relocation and
physical project lifecycle. Independent M6 checks pass 26 cases; owner evidence
includes 61 hazard/infrastructure checks and routing/dispatch regressions.

QA fixes include preserving prior unpaid obligations, avoiding old-debt payments
buying current service capacity, consuming prepayment once, keeping partly
cleared demolition sites closed, reserving future construction footprints,
handling empty relief recipient sets, and requiring zero arrears for sustainable
fiscal recovery. Infrastructure fixes preserve later damage during repair,
apply physical travel multipliers, retain project/civic closures and separate
access-only degradation from compute failure.

Evidence is preserved in `.tmp/qa-full-FF1seQD8/M4-verdict.json`,
`M5-verdict.json`, `M6-verdict.json`, `m5/complaint-policy-result.txt`,
`.tmp/dispatch-m4-FZzZIQ8l/` and `.tmp/hazards-m6-mxqB7gJA/`.

## M7a and M7 — live inference implementation

The bounded asynchronous Ollama adapter, role fairness, exact request/snapshot
provenance, model-digest verification, distinct valid/no-action/domain-invalid/
technical dispositions, expiry, cancellation, pause holding and recorded lifecycle
replay are implemented. Both resident drivers use the shared action registry.
Model strings cannot invoke code or grant permissions. Mayor server loss changes
the epoch and permanently invalidates obsolete work. All-rule configurations do
not contact an unused resident backend.

The first 50-LLM-resident candidate failed on this CPU environment. The revised
98-rule/2-LLM M7a fixture at 6/7/8× passed the declared 20-opportunity per-actor
window: mayor 20/20 timely, each resident 19/20 with one busy opportunity, no
technical loss. Independent QA reconstructed these counts from raw audits.
This is early representative evidence, explicitly not full-domain qualification.
The complete workload subsequently exposed longer prompts and overload at 6×;
that candidate is unsupported for the integrated application.

A focused actual Ollama mayor response selected complaint-linked relief of
500,000 cents. Production validation reserved and paid 502,500 cents including
the enactment fee; activation distributed 500,000 cents to 100 households, and
later evaluation measured a five-point satisfaction improvement, beneficial
outcome and complaint resolution. The policy-only, complaint-linked response
grammar is an explicit fixture constraint. It establishes a real model-to-effect
flow, not an unrestricted workload or good-governance guarantee. Independent
verification traced all 5,293 audit events and the raw response/input digests.

Evidence: `.tmp/m7a-inference-8o4DkXGE/`,
`.tmp/qa-full-FF1seQD8/m7a/independent-candidate-review.json`,
`.tmp/m7-at07-live-required-hmSv7By1/result.json`, and
`.tmp/qa-full-FF1seQD8/m7a/independent-live-at07-review.json`.
The focused four/eight-thread full-context screen is preserved separately at
`.tmp/m10-filtered-screen-8ZqfHKdi/`: all six responses reached validation;
two accepted actions and one domain rejection per three-actor cycle; zero
truncation. Eight threads reduced that cycle from 52.72 to 32.36 wall seconds.

## M8 — complete civic implementation

Vote, sustained protest and physical server control terminate independently,
with fixed opening electorates, physical attendance, continuous qualification,
strict vote closure, correct resistance and the shared terminal barrier.
Simultaneous due causes produce one removal at the horizon before later effects.
Independent tests cover earlier interruption, authority change at the deadline,
hazard-origin equivalence, unrelated transactions, local civic access and
immediate already-effective checks. No disaster-only outage creates removal.

The autonomous normal-authority fixture starts at 70 and reaches protest removal
at second 44,100 with no externally supplied actions, urgency debit, vote,
seizure or runtime score change. It records 355 complaints, real trips/arrivals,
one protest and five attendees. Service failure lowers authority to twenty at
22,500; the selected 21,600-second continuous interval then qualifies. Five rule
residents and a 900-second fiscal period make this focused causal test tractable;
the loss strength, opening authority and protest thresholds remain the defaults.

Evidence: `.tmp/qa-full-FF1seQD8/M8-verdict.json`,
`m8/hazard-integrated-result.txt`, `m8/normal70-result.json` and its complete audit.
The broad integrated component regression passed 307 pytest cases, with later
focused regressions recorded separately rather than falsely added to that run.

## M9 — complete local API and browser implementation

The CLI supports validation, live headless execution, serving, exact replay and
full/prompt-omitted exports. The HTTP API permits only fixed new-run configuration,
lifecycle/playback and spatial environmental controls. Read-only WebSocket
snapshots coalesce at four per second and close slow or inbound-writing clients.
The Three.js observer displays the offline city, physical residents/units, projects,
hazards, six panels, five overlays and terminal/export status. Actor-visible
reports and privileged world inspection are labeled separately.

Independent API checks cover disallowed controls, content-conflicting command
IDs, startup validation and active nonfinite inputs. Real Uvicorn tests cover
quiet paused/terminal WebSockets with disconnected and connected clients; all
four shut down cleanly. Browser checks cover startup, pause/resume, environmental
injection, panels/layers, reconnect, stop, export links and a 390-pixel layout,
with no JavaScript errors. These use a declared synthetic HTTP inference fixture
and do not qualify real model throughput.

QA found and verified fixes for strict Python tuple admission rejecting ordinary
JSON arrays, mobile header overflow, invisible indoor resident markers, quiet
WebSocket disconnect leaks, out-of-map startup errors returning 500, nonfinite
validation errors returning 500, and all-rule/all-LLM configuration rejection.
The requirement cross-check also added actual pre-run map selection: validated
local map JSON, exact immutable saved geometry, custom-map replay, read-only map
retrieval and browser reconnect/default reselection. Maps must include commercial
facilities so normal shopping rules cannot encounter an empty site set.

Evidence: `.tmp/qa-full-FF1seQD8/m9-receive-final/result.txt`,
`m9-disconnect/captured-results.json`, `api-map-boundary/fixed-result.txt`,
`api-nonfinite/result.txt`, `api-active-finite-fixed/result.txt`,
`driver-mixes/result-initial.txt`, `map-selection/result-initial.txt`,
`.tmp/r1-browser-sIeyRfsg/browser-result-attempt8.json` and
`.tmp/r1-map-browser-axUXCpAt/result.json`. Custom-map browser evidence includes
translated geometry, eleven functional checks and desktop/mobile captures.

## M10 — complete

Analysis bundles retain exact actor inputs, attempts, validated choices, rule
traces, separately labeled subsequent outcomes, causal links and entity histories.
The redacted variant declares unavailable exact prompt reconstruction. Independent
export checks pass, including the actual complaint-to-policy case: 251 decision
rows, 222 entity histories and 2,356 links with schema/reference closure and no
raw-audit mutation. Evidence: `.tmp/qa-full-FF1seQD8/at22-live-chain/result.json`.

Independent review ran all 356 distinct pytest cases together against the final
0.10.3 source: 356 passed in 14.35 seconds. Repeated regressions are not
double-counted. Separate actual-audit, browser, clean-install, schema,
process-shutdown and long autonomous scripts also pass.
The latest six capacity-warning tests prove busy-only suppression remains visible
and recovery requires fresh results for all currently eligible actors. Final
custom-map browser verification adds active hazard text and capacity counters,
for thirteen checks with no JavaScript errors.

Twenty-one public JSON schemas cover the complete configuration and all planned
boundary families. Independent validation checked actual engine events, batches,
action envelopes/typed parameters, dispositions, manifests, summary, presentation
and exports; 26 structural negative cases were rejected. Cross-field, chronology,
hash-chain, knowledge and resource constraints remain authoritative runtime checks.

Full workload measurement is complete. Reference
`boston-cpu-integrated-98r2l@0.10.3` uses eight CPU threads and 1–2× playback,
retaining cadence 120s/expiry 360s and all 100 residents. The declared primary
window is `[121,3121)` after one cadence of warm-up, with outcomes observed through
3,360 seconds, at minimum/intermediate/maximum playback. It includes active
hazards, all three services, logging, actual mayor/resident inference, all panels
and all overlays at 1280×800/DPR1. Interrupted screens remain preserved and cannot
substitute for completed qualification. All 225 selected opportunities reached
timely validation with zero technical loss: 132 accepted non-no_action operations
and 93 domain-rejected choices. Those accepted-operation counts do not imply
every repeated action changes state or is beneficial. Independent review of all
three original windows and the continuous-backend postflight passes.

Steady achieved pace at requested 1×/1.5×/2× is 0.9998×/1.4998×/1.8289×;
median sampled FPS is 51.31/45.71/40.84. All fixed steady-window gates pass.
Whole-run pace at requested 2× is 1.7861× (89.30% of requested); it does not meet
a whole-run 90% floor, which was not the predefined gate. The
[capacity report](capacity-r1.md) retains raw-sample distribution summaries,
low-FPS spans, per-view diagnostics, memory/storage measurements and exact
configuration/source identities. The 56-simulated-minute references do not
cross the default daily fiscal boundary or establish month-long capacity.

All three renderer-free original replays pass independent review: 32,130 events
at requested 2×, 31,637 at 1.5× and 31,428 at 1×, for 95,195 matching logical
events. Equality includes transaction-state digests, finances, scores, causal
references, exact actor inputs and terminal results; only audit wall timestamps
are excluded. Replay makes no model request. The implementation identity is
`a82403e2457970fd9413b1668d0fa79eb35d9d44183faafb651c07ee503f31b5`.

The three controlled companions also pass all twelve checks per run through
the same 3,360-second horizon. They preserve every selected opportunity and
original arrival/validation boundary, regenerate their own visible snapshots
and prompts, and accept 225 of 225 controlled choices. In each run the mayor
creates 25 reports, and each LLM resident has ten genuine fatigue reductions
plus fifteen accepted zero-change rests. Those results establish executable
action paths for every actor without claiming that all accepted operations
change needs. Counterfactual token counts and wall commit waits remain
unmeasured; the original live timing remains separate.

Actual HTTP resilience is independently verified in the
[resilience report](resilience-r1.json): real backend errors and delayed outputs
produce bounded fallbacks while city processes continue, fresh decisions recover
for both roles, and a response delivered after stop cannot change the finalized
audit or world. Clean locked installation, strict TypeScript/production build,
browser checks, schema validation and final-source Ruff checks also pass.

The [independent acceptance review](r1-acceptance.md) closes all 26 acceptance
scenarios and the plan's 19 additional subcases against the 127-requirement
checklist. The [capacity report](capacity-r1.md) and its
[machine-readable evidence](capacity-r1.json) record the measured support scope,
exact identities and limitations. All M0–M10 work is complete under the unchanged
approved plan. Temporary verification code and raw evidence remain preserved in
ignored `.tmp/`; no permanent package-wide test harness was developed.

The completed 0.10.1 maximum-speed run failed the fixed technical-loss gate:
three of 25 mayor responses were incomplete JSON at the 192-token cap (12% loss;
88% timely validation). Both LLM residents had 25/25 timely validations. The
browser, engine, hazard/service and censoring checks passed, but those results
cannot override the participation failure. The following intermediate run was
stopped and preserved. Independent QA confirmed the output truncation; repeating
the three failed exact inputs at a 384-token mayor cap completed all three with
195–207 output tokens. Version 0.10.2 changes only the mayor output budget and
profile version; all full windows were scheduled for fresh qualification with
unchanged acceptance thresholds.

Version 0.10.2 completed both maximum and intermediate windows with 25/25 timely
validations for each actor, zero technical loss and passing browser/engine gates.
Its following minimum-speed run encountered a kernel-confirmed global OOM kill
of the model process. The default 8,192 MiB prompt cache exhausted memory beside
the 1,792 MiB KV buffer and application/browser. This invalidates the complete
environment qualification even though one failure might fall below the numerical
loss threshold. Attempt 4's passing windows and stopped 1× run remain preserved.
Reference 0.10.3 requires `LLAMA_ARG_CACHE_RAM=2048` in the Ollama daemon's
environment, with model/context/output/cadence/driver settings unchanged. The
actual child setting and cache eviction were verified, followed by all three
fresh windows without resetting the backend between them. Final postflight
confirmed one continuous runner, no additional OOM event and unchanged model,
source, schemas, configuration and browser assets. The earlier failures remain
preserved alongside the passing measurements.
