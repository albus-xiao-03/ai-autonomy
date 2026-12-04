# Copley performance and process-model decision

**Retain the production async owner and deep copy.** With identical recorded work, the pickle prototype improved unpaced throughput by 13.6% on the timeout source and 12.3% on the accepted-action source. It used 12.5% and 11.6% less owner CPU, respectively. The live baseline sustained 1.994× and the prototype 1.997× at a requested 2×. The offline measurements establish how much CPU the copy implementation costs. Two live runs with different model startup conditions leave its effect on participation unresolved.

**B8 passes on product `dbc9b844da57200e87ffa023f4d197ed7fc637d4`, simulator `6b1dbefb695ea3de290ce808d339756a5b371c89828487ae7fc670ec7d942a63`.** All 15 completed recordings matched production replay at simulated second 210. The real-service gate uses the corrected build’s matched requests and runner intervals. The prior build’s measurements are retained as historical evidence. [Approved B8 gate](../plans/R1-fix-b.md) · [Data and trace index](copley-performance.json)

## Workload and comparison

The shipped Boston Copley scenario supplied the map, role prompts and population of 98 rule residents, two model residents and the model mayor. The benchmark selected seed 1, a 210-second horizon and a two-slot CPU pool. One power outage began at second 36 at local (−310.85, −136.83), with a 25 m radius, severity 0.8 and 40-second duration. The witness radius was 120 m. The engine ran rule decisions, observations, dispatch, infrastructure repair, the normal API, a served Chromium browser and durable audit. [Shipped TOML](../scenarios/boston-run.toml) · [Exact benchmark TOML and asset hashes](copley-performance.json)

The host ran Debian 13 on Linux 7.0.14 x86-64 with 20 logical Intel Xeon CPUs and 11.24 GiB RAM. The owner used Python 3.14.10. Chromium 156.0.8078.114 rendered at 1280 × 800 with SwiftShader. For live generation, one Ollama 0.40.19 daemon on `127.0.0.1:11547` served one CPU llama.cpp runner and two 16,384-token slots. Both roles used `qwen3:0.6b` Q4_K_M, digest `7df6b6e09427a769808717c0a93cadc4ae99ed4eb8bf5ca557c90846becea435`, with eight threads, temperature zero and model seed 1. The output budgets were 384 tokens for the mayor and 192 for each resident. Each actor had a 120-second cadence, one outstanding request and a 60-second wall request timeout. Queue and response-holding capacities were eight each.

The comparison targets the cost observed in pilot runs. Both variants kept one owner process. Only WorldState copies in the prototype used an in-memory pickle protocol 5 round trip. Both passed retained-reference mutation, rejection rollback and a durable-write fault. Before final timing, the corrected build passed 19 primary and eight extended controlled cases. The private B6 providers had exited before the live measurements began. All backend submissions and runner starts observed during each real run matched B8 calls. Other non-model processes could use the host. [Controlled cases](../.tmp/R1-repro-controlled-Nk9YlY60/primary.log) · [Extended cases](../.tmp/R1-repro-controlled-Nk9YlY60/extended.log) · [Copy tests](../.tmp/B8-frozen-uz4UMJGu/copy-safety.log)

## Same-input evidence

The accepted-action source was the first qualifying real recording with an accepted mayor decision and a resident action. The second source held the transport open so the production scheduler reached its configured timeouts and horizon cancellation. That source preserved the same four input files and used real clock pacing, controls and browser delivery. Its attempts never reached a model. Each source was then supplied unmodified to six unpaced runs, with all hook outcomes, external decisions/results and original clock boundaries. Both implementations used the same engine build. Ordering within each source was async/pickle, pickle/async, async/pickle.

| Source | Full eligible / admitted / attempts / replies | Warm opportunities / attempts / dispositions | External inputs / hook outcomes | Full events / batches | Final state SHA-256 |
| --- | --- | --- | --- | --- | --- |
| Timeouts and cancellation | 6 / 3 / 3 / 0 | 4 / 1 / 2 | 17 / 3 | 1606 / 655 | `37c44fb87ebcf750a6e7f844cb3ec6a328571b27b20f0dc9f3e1a0ed852373df` |
| Accepted actions | 6 / 6 / 6 / 5 | 4 / 4 / 4 | 26 / 6 | 1669 / 673 | `b96eb561a5e334edee6b5cc2bcbff91de6b244e1b34d89913e382eb44488256a` |

The 12 paired recordings each equalled their source in original run ID, initialization commitment, byte hashes of the TOML, map and both prompts, all ordered logical events, external inputs, hook outcomes, terminal reason and final state digest. The logical hash omits only event-envelope wall timestamps. Each archive, including the three source runs, was independently opened by the uninstrumented matching-build public replay CLI. The fixed run ID allows direct equality within a source. The logical-event and state hashes distinguish sources. [Recording identities, batch counts and replay receipts](copley-performance.json)

## Repeated warm windows

Timing began after committing simulated second 30 and ended after committing second 190. Each window contains 160 completed steps. In each paired cell the first value is async and the second is pickle. Throughput uses summed work divided by summed wall time.

| Source | Pair | Warm events | Wall s | Owner CPU s | Sim s / wall s | Events / wall s | Owner peak MiB |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Timeouts and cancellation | 1 | 1231 | 10.88 / 9.84 | 10.61 / 9.47 | 14.71 / 16.27 | 113.15 / 125.14 | 123.99 / 129.43 |
| Timeouts and cancellation | 2 | 1231 | 10.95 / 9.13 | 10.67 / 9.02 | 14.61 / 17.52 | 112.41 / 134.83 | 123.70 / 126.78 |
| Timeouts and cancellation | 3 | 1231 | 10.16 / 9.20 | 10.07 / 8.93 | 15.74 / 17.39 | 121.11 / 133.80 | 127.37 / 129.39 |
| Accepted actions | 1 | 1287 | 10.85 / 9.70 | 10.62 / 9.40 | 14.74 / 16.50 | 118.59 / 132.74 | 125.65 / 128.89 |
| Accepted actions | 2 | 1287 | 11.17 / 10.12 | 10.91 / 9.77 | 14.33 / 15.80 | 115.27 / 127.11 | 127.95 / 127.65 |
| Accepted actions | 3 | 1287 | 10.96 / 9.54 | 10.73 / 9.34 | 14.60 / 16.78 | 117.40 / 134.97 | 128.64 / 130.17 |

| Three windows pooled | Copy | Sim s / wall s | Events / wall s | Owner CPU s | World copy CPU s (% owner) | World hash CPU s | Handler CPU s |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Timeouts and cancellation | async | 15.00 | 115.43 | 31.35 | 16.78 (53.5%) | 11.50 | 1.28 |
| Timeouts and cancellation | pickle | 17.04 | 131.11 | 27.42 | 12.13 (44.2%) | 11.61 | 0.93 |
| Accepted actions | async | 14.55 | 117.07 | 32.26 | 16.92 (52.4%) | 12.21 | 1.09 |
| Accepted actions | pickle | 16.35 | 131.52 | 28.51 | 12.42 (43.6%) | 12.36 | 0.92 |

Each latency cell below gives **n · p50 / p95 / p99 in milliseconds**, using nearest ranks. Small samples can have identical tails. The table pools three warm windows. Copy and hash cover WorldState copies and world digests. Registered domain handlers can include nested copy work. Audit serialization runs from persistence entry to the first stream write. Durable write includes that write, flush and fsync. Nested spans should be interpreted separately.

| Warm operation | Timeout async | Timeout pickle | Action async | Action pickle |
| --- | --- | --- | --- | --- |
| Clock step wall | 480 · 54.65 / 134.55 / 161.20 | 480 · 44.28 / 112.80 / 139.24 | 480 · 57.44 / 120.12 / 149.92 | 480 · 47.36 / 117.90 / 176.58 |
| World copy CPU | 4653 · 2.90 / 4.44 / 54.13 | 4653 · 2.10 / 3.44 / 7.28 | 4785 · 2.89 / 4.58 / 12.53 | 4785 · 2.06 / 3.60 / 6.97 |
| World hash CPU | 1509 · 7.57 / 10.58 / 13.70 | 1509 · 7.75 / 10.74 / 13.75 | 1557 · 7.79 / 11.28 / 16.94 | 1557 · 7.83 / 11.72 / 18.09 |
| Handler CPU | 993 · 0.025 / 3.47 / 5.46 | 993 · 0.030 / 3.02 / 3.69 | 1017 · 0.026 / 3.56 / 4.09 | 1017 · 0.031 / 2.94 / 3.77 |
| Audit serialization CPU | 1509 · 0.029 / 0.14 / 0.15 | 1509 · 0.029 / 0.14 / 0.16 | 1557 · 0.028 / 0.13 / 0.15 | 1557 · 0.028 / 0.13 / 0.15 |
| Durable write wall | 1509 · 0.41 / 1.11 / 2.40 | 1509 · 0.41 / 1.42 / 3.26 | 1557 · 0.44 / 1.12 / 2.23 | 1557 · 0.46 / 1.35 / 2.59 |
| Durable write CPU | 1509 · 0.17 / 0.27 / 0.34 | 1509 · 0.17 / 0.26 / 0.38 | 1557 · 0.17 / 0.27 / 0.35 | 1557 · 0.17 / 0.25 / 0.32 |
| Current API round trip | 83 · 162.43 / 246.17 / 277.14 | 74 · 161.91 / 249.27 / 317.72 | 81 · 190.44 / 293.90 / 427.39 | 77 · 162.21 / 303.78 / 331.59 |
| Commit to matching browser frame | 75 · 62.25 / 377.47 / 390.10 | 71 · 50.04 / 271.53 / 296.52 | 76 · 69.62 / 289.00 / 366.75 | 71 · 44.07 / 262.72 / 285.72 |

## Live work and operator timings

| Source | Warm wall s | Owner CPU s | Warm pace | Full eligible / admitted / attempts / replies | Accepted non-no_action / no_action | Busy / technical loss / expiry / cancellation | Full events |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Async, cold start | 80.26 | 25.23 | 1.994× | 6 / 6 / 6 / 5 | 2 / 3 | 0 / 0 / 0 / 1 | 1669 |
| Pickle, warm start | 80.13 | 22.22 | 1.997× | 6 / 6 / 6 / 6 | 3 / 3 | 0 / 0 / 0 / 0 | 1682 |
| Held transport | 80.12 | 19.84 | 1.997× | 6 / 3 / 3 / 0 | 0 / 0 | 3 / 2 / 0 / 1 | 1606 |

| Source | Actor | Eligible | Admitted | Attempts | Timely | Accepted action | No-action | Domain rejection | Fallback | Cancelled |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Async, cold start | mayor/1 | 2 | 2 | 2 | 2 | 0 | 2 | 0 | 0 | 0 |
| Async, cold start | resident/100 | 2 | 2 | 2 | 2 | 1 | 1 | 0 | 0 | 0 |
| Async, cold start | resident/99 | 2 | 2 | 2 | 1 | 1 | 0 | 0 | 0 | 1 |
| Pickle, warm start | mayor/1 | 2 | 2 | 2 | 2 | 0 | 2 | 0 | 0 | 0 |
| Pickle, warm start | resident/100 | 2 | 2 | 2 | 2 | 1 | 1 | 0 | 0 | 0 |
| Pickle, warm start | resident/99 | 2 | 2 | 2 | 2 | 2 | 0 | 0 | 0 | 0 |
| Held transport | mayor/1 | 2 | 1 | 1 | 0 | 0 | 0 | 0 | 1 | 0 |
| Held transport | resident/100 | 2 | 1 | 1 | 0 | 0 | 0 | 0 | 1 | 0 |
| Held transport | resident/99 | 2 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 1 |

Both real runs used the same immutable input bytes. Their ingress timings and outcomes could differ. All eligible opportunities remain in each denominator, including busy actors and losses. Held attempts are scheduler observations and contribute zero actual Ollama requests.

| Measurement | Async, cold start | Pickle, warm start |
| --- | --- | --- |
| Current API, warm | 313 · 13.53 / 186.74 / 232.86 | 317 · 11.64 / 152.80 / 287.09 |
| Playback HTTP acknowledgement, warm | 8 · 42.53 / 58.54 / 58.54 | 8 · 34.82 / 53.37 / 53.37 |
| Owner control, warm | 8 · 31.41 / 45.10 / 45.10 | 8 · 25.17 / 40.21 / 40.21 |
| Commit to matching browser frame, warm | 164 · 160.20 / 356.92 / 472.92 | 163 · 181.49 / 380.31 / 668.82 |
| Browser receipt to frame, warm | 164 · 45.10 / 201.40 / 237.90 | 163 · 54.10 / 283.00 / 526.80 |
| Admission commit to queued commit | 6 · 84.68 / 128.10 / 128.10 | 6 · 60.74 / 183.31 / 183.31 |
| Queued commit to client send | 6 · 62.60 / 2,601.42 / 2,601.42 | 6 · 38.37 / 50.66 / 50.66 |
| Backend RPC to slot dispatch | 6 · 732.22 / 3,762.94 / 3,762.94 | 6 · 634.70 / 2,314.01 / 2,314.01 |
| Slot dispatch to prompt start | 6 · 0.000 / 11,387.15 / 11,387.15 | 6 · 201.63 / 14,692.84 / 14,692.84 |
| Processing start to slot release | 6 · 23,047.98 / 39,651.75 / 39,651.75 | 6 · 9,346.64 / 28,341.49 / 28,341.49 |
| HTTP lifetime including cancellation | 6 · 32,077.75 / 55,740.62 / 55,740.62 | 6 · 11,755.16 / 29,619.44 / 29,619.44 |
| Ollama completed request | 5 · 32,359.59 / 55,716.63 / 55,716.63 | 6 · 11,746.66 / 29,504.23 / 29,504.23 |
| Ollama prefill | 5 · 15,243.72 / 17,996.70 / 17,996.70 | 6 · 5,210.31 / 17,079.25 / 17,079.25 |
| Ollama decode | 5 · 14,723.91 / 24,176.83 / 24,176.83 | 6 · 4,296.05 / 11,264.00 / 11,264.00 |
| Reply return to owner ingest | 5 · 1.27 / 133.03 / 133.03 | 6 · 0.29 / 23.04 / 23.04 |
| Reply ingest to disposition commit | 5 · 329.19 / 543.88 / 543.88 | 6 · 407.22 / 501.85 / 501.85 |
| Transport error to owner ingest | 0 · — | 0 · — |
| Error ingest to disposition commit | 0 · — | 0 · — |

Service phases include the entire run. GET includes receiving and parsing JSON. The operator probe posted 2× playback while the simulation ran. Browser lag is measured to the first animation-frame callback that shows the committed event sequence. It includes transport, subscription backlog and main-thread scheduling. Counts of coalesced or unmatched frames are in the data.

| Peak warm RSS MiB / sampled full-run CPU s | Owner | Browser tree | Ollama | llama.cpp |
| --- | --- | --- | --- | --- |
| Async, cold start | 111.4 / 36.5 | 1,278.4 / 564.7 | 25.2 / 0.3 | 6,084.5 / 674.2 |
| Pickle, warm start | 112.4 / 31.3 | 1,283.7 / 477.0 | 25.7 / 0.1 | 6,254.8 / 468.5 |

RSS sampling was approximately every 250 ms. Browser RSS sums the processes sampled together and includes shared mappings. CPU seconds come from each PID’s first and last observed ticks. The warm owner timer and full-run sampled process CPU cover different intervals. [Per-process peaks, sample counts and phase distributions](copley-performance.json)

## Real runner overlap and model loading

| Run | B8 sends / all backend submissions / all task starts | Concurrent HTTP s | Concurrent slot processing s | Estimated concurrent decode s | Peak active slots |
| --- | --- | --- | --- | --- | --- |
| Async, cold start | 6 / 6 / 6 | 95.40 | 64.50 | 9.01 | 2 |
| Pickle, warm start | 6 / 6 / 6 | 40.47 | 17.27 | 2.62 | 2 |

In the pickle, warm start run, completed role requests 1 and 2 ran on slots 0 and 1, tasks 220 and 219. Their HTTP calls overlapped for 10.871 s. The processing intervals overlapped for at least 2.691 s within the observed logging brackets. The runner’s decode timings yield 1.513 s of estimated shared decode time after accounting for the poll brackets.

For each call the trace joins the recorded wire hash, formatted UTF-8 prompt byte length and exact prompt token count from the loaded tokenizer to a unique slot/task during its HTTP lifetime. Each completed reply additionally matches output-token count, eval duration and audited assistant text. The service clock is sampled on the owner host. A slot interval runs from the logged prompt start to release. Decode intervals extend backwards from the logged eval timing report by the runner’s measured decode duration. These are elapsed intervals in a shared batch scheduler. A task can finish decoding on the server even when the owner has cancelled its request. The qualifying pair above has two committed responses. Raw lines, request/reply hashes and polling brackets are indexed individually. [Runner correlations](copley-performance.json) · [async independent replay and slot verification](../.tmp/B7-dbc9-async-hyJ5ASGz/verified.json) · [pickle independent replay and slot verification](../.tmp/B7-dbc9-pickle-JSnabf8f/verified.json)

| Real role source | Model state at send | Provider load ms | Provider total ms | Prompt eval ms | Decode ms |
| --- | --- | --- | --- | --- | --- |
| Async, cold start | cold | 2 · 10,945.56 / 10,945.94 / 10,945.94 | 2 · 32,359.59 / 55,716.63 / 55,716.63 | 2 · 6,681.47 / 15,473.33 / 15,473.33 | 2 · 14,723.91 / 24,176.83 / 24,176.83 |
| Async, cold start | warm | 3 · 2.62 / 10.65 / 10.65 | 3 · 32,042.58 / 39,755.95 / 39,755.95 | 3 · 15,243.72 / 17,996.70 / 17,996.70 | 3 · 8,794.73 / 16,483.71 / 16,483.71 |
| Pickle, warm start | warm | 6 · 1.65 / 4.47 / 4.47 | 6 · 11,746.66 / 29,504.23 / 29,504.23 | 6 · 5,210.31 / 17,079.25 / 17,079.25 | 6 · 4,296.05 / 11,264.00 / 11,264.00 |

Immediately before the first final-build chat, the verified catalog contained the selected digest and `/api/ps` returned an empty loaded-model list. The first roles triggered a real two-slot, 16K-context runner load. Ollama logged 10.84 s from runner startup to readiness. The cold row counts completed roles sent before that ready observation. Later calls used the loaded runner. The separate three-sample daemon readiness probe on this deployment measured process spawn to catalog response, with median 185.29 ms and p95/p99 331.70 ms. The earlier probe and the historical one-slot compact cold mayor trace are kept with their configuration and dates. [Startup measurements and model catalog](copley-performance.json)

## Previous build and scope

The preceding build `3d63ff3b0880d45a1a2425749d5ece5cd32c7379` had its own 15 matched recordings. Its first async run produced two technical timeouts and one horizon cancellation from three admitted calls in six eligible opportunities. An unrelated task, 1231, was visible. Its 03:37 async confirmation shared the runner with B7 tasks 1642 and 1661. The confirmation and the earlier pickle run each had six replies in six opportunities. Foreign tasks are excluded from B8 correlations, and contention remains part of those historical latencies. The final qualification above uses fresh recordings from the corrected manifest diagnostic build. [Prior raw series](../.tmp/B8-frozen-gate-eH3hjJ0N/) · [Contested confirmation](../.tmp/B8-confirm-qgOnrMxC/) · [Retained prior results](copley-performance.json)

The published compact capacity profile used the same 98+2 population, CPU model and 1–2× playback, with a single slot and 3,360-simulated-second live runs. This Copley comparison covers 210 seconds per recording, one fixed outage and two slots. Long-horizon Copley participation and sustained perceptual performance remain unqualified. [Historical compact capacity](capacity-r1.md)

## Commands and original traces

The measurement utilities and per-attempt files reside in the preserved workspace. The JSON contains exact input TOML, asset and driver hashes, request-level measurements and source identities. The runner selects the variant outside the product tree and invokes public replay in a fresh, uninstrumented process for each recording. The example below assumes exclusive access to the configured model service. For the cold baseline, the release script verifies the selected digest, unloads the idle model if necessary and checks for an empty loaded-model list before starting the browser. [Exact driver](../.tmp/B8-final-driver-XO6FCGpV/) · [Full ordered invocation](../.tmp/B8-diagnostic-final-9hwQ0mcZ/qualify.sh) · [Cold start and release checks](../.tmp/B8-diagnostic-final-9hwQ0mcZ/run-after-release.sh)

```sh
driver=.tmp/B8-final-driver-XO6FCGpV
ref=dbc9b844da57200e87ffa023f4d197ed7fc637d4
build=$(sh "$driver/freeze.sh" "$ref")
baseline=$(sh "$driver/run.sh" "$build" async live "$build")
prototype=$(sh "$driver/run.sh" "$build" pickle live "$build")
held=$(B8_HELD_TRANSPORT=1 sh "$driver/run.sh" "$build" async live "$build")
accepted_run="$baseline"
for source_run in "$accepted_run" "$held"; do
    source="$source_run/recordings/fd701e14799b4da7beb51211c878b017"
    for pair in 1-async 1-pickle 2-pickle 2-async 3-async 3-pickle; do
        sh "$driver/run.sh" "$build" "${pair#*-}" paired "$source"
    done
done
```

**Async, cold start** · [original recording](../.tmp/b8w-HdQR4Scm/recordings/fd701e14799b4da7beb51211c878b017/) · [public replay](../.tmp/b8w-HdQR4Scm/public-replay.log) · [browser trace](../.tmp/b8w-HdQR4Scm/browser.json) · [runner trace](../.tmp/b8w-HdQR4Scm/runner.json).

**Pickle, warm start** · [original recording](../.tmp/b8w-QUGNtnh5/recordings/fd701e14799b4da7beb51211c878b017/) · [public replay](../.tmp/b8w-QUGNtnh5/public-replay.log) · [browser trace](../.tmp/b8w-QUGNtnh5/browser.json) · [runner trace](../.tmp/b8w-QUGNtnh5/runner.json).

**Held transport** · [original recording](../.tmp/b8w-MHxfdnvX/recordings/fd701e14799b4da7beb51211c878b017/) · [public replay](../.tmp/b8w-MHxfdnvX/public-replay.log) · [browser trace](../.tmp/b8w-MHxfdnvX/browser.json).

The independently assembled acceptance bundle contains both original real recordings, the exact implementation, wire bodies, provider replies, service traces and request-to-task joins. Its SHA-256 is `fcc88956a2e5b89172700eb52d7c234b50ee0f3b68fbdf60b01eca507def8e8c`. Both full exports replayed on the matching build, and the independent reader verified both full and omitted exports. [Acceptance bundle](../.tmp/B7-dbc9-archive-e2zsCcyn/B7-dbc9b84-source-evidence.tar.gz) · [Bundle index](../.tmp/B7-dbc9-archive-e2zsCcyn/README.md)

The full B8 evidence archive contains all fifteen original recordings and per-process measurements, the exact driver, analysis scripts and input bytes. Its SHA-256 is `01a7f7fa183436b060a4fdcfc50562a5d11911d3e8d7b56c4840f4c9e0616856`. All fifteen archived event streams were read back and verified against their individual hashes. [All recordings and exact driver](../.tmp/B8-dbc9-recordings-8LK01UKj/B8-dbc9b84-recordings-and-driver.tar.gz)

All 12 paired recording paths, raw sample hashes and per-PID measurements are also listed in the data. [Machine-readable performance evidence](copley-performance.json)
