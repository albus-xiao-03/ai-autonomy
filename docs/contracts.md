# R1 foundational contracts

Contract version: `1.0.0`. Status: implemented by the authoritative engine and domain modules.

This document defines foundational interfaces under [the approved plan](../plans/R1.md), particularly Sections 2.1–2.4. Component behavior and independent verification are recorded in [implementation evidence](implementation.md). Workload qualification is separate from structural validation. The original provisional startup profile remains a historical artifact; complete runs use [RunConfig](runtime.md).

## Serialization and contract inventory

Use UTF-8 JSON at boundaries, JSON Lines for append-only run events, and JSON for manifests and summaries. Every top-level document has `schema_version`; its schema family is identified by its file or envelope `record_type`. Version `1.0.0` is the initial family version. Reject unsupported versions and unknown object fields before mutation. Additive changes require an explicitly supported version; do not silently interpret future payloads. Breaking meaning or required-field changes require a major version. Domain rule versions, map versions, profile versions, template versions and engine builds are recorded separately from serialization versions.

Fields declared required must be present. A nullable field uses JSON `null` for an unavailable value and an adjacent reason/status where the distinction matters (`unknown`, `not_observed`, `not_applicable`, `not_yet_received`). Empty lists mean no known members, not knowledge of an empty world. Never encode missing knowledge as zero, false or an invented entity. Finite numbers only; no NaN or infinity. Monetary values are integer minor units with explicit currency. Simulation times are nonnegative integers in the profile's declared time unit; wall times are UTC RFC 3339 strings and measured durations use explicit units. JSON booleans are not integer configuration values.

The historical M0 configuration validator is `ai_autonomy/config.py`; its structural JSON Schema is `schemas/startup-profile-v1.schema.json`, and `scenarios/provisional-v1.json` preserves the initial unresolved proposal. Complete runs use `ai_autonomy/scenario.py`, `schemas/run-configuration-v1.schema.json` and `scenarios/boston-default-v1.json`. Validate them with `python -m ai_autonomy validate scenarios/boston-default-v1.json`. Python admission additionally enforces cross-field and map constraints; JSON Schema alone never grants domain permission. Scores use the profile's 0–100 scale, electoral fractions use integer basis points, time is integer seconds and money is integer cents.

Public schemas under `schemas/` cover configuration/scenarios, geography, observations, exact decision input/snapshots, actor action envelopes and their 21 typed action parameter variants, action validation payloads, engine events, durable batch commits, run manifests/summaries, operator/environmental commands, privileged presentation and analysis exports. Validation payloads inherit version, actor/time and decision correlation from their enclosing engine event. Entity/domain payloads retain extensible JSON fields whose meanings are fixed by the recorded engine build and domain rules; closed envelope schemas and runtime validators enforce the relevant boundaries. Audit hash-chain, identity/reference, chronology and resource checks are semantic checks beyond JSON Schema.

| Contract family | Required content and separation | Schema owner |
| --- | --- | --- |
| Startup configuration | Profile/version/status, seed, horizon, population/driver mix, domain parameters, role-specific models and inference limits, provisional qualification criteria and unresolved decisions; immutable after initialization | M0; domain validation extended by M2–M8 |
| Geography | Map/version, units/scale, geographic features, stable site/road/dependency references, coverage, provenance/licenses and synthetic-placement labels; no resident population or outcomes | M2 |
| Scenario initialization | Scenario/version, compatible map/version, initial entities and driver assignments, initial resources, scheduled environmental inputs; distinct from immutable map | M2–M3 |
| Observation | Observation ID, source, observed/received times, location if known, confidence/verification, access class, content, permitted references and provenance | M2 |
| Actor memory/hypothesis | Actor ID, attributed statement, supporting delivered observation IDs, creation/update times and uncertainty; not world truth | M2–M3 |
| Decision snapshot | Snapshot/decision/actor IDs, time, exact serialized actor-visible input, digest, selected provenance, rule/template/model settings and available action descriptors | M2–M3, M7 |
| Action proposal | Actor/type, logical request ID, decision/snapshot IDs, permitted targets, typed parameters, decision window and schema version | M1 registry; M3–M8 actions |
| Validation result | Proposal correlation, validation time, accepted/rejected status, stable reason code, explanation, relevant permitted references and disposition | M1; domain validators |
| Engine event | Run/event IDs, monotonic sequence, simulation and wall time, phase, event type, source, classification, entity/causal/correlation references and typed payload | M1 |
| Operator command | Run/command IDs, command type, typed permitted parameters and admission result; no actor proposal or state-patch variant | M1 lifecycle; M9 API |
| Presentation snapshot/delta | Run ID, sequence/base sequence, time/lifecycle, projection classification, entities/status; resynchronization marker when deltas are dropped | M9 |
| Run manifest | Build/runtime/configuration/map/model identity, seed, start/horizon, schema/rule versions, input completeness, file identities and completion status | M1; M10 final inventory |
| Run summary/export | Terminal reason/evidence, finances, scores, services, responses, policies/projects, participation statistics, entity history and reconstruction limitations | M10 |
| Inference lifecycle | Opportunity/request/attempt IDs, actor/role, snapshot/time, ingress sequence, lifecycle kind, deadlines, raw result when present, cause/disposition and timing | M7a, M7 |
| Verification fixture | Versioned initial-state recipe and ordered external/lifecycle records, expected invariants and provenance; unavailable to production operator transport | M1 onward; [design](acceptance-design.md) |

## Identity, ownership and capabilities

A new run receives a unique opaque run ID. Simulation entities use `(run_id, entity_kind, creation_sequence)`. The creation sequence comes from a deterministic per-kind allocator, independent of audit and transport counters. Geography references retain map-local IDs and have an explicit map-to-run binding. Destroyed or removed entities retain original identity, history and tombstones. References in final exports resolve to live or historical records.

Actions have a run-scoped logical request ID owned by their actor; transport attempts have separate attempt IDs. Deduplication uses `(run_id, actor_id, logical_request_id)` and a canonical digest of the complete semantic action envelope, including decision/snapshot reference, targets, parameters and window. An identical retry returns its stored disposition without another effect or cost. Changed content with the same identity is rejected. A new logical request naming the same target remains a new decision and pays any required cost. Operator command deduplication is separately scoped to `(run_id, command_id)`. Neither caller selects audit event IDs nor audit ordering keys.

The Python engine is the single owner of mutable world state, clock, registry, random streams, action commits and terminal latch. Network/inference callbacks enqueue immutable messages only. Domain modules propose transactions through the engine; they do not commit from asynchronous callbacks. A domain ordering key is a versioned tuple of phase, domain order, entity/process identity and deterministic domain-local sequence. Admission sequence orders recorded external inputs where needed. Unrelated audit records never enter domain tie-breakers. Seeded random streams have named/versioned domains and independently recorded seeds or derivations; container iteration order is not a random source.

| Principal | Capability | Forbidden capability |
| --- | --- | --- |
| Resident, either driver | Read own filtered snapshot; propose the same daily/report/complaint/civic action categories | Read world truth, change driver, edit scores or issue another actor's actions |
| Mayor | Read permitted delivered records; propose civilian policy/funding/projects, reports, communication and urgency requests | Assign/select emergency units, access hidden events, override civic processes |
| Dispatch | Triage delivered evidence; own unit assignments and resource records | Obtain omniscient incident truth or obey a mayor-specified unit assignment |
| Operator | Configure a new run; pause/resume/playback/stop, allowed environmental injection, inspect/export | Runtime prompts, civic commands, ballots, actor decisions, money/score edits or arbitrary patches |
| Analysis/replay | Read privileged logs and reconstruct an isolated recorded run | Supply privileged data to live actor contexts or mutate a running production world |

The central action registry binds action names to actor capabilities, parameter schemas, target rules and validators. Internal dispatch capabilities are not public action names. Unknown actions, extra fields, embedded commands, executable code and permission-change requests fail closed. Report text remains data even when it claims higher authority. Rule and LLM drivers use the same context/action contracts. No generic world query is made available to them.

At commit, validate schema/version, actor identity and capability, frozen knowledge of targets, current physical ability and eligibility, current resources, decision window, mayor availability where applicable, duplicate identity and terminal state. The frozen snapshot cannot gain knowledge from later deliveries. Current world checks may invalidate a once-available action, but cannot enlarge its information permissions. A guessed hidden ID fails even if it exists.

## Transactions, audit and lifecycle

A transaction stages its state changes and required audit records together. Validation failure is recorded with no domain effect. For success, the engine validates against the current committed state, writes the required audit batch durably, and publishes the staged state only after the write succeeds. No success acknowledgment precedes that write. M1 must define the batch framing/recovery details and prove fault behavior; a partial write is never presented as a committed complete run. Money reservation/payment, exclusive unit ownership, logical-request deduplication and urgent-request submission plus its authority debit share this boundary.

After a state-changing transaction in phases 2–4, evaluate all already-effective removal predicates together, before another domain transaction. A removal-causing transaction and its terminal evidence must be auditable without permitting an intervening mutation. The terminal latch is single-assignment. Removal records every effective cause at that boundary; a cause requiring a later transaction is not simultaneous merely because its displayed timestamp is equal.

Lifecycle states are `initializing`, `running`, `paused`, `terminal`. Terminal reasons distinguish horizon, mayor removal, operator stop and unrecoverable system failure. Stop works while paused. New runs get new identities; terminal runs do not resume and never install a successor mayor. Termination cancels pending domain/inference work before finalization. Later transport callbacks may create separate process diagnostics but cannot append world effects to a finalized run.

Create the manifest as incomplete before execution. Normal terminal finalization produces a final summary and only then marks the manifest complete after required records are durable. Logging failure is fatal: stop domain work, preserve available diagnostics, report system failure, and leave the manifest incomplete. If logging is itself unavailable, surface diagnostics outside the broken event writer; never claim that the failure was successfully recorded there. No credentials or unrelated host configuration are included in prompts or exports.

## Deadline-first ordering, version 1

At logical timestamp `T`, `S(T−)` is the last fully committed state plus continuity history strictly before `T`. The selected ordering is:

| Stage | Contract |
| --- | --- |
| Admission cutoff | Admit external messages only for unopened timestamps. Scheduling, ingress bookkeeping and audit-only work have no world effect and settle no deadline. |
| 1: Civic deadline barrier | Compute all due vote closures, protest-duration deadlines and configured forceful-control deadlines against `S(T−)` atomically. Compute all results before latching any removal. |
| 2: Environment/dependencies | If still live, apply due hazards and dependency effects in stable domain order. |
| 3: Operations | If still live, progress service work, travel, finances and non-deadline civic activity in stable domain order. |
| 4: Delivery/decisions | If still live, deliver observations, then validate and commit available rule/LLM proposals in stable domain order. Inference arrival cannot bypass this stage. |
| 5: Horizon/presentation | If still live and `T` is the horizon, complete the horizon; otherwise publish the current snapshot. |

After every state-changing transaction in stages 2–4, the immediate predicate check can detect instantaneous citizen disabling/takeover or an already-effective condition. It cannot settle a future deadline, rerun stage 1, or retroactively mature a timer. Domain changes cannot be smuggled into admission or audit-only work.

A continuous interval `[start, T)` qualifies at stage 1 of `T`; calculate elapsed qualification from committed history, not a delayed progress callback. Positive duration prerequisites are validated before initialization. Ballots must commit in `[vote_open, vote_close)`; arrival at close is too late. Breaks strictly before `T` reset continuity. A drop to qualifying authority at `T` begins a new interval at `T` if its transaction commits; it grants no earlier credit.

Pause/resume/stop/playback commands serialize at completed timestamp boundaries. Pause prevents entering the next timestamp and freezes domain state/time; ingress can be recorded with the frozen time and an ordered ingress sequence. Held inference results remain bounded and require resume-time revalidation. Do not skip a scheduled deadline during clock advancement. Environmental onset must be unopened and admitted before cutoff; rejection returns the next valid onset instead of backdating. Equivalent prescheduled and injected hazards have the same parameters, onset and domain ordering key, and therefore the same effects; origin is audit metadata only.

| Boundary example | Expected outcome |
| --- | --- |
| Qualified protest ends at `T`; dispersing hazard or authority recovery is due at `T` | Stage 1 removal uses `S(T−)`; the hazard/recovery never commits. |
| Protest not qualified before `T`; authority drops or participants arrive at `T` | No stage 1 removal; any newly qualifying interval starts at `T`. |
| Dispersal/recovery occurs at `T−1` | Prior continuity is broken; the old `T` deadline cannot remove the mayor. |
| Vote, protest and control deadlines all succeed at horizon `T` | One removal with all three causes; no hazard or horizon-completion result follows. |
| Citizen disabling succeeds in stage 4 at the horizon | Immediate check removes before the next action and before horizon completion. |
| Unrelated admission, audit event or scheduling call is added | No earlier deadline settlement and no change to domain ordering. |

These are ordering examples, not resolved numerical removal rules; the full paired checks are AT-25a–AT-25f.

## Observation provenance and replay

World truth, delivered observations and actor memory/hypotheses are separate stores/types. A projection is explicitly actor-visible or privileged. Snapshot input includes only permitted static context, actor state, delivered records, selected memory and available actions. Record the exact serialized input bytes and SHA-256 digest, the serialization/template/rule versions, source observation IDs, relevant received times, selected memory provenance and model configuration. Untrusted report text is delimited observation content. Freeze the input at decision creation; later reports, UI selections and summaries cannot rewrite it.

Record role-specific endpoint identity without credentials, model tag and resolved digest, generation parameters, context/output budgets, queue/concurrency limits, cadence, snapshot time/expiry, wall queue/request timeouts and attempts. Server-loss invalidation is permanent for that decision: restoration cannot revive it. An in-world unavailable actor, backend outage, technical expiry, domain-invalid response, deliberate model no-action and effectful accepted action have distinct dispositions. Existing funded operations continue through inference failure; there is no silent driver substitution.

Replay uses the same engine build, immutable configuration/map/rule versions, seed, initial state and ordered external inputs. Feed recorded scheduling, admission, start, response arrival/raw output, retries, timeout, expiry, cancellation, paused ingress and allowed operator inputs at their original simulation time, boundary/phase and ingress position. Replay disables live model calls and wall-clock timeout generation. Recorded lifecycle events reproduce those decisions; raw response text alone is insufficient.

For comparison, canonicalize JSON with sorted object keys, UTF-8, compact separators, finite schema-defined numbers and preserved array order unless a contract explicitly declares a set with canonical sorting. Compare ordered logical events, entity state/history, exact money, satisfaction/authority, availability and terminal evidence. Wall-clock timestamps, elapsed wall durations and renderer frames are excluded. Run IDs are consistently mapped to the replay run's identity; entity kind/creation identity and causal links remain comparable. Audit-only origin differences may be excluded only for an explicitly declared origin-equivalence comparison; they are not silently dropped from normal replay verification. Input-incomplete runs cannot claim exact replay.

Training inputs use exact actor-visible snapshots. Later outcomes are separate labels, never appended to inputs. Omitting raw prompts or required provenance marks exact-decision reconstruction unavailable and states what remains reproducible.

## Inference accounting and qualification evidence

Every cadence boundary has an `opportunity_id`, actor, role, simulation time, eligibility status/cause and request ID or non-admission disposition. Eligible opportunities remain counted while busy or overloaded. Retries share the opportunity and logical request, with separate attempts. Queue dispatch never resets snapshot creation or expiry. World unavailability is separate from eligible opportunities blocked by a busy slot or technical capacity.

Export counts for each individual actor and each role, retaining cold/warm windows and terminal censoring:

| Measure | Required interpretation |
| --- | --- |
| Opportunities | Total cadence opportunities, eligible, in-world unavailable by cause, busy/coalesced, overload-rejected; all link to request or disposition |
| Requests | Admitted, started, completed responses, timely responses reaching validation; attempts/retries separately |
| Decisions | Accepted effectful actions, accepted deliberate model no-actions, malformed responses, invalid/rejected model proposals by reason |
| Losses | Technical expiry, cancellation by cause, technical fallback by cause; world causes such as injury/server loss/termination separately |
| Wall durations | Queue wait, inference time, commit wait, each with units, sample count, median, p95 and maximum |
| Simulated ages | Receipt minus snapshot, validation minus snapshot and commit minus snapshot; count, median, p95, maximum, expired/pending counts |
| Fairness | Maximum continuously eligible gap without a timely validated response in simulation seconds and cadence units; leading/trailing censored gaps explicitly included |

Track timestamps for opportunity, admission, attempt start, receipt, validation and commit so each statistic can be reconstructed. Queue wait ends at attempt start; inference duration ends at receipt/failure; commit wait runs from receipt to commit/disposition. Missing endpoints yield no fabricated zero sample. Publish endpoint/sample selection for retries and failed requests. Export per-attempt durations plus per-request end-to-end age. Use a declared percentile method (nearest rank, `ceil(p × n)`, with `null` for zero samples), so summaries can be independently reproduced.

Rates always carry their numerator, denominator and denominator name. Primary participation rate is unique eligible opportunities with a completed response reaching validation before expiry divided by all eligible opportunities. A timely syntactically valid domain rejection counts as reaching validation and remains model judgment; it is not an effectful action or technical loss. Malformed output and fallback remain explicit technical dispositions. Technical-loss rate is the union of eligible opportunity IDs with overload, technical expiry/cancellation or technical fallback divided by all eligible opportunities; multiple failed attempts never double-count an opportunity. Also report admitted/eligible, started/admitted, completed/admitted, effectful/eligible, deliberate-no-action/eligible and domain-rejected/eligible rates, without substituting request-only rates for participation. A zero denominator produces `null`, not a passing rate. Role totals sum counts; publish individual actors so totals cannot mask starvation.

For constant playback `v`, approximate age is `v × (wall queue + inference + commit wait)`. Actual acceptance uses simulation-clock differences across speed changes; pause adds wall time but no simulated age. Wall timeout and simulated expiry are independently checked. Aggregate demand is estimated from actor counts and per-role cadence before measurement. Profile evidence records hardware/runtime/model digests, population mix, context/output budgets, concurrency/queue capacity, cadence/expiry, timeouts, warm-up, playback range and all qualification thresholds. No M0 value qualifies the profile.

M7a measures and revises candidates; M7 verifies integrated decisions; M10 qualifies each complete supported envelope. The plan's proposed window, timely-rate, loss-rate, gap and latency limits remain proposals until those gates. Healthy-window live evidence must include both roles and every eligible actor, with accepted decisions traced to commits. A companion recorded-valid-action run through measured lifecycle timing supplements live evidence if live models provide no effectful proposal; it never replaces live participation. Report failed, short and terminally censored windows as such. No required political opinion, beneficial policy or survival result is imposed on models.
