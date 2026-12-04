# Independent emergency dispatch, version 1

`ai_autonomy/dispatch.py` implements the `dispatch-1.0.0` simulation protocol.
It is an abstract priority-based model, not a real jurisdiction's emergency
protocol. `ServiceSettings` supplies explicit component values. `initialize_dispatch`
creates an independent dispatcher and FD/PD/EMT units; `register_dispatch` connects
report delivery, periodic reassessment, response work and the mayor's bounded
urgent-request action. No inference or mayor availability gate controls dispatch.

## Delivered evidence and triage

Only observations actually delivered to the dispatch actor create or update
`dispatch_case` records. Global incidents do not enter its queue merely because
world truth contains them. Intake retains observed/received times, confidence,
report IDs, exact evidence and association with any reported incident IDs.
Duplicate delivery does not create another case; multiple reports naming the
same incident associate with it. Older conflicting reports remain historical
evidence and do not replace newer observed classification. Incident/report/case
identities remain traceable after closure.

Three safety bands are selected: life-threatening (0), urgent (1), routine (2).
Reported severity 3 or explicit reported threat to life starts at 0. Severity 2,
medical/fire reports and suspected gas hazards start at 1; remaining severity-1
reports start at 2. Unknown severity is conservatively 2. Unknown infrastructure
causes remain `suspected_gas`, `suspected_outage` or `suspected_communications`
based on reported symptoms;
triage never looks up the true cause. Scene inspection may later establish it.

Structured reports may also carry `injury` and `spreading` booleans and a strict
integer `injured_count` from 0 to 100. Any reported injury gives at least urgent
priority and an EMT slot; two or more reported injured people give life priority,
and three or more require two EMT slots. Reported active spread gives life
priority and two FD slots for fire/gas/unknown hazards. Missing fields remain
unknown, and later omission preserves earlier reported facts; an explicit new
observation may change them. Invalid numeric strings/booleans for counts are not
coerced and make the evidence uncertain. The case retains these reported values
separately from world truth and includes all reports in its evidence history.

Every 600 waiting seconds promotes a case by one safety band, stopping at 0.
Within a band, higher reported severity precedes lower severity, and uncertain
reports receive conservative preference over otherwise equal confirmed reports.
This complete `(aged_band, -severity, uncertainty_rank)` tuple defines safety
equivalence. The remaining order is expedited preference, original report time,
and stable case ID. Reassessment runs every ten seconds by default and on report
receipt. A mayor request cannot alter the safety tuple.

The selected response bundles are:

| Report | Required service response slots |
| --- | --- |
| Medical | One EMT; severity 3 also one FD rescue |
| Fire | One FD and one EMT; severity 3 uses two FD and one PD |
| Crime | One PD; severity 3 uses two PD and one EMT |
| Gas, electrical or communications symptoms, or established utility hazard | One FD hazard response |
| Unknown reported hazard | One FD and one PD |

Resource selection checks service, capability, staffing, capacity, readiness,
exclusive assignment, operating funding, home-facility availability/power/
communications/access, current communications and physical route feasibility.
It chooses the shortest feasible travel distance, then stable unit ID. Default
resources are one unit per service, two staff per unit and capacity one.
Required slots can receive partial/sequential response under scarcity; configured
multiple compatible units can respond concurrently. Waiting and route failure
never create units. No unsafe reassignment is implemented: an assigned unit
continues its existing incident until completion, interruption or cancellation.

## Physical response and outcomes

Lifecycle events explicitly record reported, awaiting triage, queued/deferred,
assigned, en route, on scene, resolved and closed states. Internal cancellation
releases assignments and records its cause. It is not an operator command.

Units travel through engine-owned route segments at eight meters/second by
default, including building approach and current road impairment multipliers.
Each segment takes at least one second. Closure or loss of capability/staffing
interrupts work or travel; the unit remains at its last committed node and the
case reenters the queue. Assignment sequence tokens prevent obsolete callbacks
from applying to a later assignment. A newer reported scene node releases and
replans from the unit's last committed location; it cannot turn the old route
into direct travel through closed roads. Every unit owns at most one assignment.

On-scene inspection creates new, delayed confirmed reports from the responder's
actual location and current incident conditions. Resolved, closed, canceled or
removed incidents do not generate a new symptom confirmation. A source-bound
utility incident also requires its own matching physical fault on a live target;
another fault at the same site cannot confirm a repaired incident. Hazard expiry
alone does not remove a persistent fault. Reports created before repair retain
their original content and observation time even if delivery occurs afterward.
Inspection does not read remote hidden incidents. Work duration is
`ceil(work_seconds × reported_severity / staffing)`, at least one second, with
`work_seconds = 120` initially. Response effectiveness declines with elapsed
report-to-completion time using `max(0.1, 1 - elapsed / (6 × aging_seconds))`,
multiplied by staffing relative to configured unit staffing, capped at one.

EMT treatment can restore up to 40 health points scaled by effectiveness. FD
suppresses fire spread or secures a utility failure scene; it does not
undo structural damage or supply free utility repairs. Utility containment leaves
`needs_repair` while that incident's physical fault source remains on its target.
Funded repair clears the flag and resolves the corresponding incident. A later
response completion cannot reopen an already resolved, closed or canceled
incident, and repairing one source does not clear another source's fault.
This also applies to `communications_outage`: inspection checks its own
`communications_failed` source, and completing an FD response does not restore
communications or clear the funded-repair requirement.
PD contains crime threats.
Affected residents receive a personal response-experience contribution scaled
by effectiveness. The case resolves after its required service slots complete,
then closes one second later. Units become available for other work.

A separate physical progression callback runs every 60 seconds without giving
new knowledge to dispatch. Untreated medical cases reduce the affected person's
health by two points per severity unit; uncontrolled fires increase colocated
building damage by the same amount. Uncontained crime worsens its affected
resident's safety experience. Physical effects are audited as world truth;
detection/reporting still determines who learns about them. Later hazard modules
add their own distinct progression and funded recovery rules.

## Urgent requests and strictly positive authority cost

The sole public action is `mayor.urgent_response`, with parameters `incident_id`
and a nonblank `reason`. Its reference may be a known incident, emergency report,
or dispatch case and must also be an explicit proposal target. It accepts no
unit ID, route, assignment, severity override, script or arbitrary state patch.
The central action registry rechecks mayor/snapshot knowledge and server state.
Ordinary status/report queries do not use this action and do not spend authority.

Submission atomically creates an `urgent_request`, schedules its channel delivery,
and debits `min(5, remaining positive authority)` in the selected bounded profile.
Zero authority rejects before creating a channel submission. Authority is stored
as a binary64 score. The exact configured debit is computed from the represented
values; the remaining balance rounds downward to the greatest representable
value no higher than that result. Thus even a positive subnormal configured
cost strictly decreases authority; rounding can charge less than one additional
floating-point spacing. Exact before/debit/after strings describe the actual
committed balance change, alongside numeric presentation values. The transaction
changes neither treasury nor satisfaction. Failure, refusal, scarcity and later
closure do not refund the debit. Engine identity handling charges an identical
logical retry once, rejects changed-content ID reuse, and charges a genuinely
new request again. Multiple requests set one boolean preference, never stacked
priority bonuses.

The delivery delay is five seconds. At receipt, dispatch immediately processes
its delivered evidence and reevaluates ordering/assignment within the same
transaction. If communications or the dispatcher are unavailable, the channel
records `delivery_failed`; dispatch receives nothing, changes no request-caused
ordering and creates no fabricated reply. Other dispositions are:

- `expedited`: preference advances an otherwise equivalent case, or a retained
  deferred preference later obtains resources/access.
- `deferred`: compatible resources or a usable route are unavailable; the
  preference remains eligible for later reassessment.
- `refused`: higher safety priority is protected, no dispatch record matches,
  or the incident is already closed/incompatible.
- `no_change`: the case already leads or already has its response assigned.

Every request preserves logical identity, submission/delivery state/times,
authority debit, rule version, queue order before/after, actual assignment effect
and a reason. Replies travel through the ordinary delayed channel. Retained
preferences log subsequent fulfillment separately. Dispatch alone chooses units;
expedition never makes travel instantaneous or commandeers assigned resources.

## Evidence and remaining integration

The owner harness in `.tmp/dispatch-m4-FZzZIQ8l/` passed 28 focused assertions:
paired B-before-A expedition, FIFO control, safety refusal, retained scarcity
preference, positive/fractional/zero authority boundaries, retry/content conflict,
new-request charging, failed delivery with no fake reply, no direct treasury
change, independent mayor downtime, completed response/closure and hidden-crime
exclusion. Further independent QA covers route/capability/multi-agency boundaries.
Six additional assertions in `location-change-results.json` verify re-routing,
stale callback rejection and that a false reported location cannot resolve the
remote true incident.
Eight assertions in `injury-spread-results.json` verify reported injury/spread
priority and service bundles, strict count interpretation, and retention of
earlier evidence when a newer report omits those fields. These close an EMS-03
coverage gap identified by independent QA.
All harnesses remain temporary and Git-ignored.

These are M4 component choices and evidence. Cause-based authority recovery and
fiscal operating constraints integrate at M5; full hazard/server dependence and
funded utility restoration integrate at M6; live mayor inference integrates at
M7. AT-06d and complete end-to-end acceptance remain assigned to those gates.

On the detailed Copley map, route selection includes the length of both access
approaches. An en-route unit commits each oriented street polyline and its
departure/arrival times in its journey. At an active building it follows the
same anchor-to-node approach as a resident. A report on a street subsegment
uses that subsegment from the reported node. Unobstructed off-street reports
can be reached by a direct connector. Physical street closures and delays
apply across split edges and their source aliases. [Copley geography](geography.md)
