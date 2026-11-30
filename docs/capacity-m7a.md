# M7a representative workload evidence

The representative live candidate passed the declared participation gates at
6x, 7x and 8x. This is early M7a evidence, not a supported full application
envelope. The subsequent full browser/domain screen was slower and required a
new candidate; its settings and qualification belong to the M10 report.

The companion JSON, [capacity-m7a-v072.json](capacity-m7a-v072.json), retains all
per-actor/per-role counts, explicit rate denominators, wall queue/inference/commit
distributions, simulated receipt/validation/commit ages, opportunity links,
settings, build/model identities and original artifact hashes. Raw audits and
temporary harnesses remain under `.tmp/m7a-inference-8o4DkXGE/`.

Exact original 6x, 7x and 8x event replay passed. At every measured speed, the
controlled effectful companion also passed for every actor using the original
measured lifecycle timing. The evidence JSON includes each completed result.

## Workload and selection

The first proposed 100-resident, 50-rule/50-LLM plus mayor screen at requested
10x, context 32768, output 256 and backend-selected CPU threads produced no
completed responses during its short 600-second simulated observation window.
One request timed out and 50 resident requests remained pending. It was an
unsupported, censored screen, not a sustained participation result. A separate
same-prompt experiment with four CPU threads/context 8192 measured 13.30 seconds
for a cold mayor request and 8.97 seconds for a resident; this justified explicit
CPU-thread and context tuning before sustained measurement.

Version `boston-cpu-candidate-98r2l/0.7.2` retained 100 residents and both drivers,
with 98 rule residents, two LLM residents and the LLM mayor. The rule cadence
changed explicitly from 60 to 300 simulated seconds. Both LLM roles used:

| Setting | Measured candidate |
| --- | --- |
| Model | `qwen3:0.6b`, Q4_K_M, backend-reported 751.63M parameters |
| Digest | `7df6b6e09427a769808717c0a93cadc4ae99ed4eb8bf5ca557c90846becea435` |
| Cadence / expiry | 120 / 360 simulated seconds |
| Context / output | 16384 / 192 tokens |
| Temperature / CPU threads | 0 / 4 |
| Concurrency / waiting queue / holding queue | 1 / 8 / 8 |
| Outstanding requests per actor / retries | 1 / 0 |
| Wall queue / whole-request timeout | 120 / 60 seconds |
| Selected observations / memories | 2 / 0 |
| Playback candidates | 6x, 7x, 8x |

Each run used M3 residents, real observations, actual local model calls and
durable full audit logging. The mayor received fiscal/service information and
six representative mayor action schemas. Their domain handlers were
fixtures: an accepted mayor action proves the shared scheduler/validation path,
not legal or useful real governance. Full emergency, hazard, policy/project and
browser workload was deliberately reserved for M7/M10.

The code and map were frozen before the first run. Engine build:
`9f409751e0211959082b19f54a0cf273454cc777b74c8e7edc9d20780b58c9b9`.
The environment was Linux 7.0.14 x86_64/glibc 2.41, Python 3.14 and Ollama
0.40.19, with 20 visible Xeon virtual CPUs, about 11.24 GiB RAM and no GPU.
A mid-final-run sample recorded engine high-water RSS 133,484 KiB and model
runner high-water RSS 5,291,132 KiB. These are sampled process high-water marks,
not an independent end-of-run system peak measurement. The backend confirmed
context 16384 and zero VRAM use.

## Windows, thresholds and results

The first full cadence `[1,121)` was declared warm-up. The healthy opportunity
window `[121,2521)` contained exactly 20 opportunities per actor. Normal load
continued through time 2640 so outcomes of the last selected opportunities could
complete. Warm-up requests that still occupied an actor at a later eligible
opportunity caused an honestly counted busy disposition. Whole-run reports are
retained alongside the selected window, and no pending selected request remains.

The applied provisional gates were: at least 20 eligible opportunities per actor;
at least 80% timely validation per actor/role; at most 10% technical-loss
opportunities; no gap above five cadences; p95 validation age at most 288 simulated
seconds; and p95 queue wait at most 22.5 wall seconds. These are the approved
plan's starting criteria applied to this measured candidate. They do not by
themselves qualify an unmeasured complete workload.

Every row below has zero overload rejection, technical loss, technical expiry
and accepted deliberate no-action. Rejected model judgments remain timely
responses reaching validation. Accepted mayor actions use the stated fixture
handlers. Wall times are seconds; response age is simulated seconds.

| Playback | Actor | Timely / eligible | Busy | Effectful accepted | Domain rejected | Queue p95 | Inference p95 | Validation age p95 | Max gap, cadences |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 6x | mayor 1 | 20/20 | 0 | 20 | 0 | 0.12 | 3.41 | 24 | 1.02 |
| 6x | resident 100 | 19/20 | 1 | 0 | 19 | 3.72 | 6.20 | 59 | 1.30 |
| 6x | resident 99 | 19/20 | 1 | 2 | 17 | 0.08 | 5.88 | 37 | 1.27 |
| 7x | mayor 1 | 20/20 | 0 | 20 | 0 | 0.13 | 3.62 | 29 | 1.02 |
| 7x | resident 100 | 19/20 | 1 | 0 | 19 | 3.89 | 6.37 | 74 | 1.37 |
| 7x | resident 99 | 19/20 | 1 | 4 | 15 | 1.84 | 5.90 | 54 | 1.32 |
| 8x | mayor 1 | 20/20 | 0 | 20 | 0 | 3.01 | 3.64 | 49 | 1.08 |
| 8x | resident 100 | 19/20 | 1 | 0 | 19 | 6.02 | 6.90 | 88 | 1.61 |
| 8x | resident 99 | 19/20 | 1 | 2 | 17 | 3.36 | 6.03 | 77 | 1.47 |

Role rates were 20/20 timely for the mayor and 38/40 for residents at every
speed. No actor was hidden by a role aggregate. Measured wall durations for
2640 simulated seconds were 440.23, 377.37 and 330.20 seconds. Finalized audits
contained 19,130, 19,132 and 19,131 events and approximately 32.27 MB each,
including their manifests and summaries.

## Replay, action paths and independent review

Exact replay reproduced all 19,130, 19,132 and 19,131 logical events at 6x, 7x and
8x respectively without HTTP. Each controlled companion replaced
model choices with valid resident rest and mayor communication proposals while
retaining the actual measured lifecycle timestamps and durations. It committed
20 effectful mayor actions and 19 for each resident slot at every speed, with the original
20-opportunity denominators and busy opportunities preserved. Its mayor effects
still use the declared M7a domain fixture. The absence of a live accepted action
for resident 100 is therefore not hidden or treated as model starvation.

Companion wall commit wait is explicitly unmeasured: subtracting an original
response's UTC timestamp from a later replay audit timestamp is invalid. The
original scratch summaries are preserved, and corrected companion summaries
set only that distribution to count zero/null. Their original wall queue and
inference samples, counterfactual simulation ages, exact replay results and
effectful counts remain intact. Live-run commit-wait distributions are unchanged.

Independent review recomputed the candidate gates from raw finalized audits,
verified model digests and decision-to-commit links, and confirmed the per-actor
results. Evidence is under `.tmp/qa-full-FF1seQD8/m7a/`, including
`independent-candidate-review.json`. Component QA also covers malformed output,
domain judgment, deliberate no-action, retry identity, overload denominators,
pause, stale server epochs, terminal callbacks, full HTTP timeout, immutable
snapshots and replay. These synthetic fault checks complement the actual calls;
they do not replace full M10 delay/recovery or browser-envelope qualification.
