# R1 independent delivery findings and corrections

December 1, 2026. This report records the original six delivery corrections and
the subsequent inspection-provenance and utility-classification corrections.
This work repairs R1; R1a remains terminated and no cache development was resumed.
The original reviews
and all unsuccessful reproductions remain preserved under ignored `.tmp/` paths.

The review examined commit `f13b5d41bcb57c2f89243bf5aee49d2e5713f2c1` and placed
delivery on HOLD despite the earlier 356-test pass. Its complete inventory is
`.tmp/delivery-qa-Y4itpDZx/delivery-qa.json`. The additional camera-overlay
observation is included in this correction scope.

## Latest follow-up: earthquake utility classification (AT-16)

The latest independent delivery review examined commit
`c95aef10b64c8f6a32526fe5c9b22d7d230e21e1`, source build
`d26bdc126ecd1918a4d3494b8970b470fce64aecc3e136675937e4c684d4c717`.
It found that an earthquake damaging a communications utility created a
`power_outage` incident and electrical-loss observation even while all buildings
retained power. This violated the service-specific observation boundary as well
as AT-16. Evidence: `.tmp/remote-delivery-wkfmpU8A/delivery-qa.json` and
`.tmp/independent-systems-DSngKttj/{bundled_witness,earthquake_matrix}.json`.

Earthquake incidents now match each utility's actual fault. Communications
failures produce `communications_outage` and communications-loss symptoms;
initial reports omit incident type and privileged cause. Dispatch classifies
them as `suspected_communications`, sends the utility hazard response, checks the
matching physical source during inspection, and preserves the repair requirement
after containment. Funded repair retains its existing source-specific behavior.
Cameras require explicit visible symptoms for communications failures, while
nearby witnesses retain personal observations despite communication outages.
The operator's seven permitted hazard categories remain unchanged.

The original bundled-map resident-movement reproduction and the three-utility
matrix pass **4/4 cases**. Before correction, the two communications cases failed
and power/gas controls passed. The movement fixture uses a controlled inference
response, with no live model call. Evidence:
`.tmp/r1-utility-fix-cgrs0nu6/{before,after}.xml`.
The unchanged regression passes **356/356 cases in 14.03 seconds**, and all
**28 prior inspection checks pass in 54.13 seconds**. Python Ruff passes.
Evidence: `.tmp/r1-communications-regression-eiz5ktp9/`.

Independent QA found no remaining findings and passed **20/20 cases in 28.09
seconds**: seven native scenarios with exact replay and 13 camera, source and
settlement boundary checks. These cover all three utilities, both repair/arrival
orders, later overlapping faults, personal observations during communications
loss, camera modality, and suppression of obsolete scene confirmations. The
native baseline had five failures and two passes. Evidence:
`.tmp/r1-communications-independent-m6zhjess/review.json`.

The corrected Python source build is
`36089bd15737fd507871c3ad309f15980dec286293beb5359821ad1cc270153c`.
No actual Ollama calls, service configuration changes, browser changes or new
capacity measurements were needed. The delivery review's remote-GPU capacity
pass belongs to its reviewed build; that review did not run the exact published
CPU backend. Neither result is a new capacity qualification for this correction.
All new test harnesses remain ignored, and R1a remains terminated.

## Earlier follow-up: inspection provenance (AT-17, AT-19)

The next independent review examined commit
`cbd5314b1308eb1d8d50d4152642e2f1bdf45b68`, source build
`b6da867d71d10c37ac78ae41fb0cde11650170227211c1aeecc782f4492206c4`,
and found one additional defect spanning AT-17 and AT-19. Repair bookkeeping
remained correct, but a responder arriving after repair copied historical
symptoms into a new confirmed inspection. In both gas and power reproductions,
repair completed at time 30 and the responder falsely confirmed the old symptom
at time 106, delivering it at 107. Evidence:
`.tmp/independent-delivery-96Qo9IUr/delivery-qa.json` and
`.tmp/independent-systems-I91IX7b2/onscene_world.json`.

On-scene inspection now excludes settled or removed incidents. For source-bound
utility incidents, it also checks the incident's own matching physical fault on
a live target. Another source's failure cannot confirm a repaired incident, and
hazard expiry alone does not conceal a persistent fault. The correction suppresses
unsupported symptom confirmations; it does not assert that the whole site is
clear. Earlier observations retain their original content, confidence and
observed time, including those delivered after repair.

Both original native reproductions failed before this correction and pass
afterward, including delayed historical evidence and exact replay:
`.tmp/r1-inspection-fix-8pzyplri/{before,after}.xml`.
The existing regression again passes **356/356 cases in 14.48 seconds**, with
unchanged assertions, redirected temporary output and actual IP connections
blocked. Python Ruff also passes. Evidence:
`.tmp/r1-inspection-regression-ie4y03om/`.

Independent QA found no remaining defect and passed **28 checks in 54.27 seconds**:
eight native gas/power scenarios, each with exact replay, plus 20 controlled
scene and fault-source boundary cases. These cover persistent faults after hazard
expiry, overlapping sources, delayed historical observations, settled nonutility
incidents, and missing or removed targets. The native baseline had four failures
and four passes. Evidence: `.tmp/r1-inspection-independent-6qj8hpbt/review.json`.

That correction's Python source build was
`d26bdc126ecd1918a4d3494b8970b470fce64aecc3e136675937e4c684d4c717`.
No browser code changed, no real Ollama calls or service configuration were
needed, and no sustained capacity windows were rerun for this correction. The
follow-up review's capacity verdict belongs to its reviewed build, not this one.
All new harnesses remain temporary and ignored; requirements, plans and R1a
termination records remain unchanged.

## Original six finding dispositions

| Finding | Correction | Verification |
| --- | --- | --- |
| AT-06: positive `1e-16` urgency costs left authority at 70 | Compute the exact target from represented values, round the remaining score downward to a representable binary64 value, and record the actual committed debit. Default integer charges and request idempotency are preserved. | Tiny/subnormal and partial balances, failed delivery, duplicate/new requests, exact replay and independent rational-arithmetic checks pass. |
| AT-10: demolition left a commercial visitor inside the removed building | Clear every resident physically inside the footprint as well as accounting for registered households. Visitors keep their home/housing status. Reassess arrivals/departures and reserve the actual clearance cost before work; pause if additional clearance is unfunded. | Original independent reproduction, arrivals/departures, unrelated same-node bystanders, funding/cancellation, public closure and exact replay pass. |
| AT-17: late FD completion reopened a physically repaired incident | Ignore settled incidents during response effects and resolution. Determine repair need from the incident's own physical fault source; funded repair clears that source's repair flag. | Both completion orders, default timings, gas/power failures, overlapping later sources and exact replay pass. |
| OPS-01 / AT-20: browser silently rounded valid uint64 seeds | Preserve seed integer lexemes through configuration parsing, use BigInt for unsafe JavaScript integers and serialize them as exact JSON integers. Validate form values before submission; unsupported browsers fail explicitly instead of rounding. | `9007199254740993` and `18446744073709551615` remain exact through setup, advanced configuration, POST, backend acceptance and reopening; invalid values reject before POST. |
| AT-21: HTTP 200 array/null-message envelopes stopped the city | Validate envelope/message types before field access, completion, content and token-count types; reject duplicate/nonfinite/invalid-Unicode/deep JSON through bounded malformed-output retry/fallback. | Both roles, no-retry/retry/recovery, continued city execution, complete durable runs and exact replay pass. |
| UI-05: camera overlay showed failed cameras as active coverage | During a run, derive coverage from available, nonremoved camera entities. Before a run, label static coverage as a nominal map preview. | Healthy, native hurricane outage, controlled mixed/removed, restored and absent-camera displays pass. |

Authority remains a bounded floating-point score. Rounding may debit less than
one additional floating-point spacing to guarantee an actual positive change;
the exact audit strings describe that actual change. This is a numerical
correction, not a score-format or configuration-schema migration.

## First correction's verification evidence

The first correction's Python source build was
`b6da867d71d10c37ac78ae41fb0cde11650170227211c1aeecc782f4492206c4`.
The complete existing regression passed **356/356 cases in 14.38 seconds** on
that build, with assertions unchanged and actual network connections blocked.
Evidence: `.tmp/r1-delivery-regression-v2-etlqu68y/`. The first copied run had
355 passes and one missing temporary output-directory failure; the corrected
copy creates that directory without changing the test assertion. Both are kept.

Additional targeted checks passed:

- 28 malformed-envelope, bounded retry, recovery and replay cases:
  `.tmp/r1-delivery-fixes-z3jvz_sg/envelope-final.xml`.
- 19 authority/repair integration cases and four additional authority replay
  cases: `.tmp/r1-delivery-dispatch-fix-6j6w74en/`. Before correction, the
  corresponding 19-case suite had 16 failures and three passes.
- 13 demolition clearance cases: `.tmp/r1-delivery-projects-oe7k5W9s/`.
  Before correction, ten failed and three passed. The original delivery
  reproduction also passes in
  `.tmp/r1-delivery-fixes-z3jvz_sg/visitor-after.json`.
- Independent dispatch/infrastructure review and 25 native urgency submissions
  checked with exact rational arithmetic:
  `.tmp/r1-delivery-dispatch-independent-_y08s61f/`.
- Independent inference review and four supplementary malformed-envelope/replay
  cases: `.tmp/r1-delivery-dispatch-fix-6j6w74en/envelope.xml`.
- A separate final independent delivery review found no remaining defects and
  passed 81 additional cases: 80 authority boundaries checked with exact rational
  arithmetic and a departing visitor/new journey/stale callback case. It also
  checked 106 exact seed round trips, six invalid forms and explicit rejection
  when exact JSON serialization is unavailable:
  `.tmp/r1-delivery-independent-3mg_zhuf/review.json`.

Four public headless CLI runs exercised a real loopback HTTP fault server:
array responses, null messages, excessive model-JSON nesting, and malformed
responses followed by recovery. All reached their six-second simulated horizon
with complete audits; both roles received the expected fallback or accepted
response. All four then replayed exactly without inference. The fixture handled
26 HTTP generation requests, not actual model calls. Evidence:
`.tmp/r1-delivery-cli-v2-vq20bexw/`. The first fixture attempt encountered an
audit commit marker in an event-only predicate; its successful application run
and fixture failure are retained separately.

Chromium 156.0.8078.114 checks cover exact seed entry/round trips, pre-submission
validation, camera coverage, all six panels, mobile overflow and page errors.
The browser uses controlled inference responses. Hurricane camera loss is a
native simulation effect; mixed/restored/absent cameras are explicitly
controlled presentation fixtures and do not claim physical repair evidence.
The final browser evidence and owned-process closeout are in
`.tmp/r1-delivery-web-final-5njtdp_p/`. Both large seeds also match the finalized
native manifest configuration. Generic state responses retain ordinary JSON
parsing, so unrelated observation fields named `seed` are not interpreted as
run configuration. Final browser source hashes are:

- `main.ts`: `4f2e2244f09a828382302b316a378d82e80bf11de1ee8fc8e417070c37ab9c6d`.
- `seed.ts`: `81e0df2d4e7381a75d7ac6a262d4d4e06fc4b792f63f86f5b851f19217b1669c`.

TypeScript checking, the production frontend build, Python Ruff and diff checks
pass. All test harnesses are temporary and ignored; no permanent suite was added.

## Acceptance and measurement limits

The first correction's results addressed the original six findings. They do not replace
the original full-workload capacity campaign. The three 3,360-second live
1×/1.5×/2× windows and their FPS, backend continuity and original replay results
remain tied to build
`a82403e2457970fd9413b1668d0fa79eb35d9d44183faafb651c07ee503f31b5`
and its recorded browser assets. Those windows were not rerun on this corrected
build; no new performance qualification is claimed. See the
[capacity report](capacity-r1.md) and [acceptance history](r1-acceptance.md).

No real Ollama inference or remote service configuration was needed for these
corrections. The R1 specification and approved implementation plan remain
unchanged. Old raw evidence, failures and R1a termination records are preserved.
