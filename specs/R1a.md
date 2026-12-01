**Version:** R1a revision 2\
**Date:** December 1, 2026\
**Status:** P1–P6 adopted; implementation and acceptance pending\
**Project:** AI Autonomy\
**Intended repository location:** `specs/R1a.md`

R1a adds a native cache to AI Autonomy's Python inference layer to reduce repeated Ollama work for LLM-driven citizens. It preserves citizen individuality, partial observability, authoritative action validation, and the provenance needed for research, including Teach AI What to Ignore.

**The AI mayor shall never read, write, populate, refresh, or join work through this cache.** Rule-driven residents also remain outside the cache and continue making decisions without an LLM.

# 1 Baseline and requirement conventions

R1a extends [AI Autonomy R1](https://github.com/albus-xiao-03/ai-autonomy/blob/main/specs/R1.md), dated November 28, 2026. The reference file's Git blob is `731bad9a2994d6af258b2f23d9fcd00ab19f662c`. R1 remains the baseline for the city, residents, mayor, emergency services, operator restrictions, and exports. R1a does not declare R1 implemented or accepted.

**Amendment adoption record (December 1, 2026, UTC):** The owner authorized “Yes—adopt P1–P6 and proceed through all passing gates.” This revision adopts P1–P6 from [the approved R1a plan](../plans/R1a.md), Section 3. Section 5.1 incorporates the plan's Section 2.3 language contract locally without changing its grammar, semantics, or bounds. All 55 requirement IDs and 20 primary acceptance scenario IDs are retained. Authorization to advance through passing gates does not declare any gate passed or implementation accepted; the plan's evidence requirements, finite allocations, failure stops, and acceptance criteria remain in force.

- **Shall** denotes a release requirement.

- **U** identifies a requirement directly stated by the project owner.

- **D** identifies a supporting requirement derived for correctness, implementation, or verification.

- **Proposed default** denotes a design choice supplied by this specification, not a previously approved owner instruction. The implementation plan may justify different defaults without weakening required behavior.

The repository's current `CONSTRICTION.md` governs development operations. This specification does not authorize branch changes, publication, or a permanent package-wide test harness contrary to those rules. Verification may use existing tests and temporary harnesses according to the repository rules.

Before implementation, the plan shall identify the actual current-branch R1 integration points and any differences from this reference. Preserve current work and resolve an actual requirements conflict explicitly; do not infer R1 completion from a plan or create a second competing inference stack.

# 2 Scope and non-goals

**R1a-SCP-01 — Native integration [U+D].** The cache shall be a maintained component of AI Autonomy's Python implementation, reachable through the existing citizen inference path. It shall work with the configured Ollama backend without a separate required cache server, hosted service, or fork of Ollama.

**R1a-SCP-02 — Required capabilities [D].** R1a shall provide exact source-request identity, exact fixed-dependency matching for bounded citizen-plan reuse, eligibility enforcement, bounded memory storage, expiry and invalidation, deduplicated generation ownership, explicit configuration, fault handling, provenance, metrics, and practical workload-benefit evidence. Cache contents are disposable and run-scoped. Disk persistence and cross-process reuse of live cache entries remain deferred.

**R1a-SCP-03 — Preserve R1 behavior boundaries [D].** Caching shall preserve driver assignments, resident counts, decision opportunity cadence, complete snapshot construction and observation delivery, political rules, mayor authority costs, dispatch independence, and action permissions. The explicitly selected `reuse_valid_plan` policy may change the citizen prompt/output contract to a bounded model-authored declarative plan. Every scheduled opportunity shall remain counted with an explicit disposition; every admitted decision shall evaluate a fresh complete snapshot and undergo ordinary action validation. Reuse may correlate choices across opportunities; that change and faster arrivals shall be observable and replayable. A hit shall not create an extra opportunity.

R1a excludes semantic or embedding similarity matching, approximate state matching, cross-citizen response sharing, cross-run response sharing, model training, significance filtering, decision suppression, distributed caches, automatic model selection, and unrelated scheduler redesign; refactoring decision, generation, subscription, delivery, transaction and finalization ownership necessary for this feature is permitted. It does not implement Ollama's internal token or KV cache. Existing transport, model residency, and backend internals remain distinct from this application response cache.

Recorded engine replay under R1 remains supported for both citizens and the mayor. It is a separate analysis execution mode, never a way to serve the mayor cached responses during a live run.

# 3 Actor eligibility and mayor exclusion

| ID | Origin | Requirement |
| - | - | - |
| R1a-ELG-01 | U | Only an actor whose trusted engine record identifies it as an LLM-driven citizen may use this cache. |
| R1a-ELG-02 | U+D | Mayor inference shall bypass the cache entirely, including lookup, insertion, read-through population, refresh, prewarming, persistent restore, and joining a citizen in-flight request. This shall hold when the mayor and a citizen use identical endpoints, models, prompts, or generation options. |
| R1a-ELG-03 | D | Eligibility shall come from engine-owned actor identity and driver assignment. Prompt text, model output, a caller-supplied role string alone, or operator input shall not grant eligibility. Missing, mismatched, or unknown identities shall be rejected or routed uncached under the existing validated interface. |
| R1a-ELG-04 | D | Rule-driven residents, dispatch, and other deterministic systems shall make no cache or inference request for their rule decisions. Their observations may still reach other actors through R1's normal channels. |
| R1a-ELG-05 | D | Mayor exclusion shall be enforced structurally and at the cache boundary. Configuration shall offer no mayor opt-in, wildcard role setting, or fallback path that permits reuse. An attempted forbidden configuration shall fail before the run. |

Eligibility is checked before constructing or accessing cache entries. A shared low-level HTTP client is permitted; it does not grant shared response reuse. Tests shall observe actual calls at the cache boundary, rather than relying only on a role label in a log.

# 4 Operating modes and sampling policy

**R1a-MOD-01 — Explicit modes [D].** The resolved pre-run configuration shall select `off` or `exact`. `off` disables cache reads, writes, restore, prewarming, and cache-based request coalescing. It preserves R1's existing decision ledger and action idempotency; disabling the cache shall not permit a duplicate action.

**R1a-MOD-02 — Explicit computation and sampling policy [D].** Configuration shall select `fresh_per_decision` or `reuse_valid_plan` independently of mode `off` or `exact`. `fresh_per_decision` retains the single-action contract and a new sample identity for each new opportunity; duplicate submissions use the authoritative decision lifecycle, without a separate whole-response cache. `reuse_valid_plan` generates a bounded citizen plan and may reuse it across opportunities only in `exact` mode. In `off` mode it generates the same plan contract afresh at every opportunity and performs no cache operations. Both policies retain draw identity and seed on transport retry. Explicit fresh intent bypasses stored artifacts and existing sample work; finalized decisions cannot be reopened. Neither policy permits cross-citizen or cross-run sharing. Program reuse intentionally couples choices and is not fresh independent inference.

**R1a-MOD-03 — Configuration lifecycle [D].** Mode, policy, storage settings, namespaces, and limits shall be resolved and recorded before a run. Normal operator controls shall not change them during a run. Cache faults may disable caching under a documented recovery rule; the effective state and transition shall be logged without granting a new operator action-selection control.

**R1a-MOD-04 — Fresh requests [D].** The trusted inference interface shall support an explicit fresh-sample intent. Such a request shall neither read nor join an existing cached sample. A new draw shall receive a new sample identity, while a transport retry of one logical draw retains that draw's identity and effective seed. An intentional replacement draw for a still-pending decision shall explicitly supersede the earlier draw through the existing decision lifecycle; an already finalized decision cannot be reopened. Any population eligibility shall follow the selected policy, and a fresh draw shall not overwrite an already established cached sample. This is an internal or preconfigured experiment capability, not a runtime operator command to steer citizens.

**R1a-MOD-05 — Randomness isolation [D].** Cache lookup, key construction, eviction, and hits shall not consume or reseed the simulation's world-event random stream. Preserve R1's declared seed policy; any inference seed derivation shall use a separate documented stream and be recorded. Do not fix seeds solely to manufacture cache hits. Distinguish repeated seeded outputs, fresh backend generations, and reused response payloads in research records.

**Proposed defaults:** Retain `off` plus `fresh_per_decision` until practical benefit is qualified. Experiments explicitly select `reuse_valid_plan`; its cache-off and exact variants use the same generation contract. The unimplemented `reuse_per_context` policy is replaced, not accepted as a silent alias. Any later standard-profile change requires published qualification evidence.

# 5 Request identity and cache keys

**R1a-KEY-01 — Complete effective identity [D].** Matching shall use a versioned canonical identity covering all behavior-affecting inputs, not just the visible prompt string. At minimum it shall contain the following fields where applicable.

| Identity group | Required content |
| - | - |
| Scope | Run ID, LLM citizen ID, cache namespace and generation, mode and sampling-policy version. |
| Sampling | Logical decision and draw identity, actual effective seed, computation-policy version, and explicit fresh intent. Reuse additionally records the source artifact/sample and the exact fixed-dependency plus typed-runtime-input contract. New decisions remain distinct even when they use one source program. |
| Model and provider | Configured provider identity and endpoint scope, API operation, resolved model content identity or digest, applicable model template and defaults, backend version and compatibility epoch. Secrets shall not appear in the key or logs. |
| Model input | Exact effective system instruction, prompt or ordered chat messages, delivered observations, personal state and memory included in the decision, available action definitions, tool definitions and prior tool results if supported. |
| Generation | Effective output limits, sampling options, context limits, output format or schema, thinking mode if supported, and every other supported output-affecting option. |
| Application contract | Prompt builder/template version, input schema, output schema, parser/validator contract version, and cache-key format version. |

**R1a-KEY-02 — Canonicalization [D].** Canonicalization shall preserve ordered messages and arrays, exact text, meaningful numeric types, and the distinction between absent, null, and explicit values unless their effective equivalence is established. Sorting object keys is allowed; paraphrasing, whitespace removal within prompt text, rounding state, dropping observations, and stripping timestamps or event IDs from effective model input are not.

**R1a-KEY-03 — Nonsemantic metadata [D].** Transport correlation IDs and attempt counters may be excluded only when they never reach the model and do not affect eligibility or sampling. A new logical decision shall not accidentally share a sample under `fresh_per_decision`. An unrelated global world revision need not invalidate a request whose entire relevant dependency set is already captured.

**R1a-KEY-04 — Known compatibility [D].** A mutable model name alone is insufficient identity. The implementation shall establish a model/backend compatibility epoch backed by a supported immutable model binding or an explicit enforceable no-mutation condition for that model during the run. Document the enforcement and change-detection assumptions; digest polling or a locally invented epoch alone does not prove that a mutable tag never changed and changed back. Invalidate or bypass on an unverified model, changed template/default, provider restart, or incompatible backend change. If stable identity cannot be established, the request remains eligible for live inference but not cache reuse. The implementation plan shall address model changes between identity resolution and completion; a response from an uncertain epoch shall not populate a valid namespace.

**R1a-KEY-05 — Unsupported inputs [D].** Unknown fields or unsupported tool, multimodal, or continuation state shall not be silently omitted from identity. Either fully fingerprint their effective bytes and interpretation or bypass caching with a reason. R1a need only support the input forms used by the actual R1 citizen adapter.

**R1a-KEY-06 — Integrity and immutability [D].** Entries shall use a collision-resistant digest and retain sufficient canonical identity or verification metadata to reject mismatches. Input snapshots and cached payloads shall be immutable or defensively copied. A consumer shall not modify a response later served to another decision.

**R1a-KEY-07 — Visibility [D].** Cache identity and eligibility shall derive from permitted actor input and technical metadata. Privileged world truth, future outcome labels, another citizen's memory, and significance labels shall not be added to prompts or used to select a response. Technical hashes shall not become an actor-visible side channel for hidden events.

Source-generation identity shall contain the complete exact model request, including timestamps, observations, memories, identity, generation options and backend contract. Citizen-plan applicability is a separate versioned computation contract: every relevant input must either match its fixed source dependency exactly or be an explicitly declared typed current-snapshot argument. The only variable paths in the initial language are `time`, `self.needs.hunger`, `self.needs.fatigue`, and `self.activity.type` when both source and current activity are exactly an atomic rest/work/shop/idle object. All travel, arrived, civic and blocked activity fields remain exact fixed dependencies. The closed `citizen-plan/1` grammar, shape/type rules, operator semantics and hard parser/evaluation bounds in Section 5.1 define the normative language contract. No field is implicitly omitted. Unknown fields, unsupported arguments or invalid guards invalidate reuse. Each use records the complete current input, source artifact and evaluated arguments. This exception permits parameterized plan evaluation only; it does not authorize approximate whole-response matching or hidden-state selection.

## 5.1 Closed citizen-plan language and applicability

The following is the complete program grammar. Objects admit **exactly** their named keys. `Choice.parameters` uses the existing closed schema for its literal action, within the additional bounds below; it is not an expression language.

```text
Program   = {"version":"citizen-plan/1", "immediate":Choice,
             "branches":[Branch{0..8}], "default":Delegate}
Branch    = {"when":Condition, "then":Choice | Delegate}
Delegate  = {"request_fresh_generation":true}
Choice    = {"action_type":AllowedAction, "targets":[KnownID{0..16}],
             "parameters":ActionSpecificLiteralObject}
Condition = {"cmp":{"path":Path,"op":Operator,"value":TypedLiteral}}
          | {"all":[Condition{2..4}]} | {"any":[Condition{2..4}]}
          | {"not":Condition}
Path      = "time" | "self.needs.hunger" | "self.needs.fatigue"
          | "self.activity.type"
Operator  = "eq" | "ne" | "lt" | "le" | "gt" | "ge"
```

There is no variable substitution in action names, targets or parameters. IDs must already be in source `known_ids`, with all target-declaration and action-specific permission checks retained. `no_action` is a Choice with that action type, empty targets and empty parameters. `immediate` cannot be Delegate. The full source snapshot is supplied unchanged; this grammar changes the output contract and system instruction only under the explicitly selected `reuse_valid_plan` policy.

| Runtime path | Exact type/range and comparison rules | Applicability |
| --- | --- | --- |
| `time` | JSON integer 0…2^53−1; `true` is not integer; literal must also be integer | May vary; reject out-of-range current/source input for reuse |
| `self.needs.hunger`, `self.needs.fatigue` | Finite JSON number 0…100; Boolean/null/string excluded. Int/float compare in this declared numeric domain without rounding or tolerance; exact source identity still distinguishes representation | `needs` must contain exactly these two keys; each may vary |
| `self.activity.type` | Exact string enum `rest`, `work`, `shop`, `idle`, `travel`, `arrived`, `civic`, `blocked`; only `eq/ne` against an enum literal | May vary **only** when both source/current activity are exact atomic rest/work/shop/idle objects. Otherwise the entire activity object must match exactly |

Recognized non-atomic activity shapes are: `arrived={type,destination_id}`; `civic={type,process_id}`; `blocked={type}` or `{type,reason}` with reason `road_closed|interrupted`; and committed `travel={type,journey_id,destination_id,remaining_nodes,distance_meters,segment_road,final_approach,to_position,departing_at,arriving_at,from_position}`. IDs are nonempty UTF-8 strings ≤512 bytes; `remaining_nodes` is ≤1,024 such IDs; distance is finite and nonnegative ≤10^9 meters; segment road is ID or null; final approach is strict Boolean; positions have exactly finite numeric `x,z` within ±100,000; times are integer 0…2^53−1 with arrival ≥ departure. A travel object transiently incomplete inside a transaction is never a committed snapshot. A legitimately larger/unknown future shape is unsupported for reuse, not silently truncated or a reason to remove the underlying R1 action. Fields in all these non-atomic variants, including missing versus present blocked reason, remain fixed dependencies even though their type can be read by a guard. Moving between atomic and non-atomic variants invalidates reuse.

No path accepts missing/null values. Missing/unknown snapshot fields or unsupported variants cause an explicit applicability miss; they do not become false guards. Equality is exact in the path's declared scalar domain; comparisons across numeric/string/Boolean domains are invalid programs, not false. No string ordering, coercion, epsilon, arithmetic, regex, dynamic lookup, clock access, loops or user functions. Validate **all** branches before evaluation, including short-circuited branches. Evaluate branches in array order, `all/any` left-to-right with short circuit, and `not` on one Boolean condition; first true branch wins. No match uses the mandatory Delegate default.

Required parser bounds: 16 KiB UTF-8 program bytes, JSON nesting depth 12 and 512 total JSON value nodes, eight branches, condition depth six and 128 total condition AST nodes; strings ≤512 UTF-8 bytes, numeric lexemes ≤64 characters, arrays/objects ≤32 elements/keys except the separate snapshot travel-node bound, action-parameter depth four and 64 nodes. Existing action schema bounds also apply; the tighter bound wins. A bounded lexical pass checks bytes/depth/lexeme sizes before recursive decoding. Reject duplicate keys, invalid UTF-8, nonfinite numbers including overflowed exponents, unknown keys, excessive container/node count and unsupported versions. Never run `eval`, import code or deserialize executable objects.

Evaluation is pure, uses at most 1,024 counted primitive node/compare operations and reads only the validated immutable snapshot/program. Parse at source admission; do not repeatedly parse on a hit. Per owner-loop turn, process at most four program admissions/evaluations or 2 ms of cooperative work, whichever is first; one evaluation remains bounded by fuel. Record continuation scheduling order for replay if a wall-time yield changes which ready result is promoted. This is a responsiveness target to verify, not a measured execution-time guarantee.

Representative valid program (subject to ordinary snapshot permissions):

```json
{"version":"citizen-plan/1","immediate":{"action_type":"resident.activity","targets":[],"parameters":{"activity":"rest"}},"branches":[{"when":{"cmp":{"path":"self.needs.fatigue","op":"ge","value":60}},"then":{"action_type":"resident.activity","targets":[],"parameters":{"activity":"rest"}}}],"default":{"request_fresh_generation":true}}
```

Invalid examples: fatigue compared to `true`; `path:"self.activity.destination_id"`; `op:"contains"`; a Delegate immediate; a duplicate `version` key; nine branches; `NaN`/`1e999`; an unknown activity variant; or a target absent from source known IDs. A well-typed false fatigue guard is valid and delegates if no later branch matches. Invalid model output is `invalid_model_program` and uses the finite retry/fallback budget, **not** the cache-malfunction counter. Stored-byte corruption is an integrity/cache fault. Unexpected evaluator exception or fuel exhaustion after successful bounded validation is an internal evaluator fault: invalidate the source, record technical failure, and apply the cache fault policy. None is fabricated model no-action. Adversarial parser/fuel/responsiveness and exact replay cases are mapped in plan Section 13.3.

# 6 Lookup, population, and action validation

**R1a-FLW-01 — Required decision flow [D].** An eligible request shall pass through: validated actor identity and immutable input snapshot; resolved mode and sample intent; key construction; eligible lookup or in-flight join; complete response validation; engine arrival scheduling; and current action validation before any effect. A miss proceeds through the existing Ollama admission and inference path.

**R1a-FLW-02 — Admission [D].** Only a complete, successful, parseable response that passes the supported output schema and request-snapshot permissions shall populate the cache. At least one intended recipient shall still be eligible and within its valid lifecycle at admission. If the initiating recipient cancels but another compatible recipient remains valid, population may proceed with the original generation provenance intact. Partial streams, transport errors, unusable timeout results, results with no remaining eligible recipient, malformed output, rejected proposals, and deterministic fallbacks shall not populate usable entries. A valid model-selected no-action response is eligible; a fabricated fallback no-action is not.

**R1a-FLW-03 — Proposal storage [D].** Store the response and validated proposal with their provenance, never applied effects, ballots, payments, dispatch commands, or mutable world objects. Every recipient, including a hit or joined request, shall pass the same current-state validation as a live result. A changed location, injury, eligibility, resource balance, available action, or terminal state may therefore reject a previously valid proposal.

A validated reusable response may contain a finite declarative citizen plan, never executable host code or applied effects. Separate decision admission, backend-generation capacity and result-delivery capacity. Each admitted evaluation consumes one use, including model no-action or delegation, and records its source/branch. Action-producing uses pass authoritative draw fencing and current-state validation before effects. A source continuation remains quarantined until its immediate proposal commits accepted; rejection, cancellation or supersession retires it. Delegation permanently retires the selected artifact for the run before bounded live admission; a new sample may then populate the empty slot without overwriting an active sample. Retirement and consumption survive eviction. Immediate delegation is invalid; at most one stored program may be evaluated per draw. Invalid model output follows bounded retry/fallback and does not itself increment the cache-malfunction counter.

**R1a-FLW-04 — No duplicate effects [D].** R1's decision/action ledger remains authoritative for at-most-once application of a logical decision. Cache eviction, disablement, process restart, or a retry shall not erase that protection. If a draw already has a finalized result, a repeated submission shall use the authoritative recorded result or existing lifecycle outcome; losing its cache entry shall not generate a replacement sample. A new draw requires an explicit valid transition and identity. Reusing the same logical decision ID and draw ID with different effective input shall be rejected as a conflict, not treated as a normal miss. An explicitly superseding draw uses a new draw ID and remains subject to R1's decision deadline and retry limits. Recovery shall not claim exactly-once remote generation where a timed-out backend attempt may still have executed.

**R1a-FLW-05 — Failed reuse [D].** An invalid or corrupt hit shall not be returned as success. Entry failure may become a bounded miss and live request if the decision still has time and admission capacity. Rejection due to current world state follows R1's disposition or bounded retry policy; the cache shall not generate an unbounded sequence of replacements or silently create a new decision.

**R1a-FLW-06 — Write failure [D].** A cache write failure shall not invalidate an otherwise usable live response. Log the fault, keep the valid decision path, and apply the configured cache recovery policy. Cache storage and the required research/audit log are separate: a logging failure shall retain R1's explicit incomplete-record behavior.

Authorization and revocation use a serialized seal cutoff. Before sealing, process eligible invalidation facts ordered before that cutoff and revalidate the current draw and permissions, plus immutable source bytes and verified compatibility token for reusable sources. Uncached live-only proposals retain their ordinary validation contract. Receipt alone does not cancel an action or terminate a run. Facts received after the cutoff are ordered after the sealed candidate and become effective only through their own committed transition. Once submission to storage may have occurred, withdrawal cannot be promised. A candidate whose complete journal marker becomes durable commits exactly once under its checked seal state, even if cancellation, termination, compatibility loss or source-integrity information was received while durability was pending. Those later facts revoke future or unsealed reuse when effective, with their relation to the earlier commitment recorded. Uncertain commitment permits neither replacement execution nor a rollback claim. Publication and index advancement do not change the durability boundary. Integrity failure of the sealed payload or journal itself is a storage failure and never permits committing altered bytes.

# 7 Invalidation, expiry, and simulation timing

**R1a-TIM-01 — Invalidation [D].** Changes in effective citizen observations, memory, personal state, available actions, model content, generation configuration, prompt construction, schemas, or policy versions shall prevent incompatible hits. Identity changes may naturally create a miss; they need not require scanning every stored entry. TTL shall not substitute for complete identity or current action validation.

**R1a-TIM-02 — Expiry [D].** Cache capacity expiry shall use a documented clock and finite TTL. For memory entries, a monotonic wall clock is the proposed default. Decision validity continues to use R1's own simulation-time and lifecycle rules. A still-cached response may be invalid for the decision, and an expired cache entry does not retroactively invalidate an accepted action.

**R1a-TIM-03 — Arrival and ordering [D].** Live, cached, and coalesced responses shall all enter the engine through its normal result-arrival boundary with simulation timestamps and sequence positions. A hit shall not synchronously mutate the world from a cache callback or bypass event ordering. Record lookup latency separately from source generation latency and current end-to-end decision latency.

**R1a-TIM-04 — Pause and termination [D].** Pause holds completed results until resume and revalidation. Termination cancels or ignores pending results and prohibits further actions and usable population for that run. Late writes shall be fenced by run/cache generation. Starting another run shall create a distinct namespace even if the map, seed, citizens, and prompts match.

**R1a-TIM-05 — Replay [D].** Deterministic engine replay shall consume recorded response payloads and lifecycle events, including cache-hit arrival and disposition, independently of the current cache or Ollama availability. Deleting the disposable cache shall not break a complete replay export. A replay result for the mayor is supplied by the explicit replay subsystem, not by enabling mayor access to this cache.

# 8 Storage and lifecycle

All requirements in this section are derived supporting requirements.

**R1a-STO-01 — Bounded memory [D].** Provide an in-memory store with maximum entry count, maximum stored bytes, maximum single-entry size, finite TTL, and a documented deterministic eviction policy. Oversized entries are not cached; valid inference still proceeds. Bound auxiliary indexes and in-flight bookkeeping as well as payload storage.

**R1a-STO-02 — Run lifetime [D].** A cache namespace belongs to one live run. A new run starts cold even when it repeats a seed or scenario. Termination closes eligibility and fences late writes. Process restart also starts cold; a response cache shall not supply missing simulation state, decision-ledger history, or permission to resume a terminated run.

**R1a-STO-03 — Disposable entries [D].** Cache entries are performance data, not the authoritative record of decisions. Entry expiry, eviction, or cache destruction shall not remove action idempotency, actor observations, sample provenance, or the records required for replay. Those remain in R1's own state and export systems.

**R1a-STO-04 — Integrity and access [D].** Corrupt or incompatible entry envelopes shall become explicit misses. Store immutable or defensively copied data, reject unsupported entry versions, and never deserialize executable content. Actors cannot enumerate, edit, inject, or delete entries. Diagnostic output shall contain no credentials.

**R1a-STO-05 — Administration [D].** Provide trusted inspection and cleanup outside active runs. Normal operator controls shall not flush entries or edit cache contents during a run. Automatic expiry, eviction, and documented fault recovery remain permitted and observable.

**R1a-STO-06 — Persistence boundary [D].** R1a shall not persist reusable response entries across process lifetimes. It shall persist decision provenance and source responses through R1's required logging/export mechanism, which is independent of the disposable cache. Existing exports are replay inputs, not a cache warm-start source. Do not build a new checkpoint subsystem solely for caching.

Disk-backed response storage, cross-process cache restoration, and multi-process writers are deferred. A later extension would need atomic storage, bounded disk usage, conservative age checks, model/schema compatibility, and an independently valid same-run checkpoint plus action ledger. None of those future capabilities may weaken the no-cross-run and no-mayor boundaries.

# 9 Concurrency, load, and failure handling

**R1a-CON-01 — Compatible work sharing [D].** Concurrent requests may share one in-flight generation only when the same identity and sampling policy permit sharing its eventual response. Equal prompt hashes alone are insufficient. Mayor requests, different citizens, different runs, and distinct fresh samples shall never join that work.

**R1a-CON-02 — Subscription and draw lifecycles [D].** A subscription is an observer of an authoritative draw, not an independent decision. Detaching or timing out a subscriber shall not finalize or cancel a valid draw. Effective cancellation, expiry or supersession of the authoritative draw shall revoke all its unsealed deliveries, including queued actions. A generation may continue only for other eligible authoritative work. Draw-local attempt accounting shall remain under separate immutable decision-wide total-attempt, retry and replacement-revision limits; subscriptions and new revisions shall never replenish them. All replacements preserve the original decision deadline.

**R1a-CON-03 — Bounded work [D].** Limit both in-flight generation groups and waiting callers. Cache misses and failures shall continue to obey existing inference concurrency, queue, context, output, retry, and deadline limits. Coalescing shall not create unbounded waiter lists or hide queued load from telemetry. The engine, dispatch, and rule residents shall continue advancing under R1.

**R1a-CON-04 — Completion and races [D].** Every success, failure, cancellation, and shutdown path shall release in-flight bookkeeping. Synchronize lookup/population sufficiently to prevent duplicate owner calls for simultaneously admitted compatible requests in one process. One complete validated response wins an eligible key; racing late responses shall not overwrite a sample already used by a decision. Do not hold a global cache lock across model inference.

**R1a-CON-05 — Degradation [D].** On cache malfunction, use the existing live inference path subject to its admission budget, or record the existing no-action/unavailable fallback if that path cannot run. Never substitute a stale or different citizen's entry. Repeated cache faults shall have a bounded disable/recovery policy with visible status.

**R1a-CON-06 — Backend outage [D].** A compatible unexpired hit may still serve a citizen during an Ollama outage if the pinned identity and request validity remain verifiable. Otherwise it is a miss/fallback. The mayor always follows its uncached backend failure path; citizen cache availability shall never restore mayor operation or bypass the in-world server-room rules.

**R1a-CON-07 — Shared resources [D].** Retain R1's per-role scheduling and bounds. Citizen cache activity shall not change mayor admission permissions or simulated availability. Benchmark any effects on mayor queue latency when both roles share real hardware; this specification does not promise physical resource isolation.

# 10 Provenance, exports, and research integrity

**R1a-LOG-01 — Explicit sources [D].** Every citizen decision shall distinguish `live_ollama`, `cache_hit`, `inflight_shared`, and `fallback` as applicable. Engine replay shall additionally identify replay execution and preserve the original source. If another provider is supported, use its accurate provider label. A cache hit is not a newly generated LLM sample.

**R1a-LOG-02 — Required fields [D].** Extend the versioned R1 decision records and manifest with the following information. References may avoid duplicate payloads only when they resolve inside the export.

| Record | Required information |
| - | - |
| Run manifest | Requested mode, resolved/effective mode, sampling policy, configuration fingerprint, cache/key/storage versions, limits, namespace policy, backend/model identities, and any mid-run cache fault transitions. |
| Decision | Run, citizen, logical decision and sample IDs; source; eligibility/bypass/miss reason; request fingerprint; observation snapshot; originating response/sample and source decision references; current proposal and validation/disposition. |
| Lifecycle | Lookup start/end, owner or waiter relationship, inference scheduling and completion, arrival, timeout, expiry and cancellation in the existing wall-clock/simulation-time/sequence model. |
| Cost | Actual backend attempts and reported token counts/durations when available; zero new generation for a served hit; separately retained source-call cost; unknown values represented as unknown. |
| Store | Population, rejection, expiry, eviction, corruption, write failure, disable/recovery, and generation changes without logging secrets. |

**R1a-LOG-03 — Independent samples [D].** Exports shall retain the relationship between an original generated sample and every reuse. Reused decisions may have different real consequences; they remain distinct decisions but not independent model draws. Dataset preparation shall be able to include/exclude reuse, group by original sample, and identify potential train/evaluation duplication. R1a supplies this provenance; it does not define a full training pipeline.

Record source plan bytes and fingerprint, source generation and transport attempts, complete per-use snapshot and runtime arguments, selected branch, draw revision, authoritative outcome, compatibility tokens, and whether a result is a fresh sample, program reuse, duplicate retrieval, model-selected no-action, delegation or technical fallback. Reused program decisions are separate consequences of one model sample, not independent generations.

**R1a-LOG-04 — No fabricated labels [D].** A cache hit, repeated prompt, missed lookup, short latency, or avoided call shall not automatically become a significance or correctness label for Teach AI What to Ignore. Such labels require a separately defined analysis method. Future outcomes and privileged truth remain separate from the actor's input fields.

**R1a-LOG-05 — Cost accounting [D].** A source inference is charged once even when many decisions reuse it. Track hits, in-flight joins, and fresh generations separately. A successful hit or join may count an avoided application request; it shall not claim exact token, energy, or latency savings that were not measured. Historical source token counts may be used for a clearly labeled estimate, never as observed current token consumption.

**R1a-LOG-06 — Observability [D].** Provide cache status and a concise metric summary through the existing run inspection interface and headless output: eligible/bypassed requests, hits, misses by reason, joined requests, backend calls, failures, evictions, bytes/entries, and latency summaries. Separate citizen and mayor traffic. Mayor cache operations shall remain zero. Privileged cache diagnostics shall not feed actor prompts.

**R1a-LOG-07 — Completeness [D].** Export provenance shall survive cache eviction and deletion. If raw prompts or outputs are omitted by an existing export option, mark exact-reconstruction limits. Cache failure alone may degrade performance; required log failure must remain visible as incomplete evidence under R1.

# 11 Configuration and proposed defaults

Configuration shall be validated before run start and saved in resolved form. Values below are proposed starting points for the implementation plan, not measured capacity claims.

| Setting | Proposed default or rule |
| - | - |
| Standard mode | `off` until practical benefit is qualified |
| Standard sampling policy | `fresh_per_decision` |
| Uncached baseline profile | `off`, with no cache operations or cache coalescing |
| Plan reuse | Explicit pre-run `reuse_valid_plan`; compare `off` and `exact` using the same plan-generation contract |
| Actor/run scope | One LLM citizen in one run; no broader option in R1a |
| Memory capacity | 10,000 entries and 128 MiB of accounted cache storage; whichever limit is reached first |
| Maximum entry size | 256 KiB including its retained identity, payload, and cache metadata |
| Entry TTL | 600 seconds of monotonic wall time for memory entries |
| Eviction | Expired entries first, then least recently used eligible entry; stable tie-breaking |
| Persistence | Response entries are memory-only; process restart starts cold, while R1 logs retain provenance |
| In-flight requests and waiters | Reuse R1's resolved finite inference limits; define explicit finite sublimits within that budget |
| Retry and timeout | Preserve the applicable R1 decision budget; cache failures do not grant extra attempts or time |
| Prewarming | No synthetic/background generation solely to populate the cache |
| Active-run maintenance | No operator mode changes, entry edits, or manual flush |

The implementation shall define whether limits include allocator/index overhead and report measured process memory in addition to accounted cache bytes. It shall not silently accept unlimited values, invalid TTLs, unsupported persistence settings, or forbidden actor scopes. If a proposed numerical default is unsuitable on reference hardware, the plan shall give the reason and a finite replacement.

# 12 Acceptance scenarios

Tests shall verify observable behavior and invariants. Deterministic backend doubles are suitable for identity, race, and failure cases; actual configured Ollama shall also be exercised. Test fixtures shall remain outside the production operator interface and follow `CONSTRICTION.md`.

| Test | Scenario and required result |
| - | - |
| R1a-AT-01 | Warm a citizen entry, then issue an otherwise identical mayor request. Observe a separate uncached mayor backend request and zero mayor cache reads, writes, refreshes, restores, or joins. Repeat for every supported mode and sampling policy and backend outage; an unavailable mayor receives R1 failure handling. Warm an entry only in a policy supporting reuse; off and fresh-per-decision instead demonstrate zero cache operations without synthetic warming. |
| R1a-AT-02 | Submit rule-driver, unknown, missing, and spoofed actor identities. Rule decisions make no inference call; untrusted identity never grants cache access. Reject a configuration attempting mayor or wildcard caching. |
| R1a-AT-03 | Generate and admit one eligible citizen plan, then reuse it at a later ordinary opportunity with permitted changed runtime arguments and unchanged fixed dependencies. Record separate draw/proposal identities, unchanged source bytes, zero new backend attempt on the hit, and intact provenance. Repeating a finalized draw returns its authoritative outcome without lookup or duplicate effects. |
| R1a-AT-04 | Vary one behavior-affecting identity field at a time: model revision, endpoint scope, schema, prompt, message order, memory, observation, allowed action, generation setting, and sample identity. Every incompatible variant misses or bypasses. Unsupported identity is never silently truncated. |
| R1a-AT-05 | Two citizens and two runs send identical visible prompts. They do not share entries or in-flight samples. Reusing the same seed or synthetic citizen ID in another run does not change this. |
| R1a-AT-06 | Verify fresh-per-decision opportunities generate separate samples. Verify reuse-valid-plan opportunities may share a source only under the declared exact dependency and parameter contract. Fresh intent bypasses stored/in-flight samples; retries retain draw identity/seed; supersession effective before action sealing prevents the old draw committing, including after response admission; cache operations do not advance world RNG. Later-received supersession follows the serialized ordering cases in AT-07b and plan Section 5.3. |
| R1a-AT-07 | Populate an eligible proposal, then make its action impossible before application through injury, movement, lost eligibility/resources, or termination. Current validation rejects it without mutation. A retry with the same logical ID and different input is rejected. |
| R1a-AT-08 | Return partial streams, malformed JSON, invalid actions, errors, fallback no-actions, and timeout/cancellation results with no eligible recipient remaining. None enters the usable cache. Verify that a genuine valid model no-action response can be cached. |
| R1a-AT-09 | Attach 20 controlled internal subscriptions to one pending authoritative draw. Exactly one generation and at most one authoritative action result; every subscription has a delivery/detachment outcome. Repeat subscriptions do not multiply retry budgets. Distinct fresh draws and mayor requests never join citizen cache work. This fixture is not population-scaling or practical-benefit evidence. |
| R1a-AT-10 | Cancel or time out individual waiters, including the initiating recipient while another remains eligible; separately fail the upstream request and terminate the run during inference. Remaining recipients retain their lifecycle, valid population follows recipient eligibility, no stuck group remains, and no late result repopulates a closed generation. |
| R1a-AT-11 | Advance a controlled clock, hit entry/byte limits, and submit an oversized entry. Expiry and eviction obey configured rules, all bookkeeping stays bounded, and uncached execution remains valid. |
| R1a-AT-12 | Exercise corrupt entry envelopes, incompatible schemas, changed backend/model identity, wall-clock adjustment, and process restart. Reject unsafe reuse; monotonic TTL is unaffected by wall-clock adjustment. Restart and a new run are cold; prior exports cannot be loaded as a live cache. |
| R1a-AT-13 | Disable the cache for a new run. Observe zero cache reads/writes/restores/joins and unchanged R1 permission/fallback behavior. Simulate a mid-run cache fault and verify a logged bounded degradation, without changing driver assignments or decision cadence. |
| R1a-AT-14 | Pause while live and cached responses complete, resume, and terminate. Results enter the normal event queue and validation path; no action occurs during pause or after termination. Mayor server-room unavailability remains effective even if citizen entries are warm. |
| R1a-AT-15 | Replay a completed run after removing its disposable cache and disconnecting Ollama. Recorded responses and lifecycle ordering reproduce the R1 logical state, finances, civic outcome, and terminal reason. Replayed mayor responses come only from the replay subsystem. |
| R1a-AT-16 | Change hidden world truth without changing delivered citizen input, then later deliver evidence through R1 channels. The first change does not leak through response selection; the delivered change affects identity. Privileged diagnostics and later labels stay out of prompts. |
| R1a-AT-17 | Export a run with live generations, hits, joins, rejected proposals, and fallbacks. All provenance references resolve, actual costs are counted once, reused samples are identifiable, and cache eviction does not destroy reconstruction. |
| R1a-AT-18 | Exercise actual Ollama for a citizen miss followed by an eligible hit and a separate mayor call. Capture request counts, supported response fields, model identity, validation, and resulting records. Do not replace this check with a mock-only result. |
| R1a-AT-19 | Run all four performance workload families, independent-citizen population characterization, and the ordinary-workload benefit gate. Report component correctness, practical benefit, behavioral effects and supported capacity separately, including failures and zero reuse. |
| R1a-AT-20 | Inspect production UI/API controls and run the affected R1 regressions. Operators cannot inject cached responses or steer civic actions. Rule residents, dispatch, finances, all removal pathways, partial observability, pause, termination, and headless execution remain valid. |

Every test shall report `PASS`, `FAIL`, or a specific `NOT_RUN` reason, along with configuration, versions, and evidence location. A skipped live-backend or compatibility check is not a passing check.

# 13 Performance evidence and research comparison

**R1a-PER-01 — Reproducible workloads [D].** Publish the hardware, operating system, engine build, Ollama version, model identity, population/mix, decision cadence, prompt/output sizes, concurrency, cache limits, sampling policy, and run duration for four workloads:

1. Use a controlled component fixture for one source insertion and 99 storage reads that do not admit program consumptions. Separately verify at most the configured number of admitted uses, authoritative same-draw outcome retrieval, and independent production decisions. This tests storage/deduplication only. Do not raise production validity/use limits or manufacture timestamp equality as practical-benefit evidence.

2. A unique-request workload with no eligible repeats, measuring overhead without presumed savings.

3. A representative R1 city workload with both resident types, mayor governance, active hazards, dispatch, and structured logging, at the declared R1 reference scale.

4. A burst/failure workload exercising concurrency, bounded waiting, cache faults, and backend outage.

**R1a-PER-02 — Measures [D].** Compare `off`, cold `exact`, and warm eligible `exact` runs. Keep source workload and generation settings comparable and identify the sampling policy. Report logical decision count, eligible fraction, hit rate with denominator, in-flight joins separately, actual backend attempts, prompt/output token counts when supplied, lookup and end-to-end latency p50/p95, engine throughput, queue depth, process/cache memory, and mayor latency separately.

**R1a-PER-03 — Claims and targets [D].** Controlled duplicate fixtures establish component correctness separately from practical benefit. Qualification of R1a's workload objective requires fewer actual citizen backend attempts and lower total citizen inference cost on declared ordinary independent-citizen workloads against matched cache-off execution, including the unchanged reference population. Count larger or additional generations, retries, invalidation, processing overhead and backend warming. Before qualification freeze the exposure denominator, cost metric, paired seed/replicate aggregation, uncertainty rule, missing/censored-data treatment, finite budgets and pass thresholds. Separately require same-contract application-cache benefit and total benefit against both single-action baselines; retain all failed evidence. No post-result change of statistic, baseline or threshold may convert failure to a pass. Component success, universal cache bypass, skipped opportunities, or synthetic duplicate callers alone do not fulfill the workload objective. No intelligence, political preference or successful-governance threshold is imposed.

The ordinary-city panel shall retain all six A→D, B→D and C→D attempt/inference-cost endpoints. A separate controlled recorded-input panel shall use current-native B, C and D, with four B→D and C→D endpoints, the same 10% attempt and 5% inference-cost reduction targets, paired seed aggregation and familywise 0.05/4 upper-bound rule. It shall reconstruct complete prescribed inputs and authoritative pre-action states, validate and commit each actual generated proposal in an isolated experimental instance using the same domain and lifecycle transitions, and determine activation against its genuine post-action state before discarding world effects. It shall retain experimental identities, costs, consumption and retirement between prescribed opportunities, never copy a baseline action outcome, and label commitments experimental. Its separately bounded allocation and frozen protocol are specified in plan Sections 11.2.1 and 11.4. Passing this conditional attribution panel is necessary but cannot replace any ordinary-city endpoint, capacity test or behavioral report.

**R1a-PER-04 — Behavioral interpretation [D].** Distinguish exact engine replay from a new live run. Faster arrivals and context reuse can change a live city's trajectory. For any experiment using `reuse_valid_plan`, report the number and concentration of reused program samples and compare at least decision-source mix, action distribution, response timing, and civic outcomes against both the same-contract uncached baseline and the single-action baseline. Use multiple declared seeds/replicates when making aggregate behavior claims; do not claim equivalence from one demonstration.

Fresh decisions and authoritative duplicate retrieval are baselines, not evidence of application-cache benefit. `reuse_valid_plan` targets explicitly parameterized work across opportunities with recorded sampling dependence. Unique citizen work and uncached mayor work still require live inference.

# 14 R1 traceability and completion criteria

| R1 baseline | R1a requirements | Principal evidence |
| - | - | - |
| RES-01, RES-03, RES-05, RES-11 | SCP, ELG, KEY, MOD | AT-01–AT-06, AT-16 |
| CORE-03, OBS-07–OBS-09 | KEY-01, KEY-07, LOG-02–LOG-04 | AT-04, AT-16–AT-17 |
| CORE-04–CORE-06, REM-05 | FLW, TIM-03–TIM-04, CON-02–CON-04 | AT-03, AT-07, AT-10, AT-14 |
| CORE-07, TECH-04–TECH-05, NFR-05 | CON, STO, PER | AT-08–AT-13, AT-19 |
| SRV-05–SRV-07 | ELG-02, CON-06–CON-07 | AT-01, AT-14 |
| CORE-08, NFR-02 | TIM-05, LOG | AT-15, AT-17 |
| OPS-01, OPS-03–OPS-06 | MOD-03–MOD-04, STO-05 | AT-13, AT-20 |
| TECH-01–TECH-03, TECH-08 | SCP-01, KEY, FLW | AT-18, AT-20 |
| LOG-01–LOG-08, NFR-04 | LOG, PER | AT-17–AT-19 |

Group abbreviations in this table refer to the corresponding `R1a-` requirement prefixes.

R1a is complete when the required native component and configurations are implemented; mayor exclusion is verified at the cache boundary; all acceptance scenarios pass in their stated environments; affected R1 behavior remains valid; and the following deliverables are available:

- A current-branch implementation plan mapping every requirement to components and acceptance evidence, with resolved defaults and a model-identity race strategy.

- Integrated citizen cache behavior, uncached mayor routing, bounded memory storage/coalescing, a cold-start lifecycle, and explicit failure handling.

- Versioned configuration and record schemas, operator/setup documentation, cache lifecycle documentation, and clear research sampling guidance.

- Verification results distinguishing controlled doubles from actual Ollama execution, plus reproducible performance evidence and remaining workload limits.

- A complete replayable export containing source/reuse relationships and no hidden-truth leakage into actor inputs.

R1a implementation completion and R1 integration acceptance shall be reported separately if the R1 baseline is still under development. Passing R1a cache checks alone does not establish acceptance of the full city simulation.

# 15 Technical references

The following references describe backend interfaces; the requirements above are AI Autonomy design decisions.

- [AI Autonomy R1](https://github.com/albus-xiao-03/ai-autonomy/blob/main/specs/R1.md): simulation, actor, replay, logging, and operator-control baseline.

- [AI Autonomy development rules](https://github.com/albus-xiao-03/ai-autonomy/blob/main/CONSTRICTION.md): repository operations, temporary verification, and shallow project organization.

- [Ollama generate API](https://docs.ollama.com/api/generate): generation inputs, completion information, and reported durations/token counts.

- [Ollama chat API](https://docs.ollama.com/api/chat): ordered chat messages, optional tool/schema configuration, and response metadata.

- [Ollama model listing API](https://docs.ollama.com/api/tags): model listing and digest information.

Backend support varies by installed version and selected model. The implementation shall verify the fields actually available in its pinned environment and represent unavailable metrics or identity information explicitly. Model residency controls such as `keep_alive` do not establish application response-cache eligibility.
