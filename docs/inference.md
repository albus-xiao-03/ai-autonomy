# Inference lifecycle and qualification

Live runs take both role prompts, both model declarations and every queue limit from the selected run manifest. The checker can inspect that revision offline or exercise each model before a run. [Run manifest](run-manifest.md)

## Check the role prompts

```sh
python -m ai_autonomy check-prompts --manifest scenarios/boston-run.toml
python -m ai_autonomy check-prompts --manifest scenarios/boston-run.toml --probe-models
```

The report gives each role's source file, instruction SHA-256, inspection findings, validation samples and behavioral coverage. Exit 0 means all requested checks passed. Exit 1 identifies a detected defect or an instruction requiring review. Exit 2 means a requested model probe could not run. A defect takes precedence over unavailable coverage. The offline command labels model behavior unverified.

The checker inspects English instructions for one JSON object, the three field names, offered actions, permitted targets, matching parameter schemas and an offered `no_action` with empty targets and parameters. Even after a complete instruction, “Return a JSON array”, “The final response must be a JSON array”, “Your entire reply must consist of plain prose” and “Your output must consist of two JSON objects” each produce a consistency failure. The report quotes the conflicting directive under the affected role.

“Do not return a JSON array” and “The final reply must never consist of prose” are compatible with the object requirement. The `targets` field can itself be an array. Permissive wording such as “Your reply may be an array”, a quoted example, or a question about a recognized output shape can require review. Missing obligations also require review. The static rules cover a limited English vocabulary.

The fixed compact-city fixture offers a resident a move between known buildings and a mayor a public communication. Both also receive an observation offering only `no_action`. The checker runs sample replies through the production parser, action registry and registered handlers on a fresh world copy for every trial. Cases include an unoffered move, a numeric destination ID, a move to B with only A declared, closed access to B, and a changed mayor server epoch. The target mismatch produces `undeclared_target`. The same move with B declared succeeds. Each live probe uses the original prompt and fixture observation with the manifest's endpoint, verified model, options, byte budget and wall timeout. It sends no output grammar. A pass covers those observations and responses.

## Exact instructions and model selection

The manifest's `[prompts]` entries are paths relative to the TOML. Both are required, including for a run with zero LLM residents. They may name the same file. Decoding preserves UTF-8 characters, CRLF, final spaces and the last newline. The system message contains that text alone. A separate user message contains the admitted observation or the R1b filter's selected JSON. A skipped opportunity allocates no request. Admission reserves the selected output tokens plus 512 tokens for framing and counts every UTF-8 message-content byte as one input token. Equality with the budget fits. Retries reuse the first attempt's UTF-8 request bytes including the grammar, model, options and both messages.

The active role's endpoint must advertise the selected name and complete SHA-256 digest at preflight. The optional `model_aliases` list permits specific reported names when the same endpoint unambiguously advertised the same digest for each of them. An inactive resident role is recorded as unprobed. The runtime checks the provider's top-level `model` before reading a reply as an actor decision. A different, absent or malformed identity yields `model_identity` and uses the configured retry/fallback policy. The recorded evidence identifies the startup catalog, requested endpoint, name, digest, provider-reported name or failure status, and attempt. The catalog attests to what the endpoint advertised at startup. Ollama's chat response supplies a name.

`scenario.inference.concurrency` is the global physical limit. Each named entry under `scenario.inference.endpoint_pools` has a positive `concurrency` and a list of HTTP(S) `origins`. Assign every role endpoint to exactly one pool. Put different DNS names for the same underlying service in the same pool. The resolver normalizes scheme, host and default port. Roles using different models at a shared origin compete for that pool's slots. Each admitted physical task occupies one global slot and one pool slot until retirement. Queued work retains its decision, order, deadline and actor reservation. A free pool can send another actor's request while an earlier request waits on a full pool. The owner alternates among runnable roles and ingests completions in observed order.

## R1 fix B service measurements

Two Copley runs exercised the 98 rule residents, two LLM residents and mayor profile with global and shared-endpoint limits of two and requested 2× playback. Each stopped after the first resident and mayor decisions. The CPU service ran Ollama 0.40.19, one runner with two slots, eight configured threads, and 16,384 tokens per slot. Both roles selected `qwen3:0.6b` with startup digest `7df6b6e09427a769808717c0a93cadc4ae99ed4eb8bf5ca557c90846becea435`. Both returned that name. Each run committed one resident move and one mayor no-action, acknowledged pause and resume at simulated second 2, and reproduced every logical event and final state digest in matching-build replay.

| Pinned Python build (prefix) | Client HTTP overlap | Observed runner processing overlap | Mayor / resident slot and task | Final simulated second | Audit events |
| --- | ---: | ---: | --- | ---: | ---: |
| `6982a22bdc51` | 12.636 s | 4.822 s | 1/573 and 0/557 | 27 | 241 |
| `215ff9f41c6c` | 1.654 s | 0.769 s | 0/643 and 1/644 | 6 | 104 |

The runner intervals span its logged new-prompt and slot-retirement events. A thread polled the debug log at a nominal 1 ms interval using the same monotonic clock as the HTTP spans. The driver joined each returned token count **and** provider evaluation duration to one runner timing record. Poll scheduling and log flush affect the interval estimates. The two pairs establish service execution overlap on this deployment. Service state and other requests varied between captures. The samples do not measure sustained throughput or establish a playback envelope.

The pinned manifest revision for both pairs was `2fb6b599322ca2a48c5c024e9f5fe573a3f9172d298a091143ba31dafaf9a5f5`. Wire bytes, raw responses, runner logs with timestamps, controls, build, manifest and the full audit are under `.tmp/B-copley-runner-6GZWEsdX/` and `.tmp/B-service-final-6EdPSlZo/`. Full and omission exports of the first recording each verified 11 decision rows, 427 entities and 515 links. The full copy replayed with HTTP disabled.

The unconstrained probe initially found Markdown and malformed targets. With the published prompt text one four-sample run passed all four. A later repeat passed three and caught a trailing Markdown fence after the mayor's otherwise valid object. Both artifacts retain the actual replies. The checker assigned exit 1 to the repeat. The runtime's grammar, identity checks and domain validation remain active for live decisions. Evidence is in `.tmp/B-checker-real-CSBVaNZS/report.json` and `.tmp/B-service-final-6EdPSlZo/checker.json`.

Controlled HTTP runs held the first request open, observed the second actor at global limit two, and required it to wait at global limit one or shared pool limit one. A mayor at another endpoint bypassed two residents contending for a pool slot. Cases covered alias origins, reversed completion, queue overload before hook evaluation, wall timeouts, retry byte equality, budget equality and one-byte excess, simulated expiry, stop with a late response, all four filter selections and matching replay. Additional cases changed the provider-reported name, removed it, used an invalid JSON type or an unverified alias, and supplied stale or ambiguous catalog entries. Model and parser failures produced zero accepted actions from the defective replies. See `.tmp/B-final-matrix-GFvZB3xT/`, `.tmp/B-extended-Vbab961d/` and `.tmp/B-checker-fixtures-uurzdaDU/`.

## Ownership and input contract

The engine creates a decision opportunity at every eligible actor cadence,
including opportunities blocked by a busy request or an overloaded queue. Rule
residents never enter this service. Mayor and LLM-resident role settings separately
identify endpoint, model/digest, generation/template version, cadence, expiry,
context/output budget and wall timeouts. Actor assignments remain fixed for the
run. A configured backend outage never changes an LLM actor into a rule actor.

Each admitted request owns one frozen actor snapshot, decision and logical request
identity. Snapshot creation defines simulated expiry; queueing, retrying and
starting HTTP never reset it. Model input is the exact recorded role instruction
and the selected user message. The default user message is the serialized permitted snapshot. The output grammar uses the original offered action schemas. Reports are untrusted
observation data. Model output is a closed JSON object with `action_type`,
`targets` and `parameters`; the engine supplies actor/decision/snapshot/request
identity and decision window from its own record. The model cannot grant itself
permissions or choose another actor's envelope.

The asynchronous Ollama adapter emits immutable transport messages into a bounded
holding queue. It does not receive mutable world state. An owner-thread pump
records these messages as ordered `inference_lifecycle` external inputs and
schedules possible decisions for a future phase 4. While paused, arrival
bookkeeping continues at the frozen simulation timestamp; no action or deadline
executes until resume. Transport callbacks after terminal completion produce only
process diagnostics and cannot append to the finalized run.

Deterministic opportunity handlers never read a wall clock into world state.
Actual wall admission, attempt start, arrival, timeout and retry timing comes
from recorded pump ingress. Replay consumes those recorded lifecycle messages
without live HTTP or newly generated wall timers. Only explicitly declared
inference wall telemetry is excluded from logical replay comparison; arbitrary
report-content fields are not erased by name.

## Bounded scheduling and dispositions

Admission uses explicit concurrency, queue/holding capacity and per-actor
outstanding limits. Fair selection reserves service for both roles and rotates
eligible residents; existing valid pending work is retained under overload.
Every non-admission links its opportunity to `busy` or `overload_rejected` rather
than dropping it from the denominator. In-world unavailability is separate from
technical losses. Queue waiting starts at adapter admission and ends at attempt
start; actual simulation age includes any preceding delay from snapshot creation.

Any busy suppression, queue rejection, technical fallback or expiry raises a
visible capacity warning and records `last_capacity_loss_at` and its cause.
Busy remains distinct from technical loss; a transient warning alone does not
declare a profile unqualified. Recovery requires a full maximum eligible-actor
cadence without a new loss and a timely validation for every currently eligible
actor from a snapshot created strictly after the latest loss timestamp. Earlier
or same-timestamp results cannot clear the warning. Actors unavailable in the
world are excluded; no eligible actors cannot produce a false recovery. This
rule keeps repeated responses slower than cadence visibly degraded even when
they arrive before expiry. Degradation and recovery transitions are audited.

Wall queue/request timeout and simulated expiry are independent. Bounded retries
reuse the original request and snapshot with a distinct attempt identity.
Malformed output, transport failure, technical expiry, domain-invalid judgment,
deliberate model no-action and accepted effectful action have separate records.
A timely syntactically valid proposal reaching domain validation counts as a
completed response even if its judgment is rejected. It is not a fabricated
no-action or transport fallback. No technical fallback mutates world state or
cancels existing funded policies/services.

Action-outcome hooks correlate validation and commit back to the request. Terminal
hooks cancel pending decisions inside the terminal transaction before finalization.
Server-loss epochs and actor availability are rechecked before validation/commit;
restoration never revives a decision invalidated by a prior server loss.

## Evidence and qualification gate

Per-actor and per-role exports retain opportunity/admission/start/completion counts,
timely validation, accepted effectful actions, accepted no-actions, domain rejections,
technical expiry, cancellation/fallback by cause, and wall/simulation age samples.
Every rate records its numerator and denominator; all eligible opportunities remain
in primary participation/loss denominators. Technical-loss unions deduplicate
opportunity IDs across retries. Cold/warm windows and unfinished/censored windows
are explicit. Count, median, nearest-rank p95 and maximum accompany each duration
series. Fairness includes leading and trailing gaps without timely responses.

The first measurement must exercise the proposed 50 LLM residents plus mayor
against representative M3 snapshots and action schemas, alongside the rule mix,
with realistic logging. That proposal may be unsupported; a smaller measured
candidate is allowed only with explicit population/profile version and rationale,
never a silent default change. A healthy candidate needs the declared sustained
window for every eligible actor and multiple playback settings. The plan's
proposed 20 opportunities, 80% timely validation, 10% technical loss, five-cadence
maximum gap and age/queue margins remain proposals until measured resolution.

No live political choice or beneficial governance result is required. If live
responses contain no effectful executable actions, measured lifecycle timings
must additionally carry controlled valid action proposals through the same loaded
scheduler for both roles and every actor slot. This companion evidence supplements,
and cannot replace, actual live model timing and participation.

## Implemented service API

The file-taking live factory calls `verify_models(settings, resident_active=...)` before constructing the engine. It passes the frozen role text, startup verification and resolved city to `InferenceService`. A run with zero LLM residents verifies only the mayor. The internal service registers opportunity, expiry, clock, action-outcome and terminal handlers. During replay it receives the original prompt bytes and recorded verification evidence.

`pump()` drains worker messages on the owner thread, records lifecycle inputs, checks availability and queue timeouts, and launches eligible tasks. `ingest(payload)` applies this same transition during replay. A valid reply schedules one actor action at a future phase 4 boundary.

`run_live(engine, service)` advances a one-second logical clock heartbeat according
to explicit playback pacing, whether inference is pending, failed or idle.
The heartbeat does not scan residents. It prevents a long gap between domain
events from making an arriving response appear artificially young. Engine cost
and clock lag are included in workload measurements. No overload condition
silently extends expiry or pauses the city. Stop/system failure closes transport;
late callbacks only create process diagnostics.

Ollama `/api/chat` uses a closed per-action JSON output grammar, disabled thinking,
explicit context/output budgets, temperature, seed and optional measured CPU
thread count. Both the whole HTTP exchange and individual I/O waits are bounded.
The response byte limit is enforced while reading. Prompt admission conservatively
bounds UTF-8 input bytes plus chat framing against the input token budget; it
never silently truncates exact input. Schema title/description/example annotations
are omitted from the compact prompt, while actual parameter constraints remain.
The output grammar bounds target lists to four references; the shared engine
validator still enforces knowledge, permissions and domain rules.

HTTP 200 alone is not a valid model response. The transport checks that the
envelope and message are objects, completion is exactly true, content is text,
and optional token counts are nonnegative integers. Invalid containers,
duplicate fields, nonfinite numbers, invalid Unicode and excessive JSON nesting
follow the bounded `malformed_output` retry/fallback path. Excessive nesting in
the model's action JSON receives the same disposition. These failures do not
stop the city or create a fabricated model no-action.

Public context selection includes resident movement nodes and named commercial,
home, civic and server sites, and mayor building/camera targets. Static site
records retain name, kind, access node and position, using immutable initial
geography rather than current hidden damage or occupants. A selection must be a
subset of permitted public records. Delivered observations retain their known
references regardless of that static selection. A resident without a delivered
incident reference is not offered incident reporting. Applicability uses only
the selected observation window and evidence attached to selected memories,
matching the snapshot's known IDs; evicted historical reports cannot enable an
action. Mayor amendment/repeal requires a known policy, cancellation requires a
known project, and urgency requires a known incident, dispatch case or delivered
emergency report. A fiscal report alone does not enable urgency. These filters
do not read hidden entity status or change the shared registry's permissions and
commit-time domain validation. A traveling resident is offered no-action until
movement completes. Civic initiation categories remain
available through their normal knowledge/physical constraints.

## Accounting API and current evidence

`telemetry.summarize_inference(state, records=None)` reports both actor and role
statistics. Optional audit records provide actual receipt-to-disposition wall
samples; missing samples remain null. Export-time scanning is separate from the
live pump. Optional `window_start`/`window_end` selects opportunity creation times,
while later observed outcomes for those exact requests remain counted. The full
run report is retained alongside a selected healthy window so warm-up, pending
work and overload cannot disappear from analysis.

`assess_candidate` checks each actor's declared sustained window, completed
request dispositions, participation/loss rates, gap and age/queue margins. This
is M7a candidate assessment, not a method for declaring M10 support.

Independent temporary component QA currently covers malformed outputs, invalid
model judgments, deliberate no-action, effectful proposals for both roles, busy
and overload denominators, retry identity, expiration including queue time,
pause/resume, server epochs, terminal callbacks, exact lifecycle replay without
HTTP, total HTTP timeout despite dripping bytes, bounded concurrency/holding,
wall-paced simulated age, contextual visibility, and window accounting. Owner
fixtures are in `.tmp/m7a-inference-8o4DkXGE/`; independent evidence is under
`.tmp/qa-full-FF1seQD8/m7a/`. No permanent harness was added.

The initial proposed 50-LLM/50-rule screen at requested 10x, context 32768 and
backend-selected CPU threads was unsupported: no completed responses in its
short 600-second simulated window, one request timeout, and 50 resident requests
still pending. This was reported as a failed short screen, never qualification.
A separate same-prompt CPU/context experiment measured 13.30 seconds cold for
the mayor and 8.97 seconds warm for a resident with explicit four threads and
8192 context; raw prompts/responses and model-reported counts are retained.

The explicit v0.7.2 candidate keeps 100 residents and changes the driver mix to
98 rule/2 LLM, with a 300-second rule cadence. Both LLM roles use 120-second
cadence, 360-second expiry, context 16384/output 192, four CPU threads, concurrency
one and queues of eight. Playback 6/7/8 passed the measured candidate gates. The first cadence
is warm-up; the healthy opportunity window `[121, 2521)` contains 20 opportunities
per actor, with continuing load through 2640 to observe final dispositions.
Source and map are frozen under `.tmp/m7a-inference-8o4DkXGE/frozen-v072/` so
parallel domain implementation cannot invalidate build provenance. At each speed,
the mayor completed 20/20 timely decisions and each resident completed 19/20,
with one busy opportunity each and no technical losses. Live resident judgment
included domain rejections; those are retained in the denominator and labels.
Exact original replay and controlled effectful companions separately exercise
the commit path. The candidate remains unqualified for full M7/M10 integration.

The first full browser/domain screen exposed larger prompts and slower inference
than the M7a fixtures. Following that failed screen, applicability filtering was
tightened as described above. The frozen M7a evidence remains unchanged; revised
full-run code, settings and prompts require new measured evidence. No running
profile silently changes its cadence, expiry, driver assignments or model limits.


## Actual backend fault and recovery evidence

[The R1 resilience report](resilience-r1.json) records an independently reviewed
full-city run through real HTTP 503 failures and delayed, unmodified Ollama
responses. This fixture had 94 rule residents, six LLM residents and the mayor,
with a 100-second inference cadence, 150-second expiry, bounded queues and
explicit 2x-to-1x playback recovery. It is fault-handling evidence, not
healthy-profile capacity qualification.

An actual mayor response arrived while paused without simulated aging; the
communications failure at time 2 canceled it before restoration. Rules, dispatch,
finance, a hazard and a civic deadline continued during the 503 episode. All seven
LLM actors produced fresh timely responses after recovery, the participation
warning cleared at 457, and actual choices committed for both roles by 523. Domain
rejections remain model judgments. The proxy held a final actual output for
40 wall seconds and forwarded it after stop at 539; finalized audit hashes and
world state stayed unchanged. The report includes model/build identities, exact fixture
settings, per-actor recovery, ledger reconciliation, bounded-queue evidence and
independent review references. Raw audits, prompts, outputs and the temporary
harness remain under `.tmp/r1-live-resilience-v3-l2e3crey/`.


## Backend prompt-cache memory

The pinned CPU environment starts Ollama with `LLAMA_ARG_CACHE_RAM=2048`, limiting
its saved prompt cache to 2048 MiB while retaining the 16384-token active context
and the same model and role settings. This is a backend cache budget, not a total
process memory limit. [The memory evidence report](backend-memory-r1.json) links
the exact upstream source, installed help and observed activation/eviction.

The earlier 8192 MiB cache setting exhausted system memory during the third
consecutive workload window, invalidating that environment's qualification.
Twelve unchanged captured requests passed the bounded-cache screen, with a fresh
runner lifetime high-water RSS of 4,609,016 KiB and unchanged OOM counters. The
report preserves a corrected temporary monitoring error and distinguishes this
browser-absent screen from complete workload qualification. Full qualification
uses new windows with one initial cold load, an uninterrupted warm backend across
subsequent windows, and runner-identity/OOM monitoring.

## Observation filters

Select a local entry in the run manifest before launching. Compute its SHA-256
with `sha256sum filters/experiment.py` in the manifest directory.

```toml
[filter]
mode = "file"
file = "filters/experiment.py"
sha256 = "<64 lowercase hexadecimal characters from sha256sum>"
```

Define one locally decorated function or class in that file. This example
passes each actor's first observation through, skips repeated choices, and
sends a smaller view when the available actions change:

```python
from ai_autonomy.hooks import Infer, Skip, observation_filter


@observation_filter
class ChangedChoices:
    def __init__(self):
        self.previous = None

    def __call__(self, observation):
        choices = tuple(observation["available_actions"])
        previous, self.previous = self.previous, choices
        if previous is None:
            return Infer()
        if choices == previous:
            return Skip()
        return Infer({"available_actions": list(choices)})
```

For a stateless baseline the entire definition can be a decorated function
returning `Infer()`. Embedding callers can also pass an undecorated native
function or zero-argument class to
`await create_simulation(manifest_path, observation_filter=ChangedChoices)`. Select
`mode = "native"` and declare the native identity in the file. [Native binding fields](run-manifest.md)
The simulator creates one instance per LLM actor per run. Functions and module
globals are shared within a binding. File-selected code runs with the
operator's permissions in a private interpreter for that binding. Installed
research packages and sibling imports such as `from .helpers import features`
work at import and call time. File fingerprints identify the entry bytes.
Helper code, parameters and external data have their own provenance.

The synchronous call receives a detached actor-visible decision input. World
unavailability, outstanding requests and queue capacity are checked first.
During evaluation simulated time stays fixed and other owner-loop work waits.
The researcher controls reference selection and all state updates, including
after skips. A skip schedules the normal cadence with zero model requests.
Rule decisions and dispatch follow their usual paths.

`Infer()` selects the original snapshot bytes even after argument mutation.
`Infer(view)` selects finite UTF-8 JSON with sorted string keys, compact
separators, preserved array order and unescaped Unicode. Strings encode as
JSON strings. Explicit null, false, zero and empty containers are valid views.
Retries reuse the frozen selection. The effective digest is SHA-256 of the
exact user-message UTF-8 bytes. The original observation continues to govern
the offered schema, known targets and action validation. Oversized valid
messages take the context-budget fallback before a client call.

Actor and role counters report evaluations, skips, failures, admissions and
physical attempts. An attempt starts when the owner commits its ingress and
enters the HTTP client. Backend receipt and response are separate observations.
The committed hook outcome also covers unbound and selected-but-unsent inputs.
A bad return or evaluation error halts the run, cancels outstanding requests
and records an incomplete audit with the failing opportunity's identifiers.
