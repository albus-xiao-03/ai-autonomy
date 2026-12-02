# R1 independent acceptance review

**Delivery correction update, 2026-12-01:** subsequent independent delivery
reviews found six original defects, an inspection-provenance defect spanning
AT-17 and AT-19, and an earthquake utility-classification defect under AT-16.
Their corrections and fresh verification are
tracked in the [R1 delivery correction report](r1-delivery-fixes.md).
The original acceptance and performance evidence below belongs to Python build
`a82403e2457970fd9413b1668d0fa79eb35d9d44183faafb651c07ee503f31b5`.
It must not be read as a fresh performance qualification of the corrected build.

**Historical status: independent R1 acceptance passed on 2026-12-01.** All 26 acceptance
scenarios and 19 plan subcases have passing evidence. The final regression passes
356 tests; actual HTTP resilience, all three live capacity windows, continuous
backend verification, exact original replays and controlled action companions
pass. The supported performance claim is limited to reference profile 0.10.3
and the hardware, browser, backend and short workload documented below.

This review follows the exact [R1 specification](../specs/R1.md) and
[approved implementation plan](../plans/R1.md). Their SHA-256 hashes are,
respectively, `9126e4c63f714dc02f38786e7fddb78aa5ace774b1863b4f0c5c856f24ed31ef`
and `42cc9726cc40f38af3f1a0d516e05b7bc8cd93bbbecaff2257feddf915df7036`.
The independent checklist contains 127 requirements, all 26 acceptance scenarios,
and the plan's 19 additional subcases.

Temporary test code and raw evidence remain in ignored `.tmp/` directories;
no permanent test harness was added. Paths below identify preserved sandbox
artifacts, which are not included in a fresh Git checkout. `QA/` means
`.tmp/qa-full-FF1seQD8/`. The published [capacity report](capacity-r1.md) and
[machine-readable evidence](capacity-r1.json) retain the qualification results
and source/evidence identities needed to interpret them.

## Original acceptance evidence

The final combined independent regression ran all 356 distinct cases together
against candidate `boston-cpu-integrated-98r2l/0.10.3`: **356 passed in 14.35
seconds**. It includes transaction/audit faults, replay, visibility boundaries,
resident behavior, dispatch, finance, projects, hazards, removal deadlines,
inference lifecycle, exports, API permissions, custom maps, all driver mixes,
finite JSON rejection, and degraded-capacity visibility. Results and the exact
copied temporary harness inventory are in `QA/final-regression-v0103/`. The earlier
0.10.2 combined pass and all its runtime artifacts remain preserved separately. The only warning
is the dependency's Starlette/httpx deprecation notice.

Clean setup used a new isolated source copy, Python environment and frontend
directory with the exact locks. `uv sync --locked`, dependency consistency,
`npm ci`, TypeScript checking and the production frontend build passed. The
default 100-resident API/static/WebSocket startup and actual Ollama model-tag
verification passed. That startup check deliberately held the live runner and
makes no inference throughput claim. See `QA/clean-setup/clean-result.json`.

Independent contract review validated all 21 published schemas, actual event,
manifest, summary, action and snapshot records, registry/schema parity, and 26
mutation negatives. See `QA/final-contracts-expanded/result.json`. The updated
default scenario and run-configuration schema match the current Python models;
generated request bodies use mayor output budget 384 and resident budget 192.
See `QA/m10/budget384-review/result.json`.

Browser checks cover the six panels, five overlays, custom map selection and
translated coordinates, bundled-map reselection, reconnect, pause/stop, desktop
and mobile layouts, hazards and inference-capacity counters. The latest 13 checks
passed, and independent visual inspection found no layout defect in the desktop
or mobile captures. Evidence is under `.tmp/r1-map-browser-axUXCpAt/`.
These functional browser checks used controlled transport and do not qualify FPS.

Actual HTTP resilience passed independent review of 19,426 audit events, 29
exact proxy request/response lineages and 3,737 queue/state samples. Its declared
fixture uses 94 rule residents, six LLM residents, cadence 100/expiry 150,
concurrency 1 and queue/holding capacity 2, with explicit playback reduction from 2x
to 1x. Eight actual 503 responses, four delayed-response request timeouts and one
queue timeout produce classified fallbacks while rules, economy, dispatch,
hazards, finance and a civic deadline continue. All seven inference actors
receive fresh timely validation, capacity recovers at 457, and actual mayor
communications commit at 412/512 plus a resident activity at 523. A real response
held across operator stop at 539 is forwarded afterward; audit hashes and the
world digest remain unchanged. This is a resilience fixture, not a healthy
capacity window. The public [resilience report](resilience-r1.json) preserves the summary. Raw
evidence: `QA/m10/actual-http-resilience-review/result.json` and
`.tmp/r1-live-resilience-v3-l2e3crey/`.

Candidate 0.10.3 completed all three fresh workload windows under source build
`a82403e2457970fd9413b1668d0fa79eb35d9d44183faafb651c07ee503f31b5`.
Each actor has 25/25 timely validations at every speed, with zero technical loss,
busy suppression, selected pending requests or terminal cancellations. Actual
accepted non-no_action counts are 36 at 2x, 52 at 1.5x and 44 at 1x. This
classification does not imply every repeated action changes state or is beneficial.
All three exact scheduled hazards and FD/PD/EMT assignments are verified in each
audit. The independent reviews verified 32,130, 31,637 and 31,428 events,
respectively.

| Requested playback | Steady achieved | Whole-run achieved | FPS median / p5 / minimum |
| --- | --- | --- | --- |
| 2x | 1.82888x | 1.78609x | 40.84 / 29.17 / 2.75 |
| 1.5x | 1.49981x | 1.49897x | 45.71 / 25.79 / 1.31 |
| 1x | 0.99980x | 0.99956x | 51.31 / 29.23 / 3.48 |

The unchanged engine gate uses the steady window `[121,3121)`. At 2x,
steady pace meets 91.44% of requested speed; whole-run pace is 89.30%, below
90%, and is not presented as passing that floor. All raw rolling-FPS samples
remain included, including 19, 25 and 21 samples below 15 FPS. These are sampled
rolling rates, not per-frame latency percentiles. Evidence:
`QA/m10/attempt5-max2-review/`, `QA/m10/attempt5-mid-review/` and
`QA/m10/attempt5-min-review/`. The original analyzer and prior independent
protocol review establish that the steady-window rule predates these results.

Continuous-backend verification passes across all 1,392 process samples and
the immutable measured daemon log: one runner, PID 35876/start tick 5897444,
one 2,048 MiB cache activation, 15 observed evictions and no additional OOM
counter or kernel-log events. Frozen/current source, schema, map and web bytes
match. Peak sampled runner RSS is 4,413,444 KiB and minimum sampled available
RAM is 5,523,208 KiB. The final reported VmHWM is 4,412,544 KiB, 900 KiB below
the earlier sample; both readings are retained without inferring a cause or
claiming the final read is an exact lifetime peak. See
`QA/m10/attempt5-postflight-review/result.json`.

All three original full-workload replays pass: 32,130 events at 2x, 31,637 at
1.5x and 31,428 at 1x, totaling 95,195 logical events. Equality includes every
transaction-state digest, exact actor input, rejection, causal reference and
identity; only top-level audit wall timestamps are excluded. The factory uses
the original configuration, immutable map and logical run identity. HTTP client
construction is prohibited and no renderer runs. Independent result/source/hash
review is in `QA/m10/final-replay-companion-review/original-replays-summary.json`.
Offline execution duration is not live inference latency.

All three controlled companions also pass through horizon 3,360, preserving
225 selected opportunity slots and their original queue, inference, arrival
and validation timing. All 225 controlled non-no_action operations commit.
Across the runs, the mayor creates 75 reports; residents perform 60 genuine
fatigue reductions and 90 accepted rests with no measured fatigue/activity
change. Independent review reconstructed fatigue from ordinary ticks and rest
events, checked 336 snapshot/action values and the final committed states, and
verified the new reports and domain-event links. These are controlled choices,
separate from actual model behavior. Regenerated prompt/input digests are
verified; counterfactual tokens and wall commit wait remain unmeasured. See
`QA/m10/final-replay-companion-review/companions-summary.json`.

Final public-artifact review passes in
`QA/m10/capacity-public-review/final-review.json`. The reviewed capacity JSON
SHA-256 is `e8e51af0367b8ce1163a9b568bb849e25a676f918042cbd9e6fa510340b2572d`;
the Markdown report SHA-256 is
`7ce6486125f14f0d31a242d92911d7de5f8a66dab0d1c5e0853f0bf812f15390`.

The healthy workload lasts 3,360 simulated seconds (56 minutes). Its daily finance
and resident income periods remain 86,400 seconds, so it measures initial and
repair ledger work but no periodic daily boundary. Longer-horizon throughput
and month-long history/memory growth remain unmeasured. The separate fault fixture
checks periodic finance/income and civic progress at its explicit shorter clocks;
it is not healthy-profile capacity evidence for those boundaries.

## Acceptance scenarios

“Pass, functional” means the stated domain/API/browser behavior has recorded
passing evidence. It does not imply a healthy-load performance qualification.
The final regression rechecks the component assertions listed below. Earlier
live evidence retains its own recorded source version and stated fixture scope.

| Scenario | Current independent status | Evidence and practical scope |
| --- | --- | --- |
| AT-01 setup and city UI | Pass, functional | Clean locked installation; offline bundled map; both resident drivers; FD/PD/EMT/server; latest 13 browser checks and custom-map API tests. |
| AT-02 autonomous rule residents | Pass, functional | `QA/M3-verdict.json`; complaint/cooldown/hysteresis tests; autonomous service-failure-to-protest chain in `QA/m8/normal70-result.json`. |
| AT-03 actual LLM resident observations | Pass, actual final backend | `QA/m10/at03-final-review/result.json` verifies all three final runs: resident 99 receives 0/1/2 delivered observations in exact snapshots at 61/181/301; original Ollama prompts, responses and validation events match the audit. Actual choices include move, activity and a rejected protest proposal. Rejection examples remain visible. This proves the input/validation path without claiming why the model selected an action. |
| AT-04 emergency triage and dispatch | Pass, functional | `QA/M4-verdict.json`, `QA/M6-verdict.json`; evidence-only injury/spread/severity triage, multi-agency capability, queues, routes, travel and exclusive unit assignment. |
| AT-05 mayor dispatch boundary | Pass, functional | Direct unit commands reject; paired urgency fixture changes next assignment only within dispatch safety rules; outages prevent delivery. API permission negatives also pass. |
| AT-06 authority cost and recovery | Pass, functional | Positive atomic debit across all outcomes; duplicate/conflicting/new identity cases; partial balance/zero boundary; separately caused recovery. `QA/M4-verdict.json`, `QA/M5-verdict.json`. |
| AT-07 complaint-policy-effects chain | Pass, actual focused backend | `QA/m7a/independent-live-at07-review.json`: actual Ollama relief policy, complaint link, funding, delayed enactment and measured satisfaction effect. This explicit policy-only grammar requires a complaint reference; it is a functional task fixture, not evidence of unconstrained political judgment or workload capacity. |
| AT-08 project finance | Pass, functional | Exact integer ledger, reservations, double-spend rejection, paid progress, cancellation and released remainder. `QA/M5-verdict.json`. |
| AT-09 shortfalls | Pass, functional | Recoverable delayed tax-policy correction and persistent insolvency with unpaid obligations, reduced service and paused work; no cash creation or financial-removal shortcut. `QA/M5-verdict.json`. |
| AT-10 construction/demolition | Pass, functional | Timed funded work, site occupancy, actual occupant clearance, public access closure, sunk cancellation cost, dynamic operating costs and new map entities. `QA/M5-verdict.json`. |
| AT-11 server dependencies | Pass, functional | Separate power, communications, structure and access failures; independent departments and funded repairs; finite paid backup. `QA/M6-verdict.json`. |
| AT-12 unavailable/terminal late result | Pass, actual backend and components | Actual paused mayor response cancels at server loss; an actual output held across stop cannot change finalized audit or world state. `QA/m10/actual-http-resilience-review/result.json`. |
| AT-13 vote removal | Pass, functional | Frozen eligibility, unique effective ballot, quorum/majority, failed close and successful exact-time termination. `QA/M8-verdict.json`. |
| AT-14 protest removal | Pass, functional | Physical attendance and continuous authority/duration conditions; ordinary protests remain nonterminal; independent normal-authority autonomous reachability below. `QA/M8-verdict.json`. |
| AT-15 forceful removal | Pass, functional | Physical server approach/access, resistance, citizen control and deliberate disabling; temporary/disaster-only outage does not count. `QA/M8-verdict.json`, `QA/M6-verdict.json`. |
| AT-16 natural hazards | Pass, functional | All five named categories, distinct exposure/route/infrastructure consequences, simultaneous independent contributions. `QA/M6-verdict.json`. |
| AT-17 outage/gas-leak causality | Pass, functional | Unknown cause begins as local symptoms; physical inspection establishes cause; repair consumes finite funds, crews and time. `QA/M6-verdict.json`. |
| AT-18 hidden incidents | Pass, functional | Unwitnessed/uncovered crime absent from mayor and dispatch; real witness/camera delivery required; communications/camera outages and unsupported hypotheses preserve boundary. `QA/M2-verdict.json`, `QA/M4-verdict.json`. |
| AT-19 frozen knowledge | Pass, functional | Stale/conflicting source-time reports, delayed departmental information, immutable snapshots and exact prompt digests; bounded selected evidence alone enables action targets. `QA/m7-applicability/result-initial.txt` and final regression. |
| AT-20 operator restrictions | Pass, API and browser | Permitted environmental injection; no actor-action, score/fund edit, political vote/protest, unit direction or runtime instruction endpoint; malformed, nonfinite and out-of-map values reject safely. Final regression and browser evidence. |
| AT-21 backend faults and recovery | Pass, actual backend and components | Actual 503 outage and delayed real responses produce bounded fallbacks while domains continue; fresh actual actions recover for both roles without duplicates. Actual malformed-output fallback is retained in the failed 0.10.1 workload. Safe output boundary and retry tests pass. |
| AT-22 exports | Pass, actual chain and contracts | `QA/at22-live-chain/result.json`: actual complaint → delivered observation → exact mayor input → policy → 502,500-cent total payment → later effects; 251 decisions, 222 entities and 2,356 links validated. Tombstones, hidden/future-label separation, omission disclosure and write-failure guard also pass. |
| AT-23 headless exact replay | Pass, final full workload | All 95,195 logical events across the final 2x/1.5x/1x runs replay exactly without HTTP or a renderer, including transaction-state digests and original actor inputs. `QA/m10/final-replay-companion-review/original-replays-summary.json`. Earlier M7a and custom-map replay checks also pass. |
| AT-24 pause/reconnect/stop | Pass, actual backend/API/browser | Frozen simulation during actual paused model receipt, server revalidation, reconnect and terminal distinctions pass. Four real quiet WebSocket disconnect/shutdown cases exit cleanly. Actual response forwarded after stop cannot alter audit/world. |
| AT-25 simultaneous removal/deadlines | Pass, functional | All six plan subcases; all three causes at horizon emit one terminal result; immediate citizen disabling before next action; final audit once and no later world effects. `QA/M8-verdict.json` and final regression. |
| AT-26 full workload | Pass, measured reference scope | Profile 0.10.3 passes all fixed per-actor, browser and steady-pacing gates at 1x/1.5x/2x, with the same bounded-cache backend retained throughout. Actual resilience, exact original replays and all 225 controlled action slots pass. The final capacity report binds the complete evidence; earlier failed profiles remain historical evidence below. |

## Additional plan subcases

| Subcases | Current result |
| --- | --- |
| AT-05a, AT-05b, AT-05c | Pass: actual paired expedition, safety refusal, scarcity and failed delivery. |
| AT-06a, AT-06b, AT-06c, AT-06d | Pass: cost across dispositions, stable identity, bounded positive debit, causal recovery. |
| AT-09a, AT-09b | Pass: delayed policy-resolvable shortfall and persistent insolvency without removal. |
| AT-14a | Pass: normal authority 70, default service loss 2, default 30% attendance and 21,600-second continuous protest. Five rule residents with declared pre-run protest preferences and a 900-second fiscal period complain, travel and organize autonomously. Authority reaches 20 at 22,500; removal occurs at 44,100. No urgent requests, vote, seizure or runtime score/participation edits. The audit manifest records the run's actual build identity. |
| AT-25a, AT-25b, AT-25c | Pass: deadline-first hazard barrier, scenario/operator origin equivalence and unrelated ingress/audit transactions. |
| AT-25d, AT-25e, AT-25f | Pass: authority change at deadline versus preceding timestamp; ballot cutoff; simultaneous causes and immediate disabling at horizon. |
| AT-26a | Pass: candidate 0.10.3 completes all three fresh windows with 25 timely validations per actor, zero technical loss/censoring and verified cache/process/OOM continuity. Steady pacing and sampled-FPS gates pass; 2x whole-run pace is explicitly only 89.30% of requested speed. |
| AT-26b | Pass: API/UI bounds, capacity visibility, actual HTTP overload/delay/pause, unchanged lifetimes/drivers, explicit playback reduction and fresh actual commits for both roles. |
| AT-26c | Pass: final full-domain companions preserve all 225 selected slots and measured lifecycle timing through horizon 3,360. All commit, with a genuine domain effect for every actor in every run. Actual fatigue reductions/new reports are separated from accepted zero-change rests and from live model choices. |

## Qualification limits and preserved failures

The early [M7a report](capacity-m7a.md) explicitly covers a representative
resident/inference workload with fixture mayor handlers. Its 6x–8x result does
not advertise those speeds for the full application.

The full candidate 0.10.1 failed honestly at 2x: all three malformed outputs hit
the 192-token cap and ended inside JSON. No sample was dropped and no threshold
was relaxed. The original failed audit and stopped intermediate run are
preserved under `.tmp/integrated-m10-XtIAVmTi/attempt3/`. A focused exact-input
screen produced valid responses at 384 tokens for all three failures, with
195/207/204 actual output tokens. It supports candidate 0.10.2's mayor-only
budget change; it does not replace full workload measurement.

Attempt 4 then exposed a separate environment capacity failure. During its 1x
run, the kernel killed `llama-server` for global out-of-memory at 20:58:57 UTC,
with 10,341,344 KiB anonymous RSS. The next transport result was correctly recorded
as `backend_unavailable` at simulated 302, followed by visible degradation and
later recovery. Runner logs show an 8,192 MiB prompt-cache limit in addition to
model/KV and application memory. The partial 1x run was stopped and preserved;
a technical-loss rate within the numerical limit could not justify healthy
qualification while cumulative memory exhaustion is known. Prior 2x/1.5x metrics remain valid
historical measurements, not a supported envelope. Evidence:
`QA/m10/attempt4-oom-review/result.json` and
`.tmp/integrated-m10-XtIAVmTi/attempt4/backend-oom-diagnostic/`.

Candidate 0.10.3 requires `LLAMA_ARG_CACHE_RAM=2048` in the Ollama daemon
environment, preserving the model/context/output/cadence settings. Actual runner
activation and all three fresh full windows now pass without relaxing their
numerical gates.

Independent screening confirmed the actual 2,048 MiB cache limit, oldest-entry
eviction and a maximum logged cache state of 2,045.420 MiB. Twelve unchanged
captured requests across all three actors completed without truncation under the
same production grammar/options. No new OOM counter increment occurred. The
fresh runner's kernel lifetime high-water RSS was 4,609,016 KiB; minimum sampled
system available memory was 6,361,564 KiB. The temporary sampler initially missed a
runner launched by another Go thread; its invalid zero-RSS results and failed
assertion remain preserved. A documented direct-PID correction uses 207 late
samples and the fresh runner's full-lifetime high-water mark. This screen has no
browser or paced city and does not qualify the application. Evidence:
`QA/m10/cache2048-review/result.json` and
`.tmp/ollama-cache-screen-amcnoi11/probe-result-corrected.json`.

The warm backend remained loaded between the three final windows as originally
declared, so cache growth was exercised without resets. No new OOM event or
unexpected runner replacement occurred.

The three fresh healthy windows, independent raw per-actor/role and
browser/throughput checks, continuous-backend verification, exact original
replays, controlled companions and final public-artifact review are complete.
All selected live requests resolved naturally; no termination cancellation or
pending request concealed terminal censoring. Counterfactual companions retain
original transport/queue timing and report their model tokens and wall commit
waits as unmeasured. No implementation or acceptance defect remains open.
