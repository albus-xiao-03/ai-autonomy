# R1 resolved design register

Version 1.0.0, updated 2026-12-01. The approved [plan](../plans/R1.md) and
[requirements](../specs/R1.md) are unchanged. This register records the choices
made at their implementation gates. These are synthetic simulation rules, not
claims about Boston's real economy, emergency protocols or infrastructure.

The executable default is [boston-default-v1.json](../scenarios/boston-default-v1.json),
scenario `boston-r1@1.0.0`, map `boston-compact@1.0.0`. Its complete strict
configuration is serialized into every run manifest. The M0 provisional profile
and M3 resident-development profile remain historical artifacts, with their
original versions and unresolved/unsupported status. They are not silently
upgraded into complete-run defaults.

Configuration cannot certify its own performance: `qualification: unqualified`
is deliberately the only admitted value. A capacity report identifies the exact
measured build, settings, hardware, browser, window and resulting support scope.
Changing a fixed setting creates a new configuration and requires a new run.
Only pause, resume, bounded playback, stop and environmental injections are
runtime operator controls.

## Resolution of plan Section 5

| Topic | Selected behavior and values | Rationale and evidence |
| --- | --- | --- |
| Ownership, schemas, ordering | One Python owner; staged transactions; durable audit before state publication; stable per-domain IDs/RNG; one-second deadline-first phases and immediate checks of already-effective removal | Prevent double spending, duplicate effects and same-timestamp races. [Engine](engine.md), [contracts](contracts.md); independent M1/M8 and AT-25 paired checks |
| Runtime and dependencies | Debian 13 x86_64, Python 3.14.10, Node 24.22.3/npm 11.21.3, uv 0.13.10, Chromium 156.0.8078.114, Ollama 0.40.19; exact Python/npm direct and transitive locks | Executable compatibility and clean-install verification; other platforms unqualified. [Setup](setup.md) |
| Startup configuration | Strict frozen complete `RunConfig`, schema 1.0.0; cross-field/map checks before audit creation; no null operational tuning | Historical provisional configuration remains separate. [Runtime](runtime.md), published configuration/map schemas, independent API negative checks |
| Population and mix | Default 100 residents: 98 rule and 2 LLM; separate LLM mayor. All-rule, all-LLM and mixed new runs supported; nonempty population and fixed assignments | The original 50/50 live candidate exceeded local CPU capacity. Both drivers remain implemented; only the measured mix receives workload qualification. Independent M3 and full API mix checks |
| Clock and horizon | Integer simulated seconds; event scheduler; default horizon 2,592,000 seconds (30 days) | Deadlines cannot be skipped; wall pacing does not alter domain durations. Reference windows are shorter than the configured horizon and do not establish month-long capacity |
| Satisfaction and resident rules | Initial 70/100; dissatisfaction strictly above 40 for complaints and 70 for protests; persistence 180s, complaint cooldown 600s, exit threshold 55; default physical/rule cadence 300s; walking 1.4m/s, organizing radius 180m | Experienced factors and filtered local knowledge drive decisions; persistence and hysteresis prevent per-tick spam. [Residents](residents.md); M3 and autonomous AT-14a |
| Authority bounds and urgency | Initial 70, bounded 0–100; each valid urgency debits `min(5, positive balance)`, blocks at zero; identical retry once, new logical request charged again, no refund | Cost remains independent of money/satisfaction and fulfillment. [Dispatch](dispatch.md); AT-05a–c, AT-06a–c |
| Authority causes and recovery | Service funding below 75% loses 2 per fiscal period; restoration from below 75% to at least 95% earns 1 once; measured beneficial/harmful policy outcome adds/subtracts 3 | Real service/policy outcomes supply causal loss/recovery; communication alone gives no gain. AT-06d, harmful policy/complaint tests and normal-authority autonomous protest reachability |
| Dispatch | One FD/PD/EMT unit by default, two staff each; life/urgent/routine safety bands; aging every 600s, reassessment 10s, channel 5s, travel 8m/s, base work 120s; preference only inside a complete safety-equivalent band | Scarcity, physical routes and multi-agency bundles remain real; no mayor/operator unit assignment. [Dispatch](dispatch.md); independent M4 and M6 |
| Vote | Petition 20% of fixed opening electorate, vote duration 86,400s, turnout at least 50%, strict majority of cast ballots; ceiling percentage counts and empty-electorate failure | One effective eligible ballot, exclusive close boundary and independent public/paper notices. [Civic](civic.md); AT-13 and AT-25 |
| Protest | At least 30% of opening electorate physically within 40m; available and health at least 20; authority at most 20 continuously for 21,600s | Attendance/authority breaks reset continuity; ordinary protest can survive without removal. Blockades affect public/crew access without erasing their own attendance. AT-14/14a |
| Forceful removal | Actual accessible surviving server facility; at least 3 citizens, strictly more than base resistance 2 plus operational local PD staffing; continuous control 300s | Citizen physical causation is required; disaster damage/outage alone never removes the mayor. AT-15 and independent M6/M8 |
| Treasury and borrowing | Synthetic USD integer cents; no borrowing; initial 10,000,000; household tax 2,000 per 86,400s, maximum 20,000; actual household affordability, arrears and oldest-first obligations | Exact reservations/payments/releases prevent invented funds. Recurring base costs total 80,000; dynamic buildings add 1,000 each. [Government](government.md); AT-08/09a/09b |
| Services, policies and projects | Tax/service/maintenance/relief; authority minimum 10, 2 enactment slots, delay 120s, fee 2,500, evaluation 600s, duration 86,400s. Construction 250,000/3,600s; demolition 100,000/1,800s; 2 work slots, 60s progress, relocation 5,000/person | Reserve full cost; pay actual progress; cancellation releases only unspent funds; physical clearance/access/dependencies and future footprints are enforced. AT-07–10; actual complaint-linked policy response and ledger trace |
| Server and funded recovery | Structure below 80 damage plus power/communications; access-only loss degrades servicing. Backup 120s costs 50,000. Recovery reserve up to 500,000, 2 crews, repair 100,000/300 working seconds plus travel at 8m/s, checks 30s | Finite purchased backup, independent funded repair and source-specific damage prevent free or accidental recovery. Epoch invalidation permanently rejects obsolete mayor decisions. [Infrastructure](infrastructure.md); AT-11/12 |
| Hazards and utilities | Five required natural kinds plus independent outage/gas leak. Progress 30s; default hourly autonomous probability .02, duration 120–900s, radius 200–700m; bounded distinct exposure formulas | Same propagation for admitted scheduled/operator events; union blockages, maximum road multiplier, retained damage by source. Symptoms require actual detection; inspection may establish cause. [Hazards](hazards.md); AT-16/17/25b |
| Observations and communication | Delivered observations retain source, observed/received times, uncertainty, location, known IDs and provenance; local/network/inspection channels; cameras cannot smell gas; unknown crime remains hidden | Exact frozen decision input is distinct from privileged presentation. Selected memory must cite delivered evidence. [Observations](observations.md); AT-18/19 and independent live-input checks |
| Boston geography | Original MIT-licensed synthetic map: 4 named neighborhoods, Charles River/Harbor, 21 nodes, 37 roads, 40 buildings, 5 cameras, 115 dependency edges | Offline, connected initial routes, alternate tunnels and an uncovered site support visibility/access cases. No imported geodata or surveyed-city claim. [Geography](geography.md); independent M2 |
| Model roles and prompts | Local `qwen3:0.6b` Q4_K_M, digest `7df6b6e09427a769808717c0a93cadc4ae99ed4eb8bf5ca557c90846becea435`; separate role settings, template 1.0.0, temperature 0, context 16,384, mayor/resident output 384/192, eight CPU threads; backend prompt cache 2,048 MiB via `LLAMA_ARG_CACHE_RAM` | Actual responses checked at M7a and full-context retuning. Version 0.10.1's 192-token mayor cap truncated 3/25 responses; exact-input 384-token screens passed. Version 0.10.2's default 8,192 MiB cache caused a global OOM kill, requiring a bounded backend and new full qualification. [Inference](inference.md), [setup](setup.md); live response validity is separate from good judgment |
| Cadence, expiry, queues and playback | Reference `boston-cpu-integrated-98r2l@0.10.3`: both roles cadence 120s/expiry 360s; concurrency 1, queue/holding 8, one outstanding per actor, queue timeout 120 wall seconds, request timeout 60, no retries, observations 2/memory 0; playback 1–2× | Complete 1×/1.5×/2× windows each supply 25/25 timely validations per actor, zero technical loss and accepted live decisions for both roles. The backend stays loaded across all three with no new OOM or runner replacement. [Capacity report](capacity-r1.md). The full 6× screen failed; full 7×/8× windows were not executed. Historical 0.10.1 output truncation and 0.10.2 OOM remain failed qualifications |
| Exports and retention | UTF-8 JSONL events plus JSON manifest/summary; durable hash-chained batches; all exact actor inputs retained on disk; live writer retains no prior event list and one commit marker; old snapshots retire at expiry | Full analysis includes separately labeled later outcomes and entity histories. Prompt omission explicitly loses exact-input reconstruction. [Audit](audit.md), [exports](exports.md); actual complaint-to-effect export and schema/reference checks |
| UI throughput and platform | Three.js observer; coalesced full snapshots at most 4Hz; two-second client-send timeout; software WebGL at declared 1280×800/DPR1 reference viewport | Fixed steady-window gates pass: median sampled FPS ≥30, p5 ≥15 and engine pace ≥90% of requested. At 1×/1.5×/2×, median FPS is 51.31/45.71/40.84 and achieved steady pace 0.9998×/1.4998×/1.8289×. Whole-run 2× pace is 1.7861×, below 90%; that gate is explicitly steady-window only. Brief FPS dips, all raw polls and per-view diagnostics are retained in the [capacity report](capacity-r1.md). Other hardware/viewports and long-run growth remain unqualified |

## Evidence interpretation

The independent normal-authority protest scenario starts at 70, uses the selected
2-point service-loss rule and default 30%/six-hour protest condition, and reaches
removal at simulated second 44,100 through complaints, awareness, physical travel
and attendance. Its five-rule-resident, zero-funds/zero-tax, 900-second fiscal
fixture deliberately makes prolonged service failure observable without urgent
spending, a vote, seizure or runtime authority edits. It establishes causal
reachability, not the default city's expected political outcome.

The actual complaint-linked mayor policy case constrains a focused live prompt
to the policy action and a complaint-linked output grammar. Ollama chooses a
500,000-cent relief proposal; production validation, reserve/payment, enactment,
100 household receipts and a later measured beneficial evaluation follow. The
constraint is explicit functional evidence, separate from unrestricted sustained
model participation and from controlled recorded-valid-action companions.

All formulas, values and operational limits are resolved above or in the linked
component rule documents and complete JSON configuration. The final
[independent acceptance review](r1-acceptance.md) covers all 26 acceptance
scenarios and 19 additional plan subcases; the [capacity report](capacity-r1.md)
defines the measured reference envelope and its limits. Exact original replays
and controlled companions pass for all three measured speeds. Raw verification
artifacts are preserved in ignored `.tmp/`; no permanent package-wide harness was
created. [Implementation evidence](implementation.md) records defects found by
independent QA and their verified fixes.
