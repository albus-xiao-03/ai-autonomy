# R1 complete-workload capacity evidence

**Build scope after the December 1 delivery corrections:** these measurements
remain evidence for the original recorded source and web build. The
[delivery defect fixes](r1-delivery-fixes.md) change Python and browser code;
the three sustained live capacity windows have not been rerun for that build.
Functional regression, fault handling and replay checks do not establish a new
capacity qualification. Original raw results and hashes are preserved below.

The reference profile `boston-cpu-integrated-98r2l@0.10.3` passed the original live 1×, 1.5× and 2× workload windows and continuous-backend postflight. Independent review passed the live windows, backend continuity, exact original replays and controlled action companions. These results support the declared reference environment and fixed workload.

The complete machine-readable counts, per-actor/per-role distributions, configuration, hashes, accepted-decision links, cold-start outcomes and failed-attempt history are in [capacity-r1.json](capacity-r1.json). Temporary harnesses and raw logs remain ignored by Git.

## Fixed environment and workload

Measurements use Linux 7.0.14 x86_64, 20 logical Intel Xeon CPUs and 11.24 GiB RAM, with CPU-only Ollama 0.40.19 and `qwen3:0.6b` Q4_K_M. The model digest is `7df6b6e09427a769808717c0a93cadc4ae99ed4eb8bf5ca557c90846becea435`; the package is 522,653,767 bytes. The API's loaded-size estimate is distinct from measured process RSS. Chromium 156.0.8078.114 renders Three.js through SwiftShader at 1280 × 800, DPR 1.

The default city has 100 residents: 98 rule-driven and two live LLM residents, plus the live LLM mayor. Rule cadence is 300 simulated seconds. Each LLM actor uses a 120-second cadence, 360-second snapshot expiry, 16,384-token context, eight CPU threads, temperature zero and no retry. Output budgets are 384 tokens for the mayor and 192 for residents. There is one active inference, eight waiting slots, eight response-holding slots, and at most one outstanding request per actor; wall queue/request limits are 120/60 seconds. Inputs select two delivered observations and no memory entries.

The Ollama daemon must inherit `LLAMA_ARG_CACHE_RAM=2048`. This bounds the prompt cache to 2,048 MiB, not total process memory. Actual startup logs, parent/runner environments, process start identities and kernel counters verify the setting and continuity. There was one explicit model unload before the cold 2× run; the same measured runner remained loaded through 1.5× and 1×. No reset separates these runs. Each request sets the 16,384-token context, overriding the retained daemon fallback of 2,048; actual startup and loaded-model records verify the larger context.

All production domains, API, browser and durable logging are active. Scheduled hazards are a snowstorm at time 180 for 2,700 seconds, gas leak at 301 for 120 seconds, and earthquake at 541 for 90 seconds. Exact onset, parameters, progression and end are verified from the audit; FD, PD and EMT each make assignments. The browser cycles every 300 simulated seconds through overview; dispatch/cameras; government/services and infrastructure; civic/exposure and reports; reports/all five overlays; and inspection.

## Measurement and acceptance

Each run reaches a 3,360-second horizon. The primary opportunity window is `[121,3121)`: 25 opportunities for each live actor, with the entire first cadence separately retained. All selected outcomes must resolve naturally before termination; no pending or termination-cancelled selected request can qualify. Busy opportunities and technical losses remain in the denominator.

Fixed participation gates are at least 20 eligible opportunities per actor, 80% timely validation, at most 10% technical loss, no gap over five cadences, p95 validation age at most 288 simulated seconds and p95 wall queue wait at most 90 seconds. A domain-invalid model choice is a timely response but not an accepted action. Deliberate no-action and technical fallback remain separate. Every role must also have actual accepted live decisions; controlled companions supplement action-path evidence without replacing live participation.

The predeclared rendering gates are median sampled FPS ≥30 and p5 ≥15. Engine pacing uses the predeclared steady-window floor of 90% of requested playback; whole-run achieved pace is published separately.

| Requested | Steady achieved | Whole-run achieved | Wall minutes | FPS median / p5 / minimum |
| --- | --- | --- | --- | --- |
| 1× | 0.9998× | 0.9996× | 56.02 | 51.31 / 29.23 / 3.48 |
| 1.5× | 1.4998× | 1.4990× | 37.36 | 45.71 / 25.79 / 1.31 |
| 2× | 1.8289× | 1.7861× | 31.35 | 40.84 / 29.17 / 2.75 |

At requested 2×, steady progress is 91.44% of requested speed, while whole-run progress is 89.30%. The latter is below 90%; startup/drain overhead is retained, and the steady-window gate is not a whole-run speed guarantee.

| Playback | Actor | Timely / eligible | Accepted non-no_action | Model no-action | Domain rejected | Technical loss | p95 queue wall s | p95 validation age sim s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1× | mayor/1 | 25 / 25 | 19 | 0 | 6 | 0 | 0.51 | 26.00 |
| 1× | resident/100 | 25 / 25 | 6 | 0 | 19 | 0 | 24.34 | 37.00 |
| 1× | resident/99 | 25 / 25 | 19 | 0 | 6 | 0 | 0.28 | 13.00 |
| 1.5× | mayor/1 | 25 / 25 | 21 | 0 | 4 | 0 | 0.52 | 39.00 |
| 1.5× | resident/100 | 25 / 25 | 15 | 0 | 10 | 0 | 23.86 | 57.00 |
| 1.5× | resident/99 | 25 / 25 | 16 | 0 | 9 | 0 | 0.34 | 23.00 |
| 2× | mayor/1 | 25 / 25 | 25 | 0 | 0 | 0 | 0.58 | 48.00 |
| 2× | resident/100 | 25 / 25 | 8 | 0 | 17 | 0 | 27.15 | 70.00 |
| 2× | resident/99 | 25 / 25 | 3 | 0 | 22 | 0 | 5.98 | 32.00 |

The accepted non-no_action column is the telemetry `accepted_effectful` classification. It does not assert that every repeated action changes state or is beneficial; a repeated rest can have zero fatigue delta. Controlled companion evidence separately proves actual nonzero fatigue/activity changes for each resident and new mayor reports.

The JSON preserves every count, denominator and distribution for each actor and role, along with accepted request/snapshot/decision/event links. Wall `commit_wait` is receipt-to-validation/disposition wait, including domain rejections; accepted-only simulated commit ages are separate. Cold startup is reported separately from steady results, including all first-cadence losses if present.

The first cadence is reported separately below. Only the first 2× run is cold; the later runs retain the model. All nine first-cadence responses were timely, with no technical loss. These samples are too few to represent a standalone latency distribution.

| Playback / startup | Role | Responses | Inference wall median / maximum s | Queue wall maximum s |
| --- | --- | --- | --- | --- |
| 2× / cold | mayor | 1 | 18.46 / 18.46 | 0.04 |
| 2× / cold | resident | 2 | 8.16 / 8.44 | 18.52 |
| 1.5× / warm | mayor | 1 | 13.39 / 13.39 | 0.03 |
| 1.5× / warm | resident | 2 | 7.72 / 7.79 | 13.43 |
| 1× / warm | mayor | 1 | 14.20 / 14.20 | 0.03 |
| 1× / warm | resident | 2 | 8.32 / 8.49 | 14.24 |

## Rendering, memory and storage limits

FPS values use every raw browser poll, including unchanged engine snapshots. They are approximately one-second rolling FPS samples, not per-frame latency percentiles. Per-view groups use the previously applied phase because the harness records before switching views; a rolling sample can span a transition. These groups are diagnostics, not additional gates.

| Playback | Applied view / overlays | FPS median | FPS p5 | FPS minimum |
| --- | --- | --- | --- | --- |
| 1× | overview/none | 52.99 | 31.94 | 3.67 |
| 1× | dispatch/cameras | 51.83 | 30.93 | 7.93 |
| 1× | government/services+infrastructure | 50.65 | 28.03 | 3.48 |
| 1× | civic/exposure+reports | 51.27 | 28.78 | 3.92 |
| 1× | reports/all5 | 49.63 | 26.40 | 11.62 |
| 1× | inspect/none | 52.42 | 30.38 | 27.54 |
| 1.5× | overview/none | 47.78 | 28.67 | 5.71 |
| 1.5× | dispatch/cameras | 46.78 | 26.77 | 3.14 |
| 1.5× | government/services+infrastructure | 42.91 | 23.97 | 3.75 |
| 1.5× | civic/exposure+reports | 46.33 | 24.74 | 1.31 |
| 1.5× | reports/all5 | 42.83 | 25.50 | 4.72 |
| 1.5× | inspect/none | 47.53 | 25.77 | 8.46 |
| 2× | overview/none | 41.21 | 32.99 | 29.79 |
| 2× | dispatch/cameras | 40.41 | 28.72 | 3.65 |
| 2× | government/services+infrastructure | 38.89 | 24.93 | 2.75 |
| 2× | civic/exposure+reports | 45.61 | 26.50 | 3.79 |
| 2× | reports/all5 | 38.52 | 30.50 | 11.93 |
| 2× | inspect/none | 40.57 | 33.89 | 32.42 |

| Playback | Polls below 30 / 15 FPS | Longest below-30 / below-15 poll span s | Largest poll gap s |
| --- | --- | --- | --- |
| 1× | 196 / 21 | 6.07 / 3.40 | 1.90 |
| 1.5× | 232 / 25 | 10.19 / 1.01 | 1.97 |
| 2× | 102 / 19 | 6.56 / 1.09 | 2.05 |

Low-FPS spans run from the first to last consecutive below-threshold poll. A single low sample has span zero, which does not imply zero degraded rendering. Individual frame-stall durations were not instrumented. All minima and low samples remain visible.

| Playback | Engine sampled RSS MiB | Model sampled RSS GiB | Browser summed sampled RSS GiB | Minimum available RAM GiB | Audit MiB |
| --- | --- | --- | --- | --- | --- |
| 1× | 200.5 | 4.21 | 1.23 | 5.27 | 69.01 |
| 1.5× | 185.5 | 4.13 | 1.24 | 5.54 | 70.19 |
| 2× | 121.0 | 4.11 | 1.24 | 5.83 | 73.89 |

RSS is sampled every five seconds and can miss intervening peaks. Browser totals include shared pages. Engine high-water marks accumulate across the same API process; the final backend postflight separately captures the model runner’s reported `VmHWM`. The largest observed same-runner RSS/HWM sample is 4,413,444 KiB at simulated time 364 in the 1× run; the final reported `VmHWM` is 4,412,544 KiB, 900 KiB lower. Both readings are retained, without inferring a cause or claiming an exact peak between samples. Physical response-holding queue peak was not instrumented; its configured bound is eight. Logical pending depth, including awaiting-validation responses, is reconstructed from audit admission to final disposition; the sampled active/waiting subset is labeled separately.

The 3,360-second healthy workload does not cross the default 86,400-second fiscal/income boundary. Initial reserves, repair costs and model-selected spending are active, but daily fiscal throughput and month-long state or log growth are unmeasured. Separate real-HTTP outage tests exercise shortened periodic finance/income intervals. The larger 1440 × 1000 software-rendering viewport was not qualified.

## Preserved failures and tuning

The first complete-application 6× diagnostic was overloaded and stopped after a WebSocket shutdown defect. Full-application 7× and 8× were not executed; earlier representative M7a results do not qualify this complete workload. A later partial 2× attempt was invalidated by missing custom-map selection and a malformed-wire API defect; both were fixed before measurement resumed.

Profile 0.10.1 failed its completed maximum run: three of 25 mayor responses exhausted the 192-token output cap, giving 12% technical loss against the fixed 10% limit. Exact failed inputs were screened at 384 and 512 tokens. All completed validly; 384 was the smallest adequate tested budget and retained context headroom. The immediately repeated 512-token trials benefited from prompt caching and are not a fair latency comparison. Remaining speed tests were stopped rather than selecting successful runs.

Profile 0.10.2 passed its individual 2× and 1.5× windows, then its retained backend suffered an actual global OOM during 1× with an 8,192 MiB prompt cache. The failure produced a real backend-unavailable fallback; automatic backend recovery occurred without intervention. The complete environment qualification was rejected and the partial run stopped. These passing windows remain historical evidence, not substitutes for the new profile's complete measurements.

Profile 0.10.3 keeps the same gameplay, model, prompts, output budgets, cadence and speeds, but requires the supported 2,048 MiB cache limit. A separate 12-context screen confirmed actual cache eviction and bounded memory before all three full workloads were rerun from a fresh cold start. The historical OOM-kill counter baseline is one. Across all three fresh runs, that counter remained one, no new kernel OOM appeared, and the measured runner kept the same PID and start identity. The immutable measured backend log records 15 cache evictions and a maximum logged cache-state size of 1,833.976 MiB; these are cache observations, separate from process RSS. See [backend-memory-r1.json](backend-memory-r1.json) for the preceding failure and cache-screen provenance.

## Exact replay and controlled action paths

All three originals replayed through horizon 3,360 with exact equality across 95,195 logical events. Only the audit record’s top-level UTC wall time is excluded; state digests, finances, scores, actor inputs, causal references and terminal outcomes remain in the comparison. No HTTP client or renderer is instantiated. These offline execution durations are validation costs, not live latency or headless capacity benchmarks.

The controlled companions also finish at 3,360 and preserve all 225 selected opportunity slots and recorded arrival positions. The selected window remains `[121,3121)`; telemetry’s accounting cutoff is 3,121, with outcomes observed through 3,360. Every controlled operation was accepted. The table separates genuinely changed domain state from accepted zero-change rests. Independent review passed all three companions, including their complete audits, preserved timing, regenerated input digests, actual domain changes and final states.

| Playback | Actor | Accepted operations | New reports | Fatigue reductions | Accepted zero-change operations |
| --- | --- | --- | --- | --- | --- |
| 1× | mayor/1 | 25 | 25 | 0 | 0 |
| 1× | resident/100 | 25 | 0 | 10 | 15 |
| 1× | resident/99 | 25 | 0 | 10 | 15 |
| 1.5× | mayor/1 | 25 | 25 | 0 | 0 |
| 1.5× | resident/100 | 25 | 0 | 10 | 15 |
| 1.5× | resident/99 | 25 | 0 | 10 | 15 |
| 2× | mayor/1 | 25 | 25 | 0 | 0 |
| 2× | resident/100 | 25 | 0 | 10 | 15 |
| 2× | resident/99 | 25 | 0 | 10 | 15 |

Across the three companions, the mayor creates 75 reports, residents perform 60 genuine fatigue reductions, and 90 resident rests are accepted without a measured fatigue/activity change. These are controlled counterfactual choices, not actual model choices. Every actor has a nonzero domain effect, and every accepted operation has its production domain-event links. Own regenerated snapshots/prompts and immutable source lineage are retained. Companion wall commit wait and counterfactual token counts are unmeasured; original queue/inference durations remain explicitly historical measurements.

## Reproduction and evidence

The measured Python build is `a82403e2457970fd9413b1668d0fa79eb35d9d44183faafb651c07ee503f31b5`; the frozen web bundle is `index-WBZgLEFD.js`. Source and web hashes, original audits, browser records and independent review identities are retained in the JSON. Their temporary workspace root is `.tmp/integrated-m10-XtIAVmTi/`, with completed originals under `attempt5/`.

Use the pinned [setup instructions](setup.md) and exact JSON configuration accompanying this report. Profile versions, map, source and web-build hashes are fixed in the evidence. The JSON configuration deliberately retains `qualification: "unqualified"`; configuration cannot certify itself. Reviewed measurements establish the external support claim.

The [R1 acceptance record](r1-acceptance.md) covers the complete requirement matrix. Original renderer-free replay, controlled effectful proposals for every live actor slot, and independent raw-evidence review complete this capacity evidence chain. Controlled companions regenerate their own frozen visible inputs and prompts while preserving historical measured lifecycle positions. Their wall commit latency is unmeasured; replay wall time is never subtracted from original live receipt time.

The machine-readable report also binds the independently reviewed actual-resident observation traces at all three speeds. They connect three distinct delivered-observation states to unmodified model inputs, returned choices and production validation. Initial simulated time 61 is cold/warm-up evidence, separate from the primary healthy opportunity denominator. This demonstrates information flow, not judgment quality.
