# R1 acceptance design at M0

Design version: `1.0.0`. This is a verification format and case design, not a permanent test harness or evidence that later application milestones pass. The approved [R1 plan](../plans/R1.md) and [requirements](../specs/R1.md) retain every AT-01–AT-26 requirement. [Foundational contracts](contracts.md) define the comparison and boundary rules.

Temporary executable checks and their evidence belong in a fresh path under repository-root `.tmp/`, preserved after use. A permanent package-wide harness requires the separate explicit request described in `CONSTRICTION.md`; this document does not create one. No test-only fixture action becomes a production operator capability.

## Headless fixture format

Use a versioned UTF-8 JSON fixture envelope with these fields when each owning component exists:

| Field | Purpose |
| --- | --- |
| `schema_version`, `fixture_id`, `description` | Format identity and the concrete invariant under examination |
| `requirements`, `acceptance_cases` | R1 IDs and AT IDs, including applicable review subcases |
| `engine_build`, `contract_versions`, `profile_ref`, `profile_digest` | Exact implementation and immutable configuration being exercised |
| `seed`, `map_ref`, `scenario_ref` | Reproducible initialization; explicitly absent for an M1 synthetic engine fixture |
| `initial_state_recipe` | Named component-owned setup with typed data; never arbitrary code or production HTTP payload |
| `ordered_inputs` | External inputs/lifecycle records with simulation time, boundary/phase, ingress sequence and typed payload |
| `expected` | Logical event ordering, state invariants, terminal reason/evidence or expected rejection; no required model opinion |
| `provenance` | `synthetic`, `recorded_live` or a declared mixture; model digest/settings/input references for recorded inference |

Fixture initial-state preparation is performed before engine initialization through an isolated component interface. It may establish treasury balances, reports or civic histories for focused invariants. Such preparation is visibly synthetic and cannot demonstrate independently reachable civic behavior. AT-14a instead starts at normal proposed authority and records the complete modeled service/policy/civic decline, awareness and participation chain without score edits, urgency spending, vote or seizure.

An M1 fixture can use synthetic entities and transaction callbacks owned by the temporary verification program. It need not wait for map assets, residents, finance or civic domain modules. The civic-deadline interface is exercised with explicit synthetic predicates/history, while actual voting/protest/control semantics are verified only in M8. This keeps milestone dependencies acyclic and prevents a foundation probe from being labeled domain acceptance.

## Recorded responses and lifecycle

A recorded-response fixture contains exact actor-visible input or its immutable artifact reference/digest, snapshot/decision/opportunity/request IDs, role/actor, model tag/digest, template and generation settings, raw returned bytes/text, parsed proposal if parsing succeeded, and validation/commit disposition. Missing output on timeout is `null` with a cause, not a fabricated no-action response.

Each lifecycle record carries:

```json
{
  "schema_version": "1.0.0",
  "record_type": "inference_lifecycle",
  "sim_time": 120,
  "boundary": "paused_ingress",
  "ingress_sequence": 7,
  "actor_id": "fixture-run/resident/1",
  "role": "resident",
  "opportunity_id": "opportunity-3",
  "request_id": "request-3",
  "attempt_id": "attempt-1",
  "snapshot_id": "snapshot-3",
  "lifecycle_kind": "response_arrived",
  "payload": {
    "response_artifact": "response-3.json",
    "disposition": "held_pending_resume"
  }
}
```

This is a format example; the future M7 schema supplies the complete typed payload union. The illustrative time is not a proposed cadence or timeout. Record all admission/start/retry/arrival/timeout/expiry/cancellation events, not only successful responses. Capture paused ingress at the frozen simulation time and ordered position. Replaying a fixture feeds lifecycle events into the same engine without real inference or fresh wall-clock deadlines. Revalidation still applies at commit. A record claiming an action was accepted never bypasses validators.

Separate three evidence paths: deterministic synthetic domain fixtures; replay of captured live lifecycle; actual configured Ollama with live requests. Controlled valid proposals can prove effectful action paths under measured load, but cannot replace the sustained live per-actor/per-role participation window required by AT-26a. Do not count repeated attempts as new opportunities or domain-invalid model choices as technical expiry.

## Startup and boundary validation cases

Each rejection should identify the field/path, rejected value when safe, reason, and permitted range or repair. Validate before a run mutates state. The M0 configuration validator handles the currently declared structure and numeric/cross-field constraints; later component validators add map/physical/domain semantics. The validation report must distinguish checks actually executed from designed checks awaiting their owner.

| Case | Required rejection or boundary evidence | Owner |
| --- | --- | --- |
| Versions and types | Unknown version, extra field, string/bool passed for integer, nonfinite numeric, absent required field and undeclared null fail explicitly | M0, every boundary owner |
| Score thresholds | Values outside scale, inverted complaint/protest thresholds, invalid hysteresis or thresholds outside initial bounds fail; equal allowed boundaries are checked explicitly | M0 structure; M3/M5 semantic rules |
| Rates and fractions | Negative rates, proportions outside their declared interval, inconsistent tax/relief/resource bounds and impossible minimum/maximum pairs fail | M0; M3–M6 |
| Times | Negative horizon, zero/negative required durations, negative onset, malformed cadence/expiry/timeouts fail; expiry is measured from snapshot, not dispatch | M0; M1/M7 |
| Population | Negative counts, zero total population where the scenario requires residents, inconsistent total/mix, unknown driver and runtime driver replacement fail; all-rule/all-LLM configurations remain valid alternatives | M0/M3 |
| Resources | Negative funds/capacity, commitments exceeding resources, inconsistent bounds, zero required default service capacity and duplicate initial ownership fail | M0 field constraints; M4/M5 |
| Inference limits | Nonpositive queue/concurrency/context/output limits, invalid playback interval, output incompatible with context budget and malformed endpoint/model assignment fail; no unmeasured support claim is accepted | M0/M7a/M7 |
| Removal profile | Invalid fractions, nonpositive duration, invalid authority threshold, missing prerequisites and empty-electorate handling fail or produce the declared nonsuccess state; no division by zero or automatic removal | M0 basic constraints; M8 semantics |
| Map references | Unknown node/site/road/dependency target, duplicate ID, invalid geometric coordinate/scale and unresolved facility/server reference fail before initialization | M2 |
| Map connectivity | Initial residents/services/server sites lack necessary routes, inaccessible default facilities, invalid dependency graph or missing subsystem-supporting placement produce actionable errors | M2 |
| Cross-document compatibility | Scenario/map/profile versions disagree, driver assignments disagree with population, model digest/settings are unresolved where required, or referenced artifacts differ from digest | M2/M3/M7/M10 |
| Fixed configuration | Runtime changes to profile/seed/model/template/mix/removal rules require a new run; environmental commands with extra political/action fields fail | M1/M9 |

M0 permits explicitly declared unresolved fields, such as cadence or expiry, to remain `null`; this means not selected, not an invalid numeric value or unlimited capacity. The structural JSON Schema and Python cross-field validation are both exercised, with Python validation authoritative for cross-field constraints. M0 does not validate nonexistent map assets or infer final values for unresolved domain models. Use temporary invalid copies of the provisional profile, preserving the original. Record each input change, validator error and expected outcome. Numeric constraints and provisional values are not promoted to owner-approved gameplay defaults by passing these checks.

## Small component acceptance fixtures

| Fixture | Core assertion and required negative control | Milestone / acceptance |
| --- | --- | --- |
| Atomic deterministic transaction | Same initialization, seed and ordered inputs replay identical logical events; invalid action makes no state change; identical retry applies once and changed-content reuse fails | M1; AT-22–AT-23 |
| Lifecycle freeze | Pause prevents next timestamp and domain changes; incoming inference only enters bounded holding; resume revalidates; stop while paused is terminal | M1/M7; AT-12, AT-24 |
| Logging fault | Fail a write before publication and during terminal batch; no success acknowledgment, no complete manifest, explicit failure and preserved available diagnostics | M1/M10; AT-26 |
| Hidden observation | Unwitnessed crime absent from mayor/dispatch contexts; valid witness and delayed delivery introduce only permitted knowledge; guessed IDs and privileged UI data fail | M2; AT-18–AT-19 |
| Expedited response | Equivalent B overtakes A for the next compatible unit; higher safety priority cannot be displaced; scarce resources defer and failed communication causes no reevaluation | M4; AT-05a–AT-05c |
| Urgency identity/cost | Positive debit is atomic with each new valid submission, including failed delivery/refusal; final fractional balance debited, zero blocked, retry once and changed identity content rejected | M4/M5; AT-06a–AT-06d |
| Treasury constraints | Reservations/payment/cancellation reconcile; concurrent commitments cannot overspend; recoverable shortfall and persistent insolvency have distinct lawful outcomes, neither is automatic removal | M5; AT-08–AT-09b |
| Server and hazards | Each required dependency can fail; funded recovery respects access/time; old mayor response stays invalid after restoration; disasters alone never count as citizen seizure | M6/M7/M8; AT-11–AT-17 |
| Participation accounting | Busy/overload opportunities remain in denominators; retries deduplicate; deliberate no-action, domain rejection and technical fallback stay distinct; each actor's age/gap/loss is visible | M7a/M7/M10; AT-26a–AT-26c |
| Operator boundary | Crafted API commands cannot set scores/funds/ballots, prompts, units or actor decisions; permitted environmental input validates onset and data | M9; AT-20 |

These fixtures do not replace the full plan matrix. In particular, live complaint-to-policy evidence, all five distinct hazards, each independent civic removal pathway, a usable offline Boston UI and the complete reference workload remain release gates.

## Deadline-first fixture pairs

Use deterministic clocks and explicit history. Any numerical values instantiate a labeled candidate profile and are not additional R1 requirements.

| Plan subcase | Inputs and comparison |
| --- | --- |
| AT-25a | Qualify protest on `[start,T)`, schedule dispersal at `T`: removal precedes and suppresses hazard. Repeat without prior qualification: hazard commits. |
| AT-25b | Run the same hazard once prescheduled and once injected before cutoff with equal domain key: logical effects/terminal result match, with declared origin differences. Inject at a closed onset: reject and supply next valid onset. |
| AT-25c | Add unrelated ingress, scheduling or audit-only work: no early settlement or changed ordering. Add an unrelated transaction after the barrier: it cannot run if phase 1 terminated. |
| AT-25d | Schedule recovery at a qualified deadline: completed interval wins. Schedule threshold crossing downward at `T`: preceding interval gets no credit and a new interval starts at `T`. |
| AT-25e | Move interruption to `T−1`: reset/cancel continuity and prevent removal at old `T`. Ballot committed before close counts; ballot at close does not. |
| AT-25f | Put passing vote, protest and control deadlines at horizon `T`: one terminal result with all causes, no later hazard/horizon result. Separately commit instantaneous citizen disabling in phase 4: latch before the next action. |

Compare terminal effective time, all causes/participants, authority/finances, no successor, no subsequent domain event and single finalization. Pair paused-before-deadline and resume cases to show ingress cannot settle the deadline while time is frozen. Domain tie-breakers must stay invariant when an unrelated audit record is inserted.

## Evidence record and release limits

Every executed check records engine build, exact configuration and digests, relevant contract/rule versions, seed, ordered inputs, model provenance when applicable, expected/actual result and artifact paths. A temporary check report separates pass, fail, not executed and unsupported; designed cases are not passes. Store raw timings and opportunity links behind summaries so denominators and percentiles can be recomputed.

M7a measures representative mixed population plus mayor using M1–M3 contracts, realistic contexts and candidate playback settings. It needs no completed M4–M6 implementation. M7 repeats integrated action/lifecycle checks. M10 reruns the full system and browser envelope, documents failures, fixes qualification thresholds with justification and verifies AT-01–AT-26. Healthy performance windows and intentional outage/overload resilience windows are reported separately. Short or terminally censored windows do not qualify performance. M0 dependency compatibility and profile validation establish neither model capacity nor R1 completion.
