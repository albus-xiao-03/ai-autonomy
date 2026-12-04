# Residents and rule behavior, version 1

`ai_autonomy/residents.py` implements M3 resident initialization, daily life,
shared actor actions, complaints and civic initiation interfaces. The rule
version is `resident-rules-1.0.0`. Runtime values are explicit in
`ResidentSettings` and saved with each scenario; these are component development
choices, not owner-mandated gameplay values or inference workload qualification.

## Initialization and driver boundary

`initialize_residents(tx, city, settings)` runs once before startup and allocates
stable run-scoped IDs. It binds residents across the 22 synthetic residential
buildings, records their home access nodes and occupancy, and initializes needs,
health, personal cash, satisfaction factors and civic state. Rule/LLM assignments
are fixed for the run. All-rule, all-LLM and mixed populations are supported;
the proposed default is 50 of each. Initial satisfaction is 70, health 100,
hunger/fatigue 20, and household cash 100,000 USD cents. A named seeded stream
assigns vote/protest/force organizing preferences; it grants no global knowledge.

`register_residents(engine, city, settings)` registers physical updates and the
same action vocabulary for both drivers. `choose_rule(visible)` is a pure
function whose sole input is the exact filtered decision snapshot. It returns
an action type, targets, parameters and rule ID. It has no engine/world reference
and never calls inference. Rule decisions preserve snapshot ID, exact-input
digest, selected rule/version and complete proposal. LLM residents receive the
same physical updates but never silently execute rule choices; their actual
inference integration is owned by M7a/M7.

## Daily life and exact household amounts

Physical updates run at a configurable cadence, staggered across residents
(default 60 simulated seconds). Hunger grows by elapsed seconds/300 and fatigue
by elapsed seconds/600, capped at 100. Rest lowers fatigue by 20. Shopping costs
500 cents and lowers hunger by 30, with sufficient-cash and live commercial-site
checks. Work and shopping require an accessible, available, nonremoved commercial
building at the current access node. Normal rules walk home to rest or to a
permitted static commercial site; they do not teleport to an activity.

A move uses the resident's current physical point, the site's mapped approach and
the current walkable graph. A journey commits one oriented leg at a time, from
building to street, along each routed edge, then from street to building.
`resident.leg_started` records the journey and leg IDs, vertices, destination,
departure and arrival times. The duration includes delays on the physical road.
Compact maps use their endpoint segments and straight building approaches.

`resident_position(city, state, resident_id, sim_time)` returns the point at the
elapsed fraction of the leg's arc length. The last visited routing node is a
separate field. Direct exposure, local witness distance, incident creation at a
resident, presentation snapshots and inspection use boundary-time positions.
`scenario.hazards.witness_radius_meters` controls resident witness range. A
positive exposure appears in the privileged `hazard.resident_exposure` record.
Reports reach actors through the usual detection and delayed delivery path.

When an active segment closes or a traveler becomes unavailable, the engine
stores their point at that boundary and invalidates the queued arrival. A new
move can take an accessible remainder of that same road or approach. While
every exit is blocked, the resident stays at the stored point.

A separate economic schedule runs every 86,400 seconds by default, independently
of decision cadence. Each living household receives 20,000 cents of recurring
synthetic income and owes 10,000 cents of living costs. Available cash pays costs
and prior unpaid obligations; unmet obligations remain recorded. This is a bounded
household model, not wages contingent on every individual activity or a labor/
banking economy. It creates no government treasury money. M5 applies tax/relief
and fiscal consequences through their own exact ledger rules.

A separate daily incident opportunity uses named seeded streams. With the
versioned 70% candidate probability it creates at most one medical, fire or crime
incident that day at a living resident's location. Active resident-origin
incidents are capped at `max(1, population // 10)`. Severity is 1–3. Incident truth
is recorded without direct delivery to mayor/dispatch. Actual witnesses must
observe symptoms and their driver must choose to report. Hazard demand and full
service consequences remain M4/M6 responsibilities.

## Experienced satisfaction and rule persistence

Every update records prior/new satisfaction and all eight factors: services,
safety, taxes/affordability, housing, policy, disaster, response and needs.
Trusted domain outcomes may add causally recorded personal experience values.
Local household observations add these versioned candidate effects:

- Home power/communications loss contributes −20/−5 while the resident is at
  home; home structural damage contributes up to −25 at one quarter of damage.
- Known displacement contributes −30. A destroyed home does not reveal itself
  to an away resident: displacement becomes known on returning or through a
  delivered `housing_status` report naming that home and `displaced: true`.
- Taxes contribute up to −20 relative to personal periodic income, and unpaid
  household obligations contribute −10 affordability.
- Unmet needs above 50 contribute −1 per five points. Health loss contributes
  −1 per five health points. Personally delivered incident evidence contributes
  −10 safety for 1,800 seconds after observation.

The target is initial satisfaction plus summed factors, clamped to 0–100.
Satisfaction approaches that target by `min(1, elapsed_seconds / 180)` of the
remaining difference at each update, rounded to four decimals. These rules
operate on personal experience; they do not query hidden incident outcomes for
the rule driver. M5/M6 supply policy/service/disaster/response effects and M8
must demonstrate the complete independent civic-removal causal chain.

Dissatisfaction is 100 minus satisfaction. Rules require strictly more than 40
to complain and strictly more than 70 to organize/join escalating civic action.
Each condition must persist for 180 seconds; falling back to/below its threshold
resets its timer. Complaints are limited to one per resident per 600 seconds,
enforced identically for rule and LLM proposals. Protest exit uses dissatisfaction
strictly below 55, providing hysteresis. Persistent grievances can produce later
complaints; each complaint records prior complaint IDs and their resolution
states, creation time, issue, severity, location and a delayed mayor report.
Communication failure is retained by that report's delivery record.

Rules prioritize personally observed incident reports, protest exit, delivered
open-ballot notices, persistent complaints, civic escalation and daily needs.
A report proposal uses the exact evidence in its frozen decision snapshot.
A later conflicting observation cannot replace that evidence at commit. All
parameter IDs must be declared targets and known in the snapshot.

## Civic initiation and local awareness

Both drivers can move, perform activities, report incidents, complain, start/
join/leave protests, start/support petitions, vote, and start/join abstract
forceful-removal efforts. No corresponding operator-control endpoint is added.
Both regular civic paths converge on the same permitted static City Hall site;
forceful organizing approaches the designated physical server site. Residents
must reach an accessible site and be currently eligible before participation.

Opening a `civic_process` freezes its initial electorate and records category,
status `organizing`, opener, location/access node, participants/supporters,
complaint and awareness-report causes, ballot store and unset continuity timers.
Forceful initiation records intent and citizen participation only; it does not
seize/disable the server or declare removal. Joins validate known process identity,
category, eligibility, location and current access. A resident does not join
multiple processes simultaneously. Protest leaving removes attendance and own
membership. Ballots require a known petition in `voting` state, commit within
`[vote_open, vote_close)`, belong to the frozen electorate and occur once per voter.

Organizing creates delayed reports for residents currently within 180 meters,
including the organizer. The report identifies the campaign, category, site,
status and access node; it does not reveal remote world state. New joins spread
notices to nearby residents and existing participants repeat outreach at most
once per complaint cooldown. Other residents learn campaign IDs only through
actual delivery. Own immediate participation is recorded in personal civic state;
it does not give every resident knowledge of the process. Communication outages
can prevent notices from reaching another resident. Snapshot known-target checks
still apply to later choices.

Petition/vote completion, quorum/majority, protest continuity, authority dynamics,
forceful access/resistance/control, process closure and independent removal are
owned by M5/M6/M8. M3 cannot label ordinary protest or server intent as successful
removal. Later domain modules must preserve these resident-created identities and
causal records while supplying their completion state machines.

## Temporary evidence

The focused harness in `.tmp/residents-m3-17Seo7I4/` exercises driver mixes,
zero inference by rules, actual persistent complaints and protest initiation,
local notice delivery, complaint histories/cooldowns, pure selection/hysteresis,
economics independent of decision cadence, local detection before reports, and
shared LLM action validation. All 30 checks passed again after QA fixes; the final
owner report is `final-results.json`. Independent QA additionally
identified and prompted fixes for remote-home information leakage, removed shop
availability, report evidence changing after a snapshot, and a nonmember protest
leave interfering with other activity; final QA evidence
is recorded by the root milestone report. No permanent harness was created.
