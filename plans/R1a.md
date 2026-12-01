# R1a implementation and refactor plan — replacement proposal

Date: 2026-11-30 (client date)

Status: Proposed, not approved for implementation. This revision authorizes no implementation, refactoring, installation, configuration change, service operation, or live workload. Approval of R1 does not approve R1a, the specification amendments below, or a start call.

Sources: [R1 requirements](../specs/R1.md), [R1a revision 1](../specs/R1a.md), [approved R1 plan](R1.md), and [development rules](../CONSTRICTION.md). Neither specification nor R1's plan is changed here.

## 1. Objective, baseline, and evidence

R1a must reduce actual LLM work for **LLM-driven citizens** through a native AI Autonomy cache. A working cache with no ordinary production reuse does not meet that objective. The mayor must never read, write, populate, refresh, restore, prewarm, or join work through it. Rule-driven citizens remain independent of inference. Preserve individuality, partial observability, opportunities, permissions, civic/financial/dispatch behavior, provenance, and exact recorded replay. No dependency on another research project is introduced.

The preferred design is a bounded cache of **model-authored contingent citizen plans**, with explicit current-snapshot inputs and exact validity dependencies. This is a proposed specification change, not an interpretation that silently permits dropping timestamps from response keys. It changes the citizen prompt/output and sampling contract. Sections 2 and 3 explain the conflict and exact proposed amendments. Production implementation must wait for those decisions and a separate start instruction; usefulness must then pass an inexpensive feasibility gate before the broader refactor is committed to.

### 1.1 Current-branch baseline

The inspected current HEAD is `babc5fb6d1d670ec40ad199f06188a11875429ea`. The previously reviewed implementation `fdd02b13ed664a15bf50023732367141a8b8a129` and merge `8fef64f78f567aa579b21740fd53f0695315da5e` are historical references. This review inspected current files, not another branch. R1's Git blob is `731bad9a2994d6af258b2f23d9fcd00ab19f662c`; R1a's is `adf34f0128603f0a7c683f9fef0287f7ab5eeb58`.

The actual reference is `boston-cpu-integrated-98r2l/0.10.3`: 100 residents, 98 rule and two LLM, plus the LLM mayor; LLM cadence 120 simulated seconds, expiry 360 simulated seconds, one outstanding decision per actor, one active backend request, eight waiting and eight holding slots, and zero retries. Context is 16,384 tokens, resident/mayor output limits 192/384, temperature zero, eight CPU threads, two observations and zero memory entries. Existing capacity evidence covers 1×, 1.5×, and 2× playback. These are existing qualified settings, not proof of support after this refactor.

[Implementation history](../docs/implementation.md), [R1 acceptance](../docs/r1-acceptance.md), [capacity report](../docs/capacity-r1.md), [machine-readable evidence](../docs/capacity-r1.json), and [earlier capacity work](../docs/capacity-m7a.md) were inspected. The acceptance report records 356 passing cases and all R1 scenarios; none was rerun for this document. The approved R1 plan's statement that implementation has not started is historical. Its unresolved gameplay proposals are not silently reapproved by R1a.

### 1.2 Current implementation facts and consequences

| Inspected component | Current fact | Consequence for this plan |
| --- | --- | --- |
| [observations.py](../ai_autonomy/observations.py), `DecisionInput`, `build_snapshot` | Every complete input includes current `sim_time`; snapshot time and input time must match | Successive ordinary decisions cannot have identical complete inputs |
| [inference.py](../ai_autonomy/inference.py), `_body`, `_opportunity` | Complete input JSON is sent unchanged; next opportunity is strictly later; all retained requests are scanned for busy/queue counts | Exact response reuse is structurally unavailable across ordinary successive decisions; replace historical scans |
| `_opportunity`, `pump`, `ingest`, `_transport` | Queue-full rejection precedes snapshot construction; tasks, attempts and costs belong to requests; ingestion requires a started HTTP attempt | A later cache branch cannot fix admission; transport-free deliveries require new ownership, not fabricated attempts |
| [actions.py](../ai_autonomy/actions.py), `ActionProposal`; [engine.py](../ai_autonomy/engine.py), `_action_handler` | Proposal lacks draw revision; actor/request identity is checked without a current-draw fence | An admitted old response can still act after its draw is canceled or superseded |
| `Engine.transact`, removal evaluation, action handler | Complete world state is copied and hashed; action execution makes another copy | Adding retained histories would increase transaction cost; use bounded active state and incremental commits |
| Engine input history and inference state | External input payloads and request/opportunity records accumulate; pump scans retained requests | Archive payloads once and maintain active indexes; do not bound only cache bytes |
| Snapshot retirement and [audit.py](../ai_autonomy/audit.py) | Completed snapshots are retired; production audit writer does not retain the full history in memory | Do not attribute already-avoided growth to these components; preserve their useful behavior |
| [runtime.py](../ai_autonomy/runtime.py), [scenario.py](../ai_autonomy/scenario.py), [default scenario](../scenarios/boston-default-v1.json) | Strict settings, schema `1.0.0`, no cache settings; current config schema version has a default | Missing cache fields can mean legacy-off only for explicitly recognized legacy input, not arbitrary missing versions |
| [replay.py](../ai_autonomy/replay.py) | Replay injects recorded clock/external inputs; handlers regenerate logical events | Classify event ownership; never inject a derived event and generate it again |
| [exports.py](../ai_autonomy/exports.py), `TrainingDecision`, manifests | Request-owned model attempts, strict v1 records and complete-bundle integrity | Introduce source/draw/delivery relationships, one-owner costs and explicit file-boundary migration |
| [simulation.py](../ai_autonomy/simulation.py), [telemetry.py](../ai_autonomy/telemetry.py), [api.py](../ai_autonomy/api.py), [CLI](../ai_autonomy/__main__.py), [web UI](../web/src/main.ts) | One service composition, per-actor participation, existing inspection/control surfaces | Migrate these callers to one current contract; preserve read-only diagnostics and operator limits |

### 1.3 What the existing requests establish

A read-only aggregation of the three retained accepted capacity runs under `.tmp/integrated-m10-XtIAVmTi/attempt5/runs/` inspected 168 resident prompt records: runs `569b1f9ce7864d21a99755298f314499`, `aa2ab19d3a2840caa602c7651493d793`, and `bf26179d570f412ebc84e5341edc7ebc`. Each citizen in each run has 28 distinct ordered-message inputs and strictly increasing input time. There are **zero exact repeats within citizen/run**, as the construction already predicts.

Of 162 consecutive within-citizen transitions, only 10 preserve every input except time. Allowing time, `self.needs`, and `self.activity` as explicit runtime parameters leaves 27 candidate transitions (per run, resident 100/resident 99: 8/7, 6/5, 1/0 out of 27 each). Checking all earlier same-actor snapshots within the proposed 360-simulated-second horizon finds no additional nonadjacent-only matches. The longest candidate streak is two transitions. These are input-stability candidates, **not hits, executable plans, or measured savings**. Even the generous ceiling is only 27 avoided calls out of 168 for these recorded inputs and this dependency partition, before program size, invalid guards, TTL, and regeneration costs; it is not a ceiling or forecast for future live workloads. Results are uneven across citizens.

No retained artifact demonstrates valid useful plan generation or net benefit. Existing runs end at simulation time 3,360 and do not establish long-duration history bounds. They also use a cold run followed by two runs with a resident backend, so naïve timing comparisons are confounded by warming.

## 2. Useful reuse and the selected computation

### 2.1 Exhaustive current production-path assessment

| Apparent lookup/reuse path | Actual opportunity in current R1 |
| --- | --- |
| New decision for same citizen | Complete timestamp changes: exact whole-response hit is impossible, not merely unlikely |
| Another citizen or run | Forbidden even if messages, seed, or synthetic actor name match |
| Duplicate finalized draw | Authoritative outcome is returned before cache lookup; no incremental saving |
| Duplicate pending caller | One outstanding decision per actor and no independent production caller path; duplicate observer attachment is deduplication, not new workload avoided |
| Retry of failed attempt | Reference has zero retries; a configured retry normally has no admitted successful response to reuse. A late successful response belongs to draw arbitration, not a new opportunity |
| Explicit replacement sample | Must be fresh and supersede the old draw; cannot reuse/join its sample |
| Backend token/KV reuse | Backend behavior, not native application response-cache benefit |

Keep duplicate-result retrieval and bounded observer attachment because authoritative lifecycle correctness needs them. Do not build unused public production interfaces to manufacture 99 hits or 20 callers. Component fixtures exercise internal reducers and stores; they cannot establish reduced citizen workload.

### 2.2 Preferred bounded citizen-plan computation

One source generation receives the **complete fresh citizen snapshot**, including time, identity, current state, observations, memory, known IDs and allowed actions. Instead of only one action, it returns a finite declarative program containing an immediate proposal and guarded proposals for bounded subsequent opportunities. The model authors the choices; the engine interprets only a small versioned data grammar. No host-language code, loops, tools, arbitrary predicates, hidden-state access, or autonomous scheduler is permitted.

The initial proposed grammar permits ordered conditional branches over typed `time`, `self.needs`, and `self.activity` arguments, finite literals, comparison/Boolean operators, permitted action arguments, explicit model-selected `no_action`, and `request_fresh_generation`. It cannot invent targets. Every branch must be structurally within the source action contract; every selected action must also pass the current snapshot and authoritative world validators. Unsupported or ill-typed guards invalidate the program. A well-typed false guard advances to the next branch; if none matches, the mandatory default delegates to fresh generation, not a technical no-action disguised as judgment.

All other input fields are exact fixed dependencies: actor/run, static information, observations and memory including IDs/times/text, known IDs, action definitions, and every remaining personal-state field. New evidence or a change to any fixed field invalidates the plan. The dependency checker compares the complete current input against the complete source input, permitting differences only at explicitly declared typed runtime paths. Unknown input/schema fields invalidate; they are never silently discarded. Health, location, money and permissions are initially fixed dependencies, not generalized variables. Any broader grammar needs an explicit versioned design and renewed benefit/behavior review.

Every scheduled opportunity remains counted at the unchanged cadence and receives an explicit disposition, including busy or unavailable. At **each eligible admitted opportunity**, build a new full snapshot and a new logical decision/draw. Look up the actor's immutable plan artifact and exact fixed-dependency/contract identity. Evaluate it with the complete recorded current snapshot and explicit runtime argument values. Record the selected branch, source sample and result. This is exact artifact retrieval plus a declared parameterized computation, **not approximate matching of whole prompts**. Source-generation fingerprint always includes the full original timestamp and all source input. The draw's immutable input binding covers its complete current snapshot, computation policy and seed; a separate evaluation fingerprint also covers the selected artifact, interpreter version and arguments. Delegation changes the source route under that declared computation, not the draw's bound input. Different effective input requires an explicit valid new-draw transition, never silent rebinding.

Candidate limits: at most three total consumptions including the source action, at most 360 simulated seconds from source snapshot, and 600 monotonic wall seconds in disposable storage; the earliest limit wins. Reserve a consumption on source admission to a current draw, record it once, and do not refund it on later domain rejection. A canceled selection before admission consumes none. Finite per-draw delegation permits at most one plan evaluation followed by normal live admission; a malformed new program follows the existing finite retry/fallback budget. No recursive generation chain, extra opportunity, background refresh, or prewarming is added.

Store artifacts by complete source identity and immutable artifact digest. A bounded per-citizen index selects the first admitted still-applicable artifact for its exact fixed-dependency contract; eviction, exhaustion or invalidation retires that selection. Racing completions cannot overwrite an established sample. An explicit fresh draw bypasses the selection and may populate only an empty or invalidated slot; otherwise its response is live-only. This preserves MOD-04's no-overwrite rule without making cache storage authoritative. Trusted inspection and disposal of closed-run cache resources are allowed outside active runs; exports never provide a live restore path.

A miss generates the immediate action and continuation in **one** model call. It does not add a compiler/summary call ahead of a still-mandatory action call. Count all larger outputs, malformed generations, delegated calls, retries and interpreter processing. If the existing 192-token budget cannot support a useful grammar, the measured alternatives must include the full cost of an explicitly proposed larger limit; do not quietly shrink observations or context. All citizen actions, including civic actions, remain available through live generation. Model-chosen no-action and model-chosen delegation are distinct from technical fallback, expiry or invalid-program rejection.

Reuse intentionally correlates decisions across time. A citizen remains driven by its own model-authored program, but receives fewer independent model generation opportunities. Owner approval of this interpretation of R1 RES-05 is required. Neither temperature zero nor a fixed seed makes that behavioral change disappear.

### 2.3 Alternatives and decision boundary

Exact whole-response caching is rejected as the workload solution on this baseline. Static prompt serialization saves Python work, not LLM work. Cached summaries followed by a fresh action model call might reduce input tokens but add generations and have weak opportunity with memory limit zero; they are not the preferred design. Ollama's internal prompt cache remains separately measured. Cross-citizen sharing, timestamp omission, approximate matching, altered seeds and skipped opportunities are not authorized alternatives.

The contingent-plan proposal is selected for a **bounded feasibility investigation**, not declared feasible. Sections 11–12 require a net-cost gate before broad production integration. If its upper bound or measured result fails, report the workload objective unmet and return the scope decision to the owner. Do not ship an exact-response component and relabel zero ordinary reuse as success.

## 3. Exact proposed specification amendments — unapproved

These are proposed edits for a later owner decision. **Do not apply them to `specs/R1a.md` in this task.** Existing requirements remain the baseline until amended; implementation of the selected plan is blocked on approval of P1–P6 and a separate start call. Unchanged requirement IDs and scenarios remain mandatory. No approval of numerical defaults is inferred.

The conflict is specific: R1a-SCP-03 preserves prompts, KEY-01/02 require complete exact inputs including timestamps, MOD-02 permits only whole-response policies, and PER-03 permits duplicate-only benefit. Together with current opportunity construction these cannot deliver the owner's ordinary-citizen workload objective. The replacement explicitly changes the reusable computation and its sampling, rather than pretending to meet those clauses unchanged.

**P1 — Replace R1a-SCP-02 and R1a-SCP-03; narrow the scheduler exclusion.**

> **R1a-SCP-02 — Required capabilities [D].** R1a shall provide exact source-request identity, exact fixed-dependency matching for bounded citizen-plan reuse, eligibility enforcement, bounded memory storage, expiry and invalidation, deduplicated generation ownership, explicit configuration, fault handling, provenance, metrics, and practical workload-benefit evidence. Cache contents are disposable and run-scoped. Disk persistence and cross-process reuse of live cache entries remain deferred.
>
> **R1a-SCP-03 — Preserve R1 behavior boundaries [D].** Caching shall preserve driver assignments, resident counts, decision opportunity cadence, complete snapshot construction and observation delivery, political rules, mayor authority costs, dispatch independence, and action permissions. The explicitly selected `reuse_valid_plan` policy may change the citizen prompt/output contract to a bounded model-authored declarative plan. Every scheduled opportunity shall remain counted with an explicit disposition; every admitted decision shall evaluate a fresh complete snapshot and undergo ordinary action validation. Reuse may correlate choices across opportunities; that change and faster arrivals shall be observable and replayable. A hit shall not create an extra opportunity.

Replace the exclusion phrase `a general inference scheduler redesign` with:

> unrelated scheduler redesign; refactoring decision, generation, subscription, delivery, transaction and finalization ownership necessary for this feature is permitted

Reason/consequence: permits the required native refactor and a reusable computation, while retaining simulation boundaries. This is the explicit R1 RES-05 interpretation proposal: the LLM response may determine subsequent guarded proposals; every changed delivered observation invalidates that plan and reaches fresh inference. If the owner requires a fresh LLM response at every opportunity, reject this proposal and record the workload objective unresolved; no silent R1 waiver is allowed.

**P2 — Replace R1a-MOD-02, its policy explanation, and the proposed-default paragraph; update matching Section 11 policy rows.**

> **R1a-MOD-02 — Explicit computation and sampling policy [D].** Configuration shall select `fresh_per_decision` or `reuse_valid_plan` independently of mode `off` or `exact`. `fresh_per_decision` retains the single-action contract and a new sample identity for each new opportunity; duplicate submissions use the authoritative decision lifecycle, without a separate whole-response cache. `reuse_valid_plan` generates a bounded citizen plan and may reuse it across opportunities only in `exact` mode. In `off` mode it generates the same plan contract afresh at every opportunity and performs no cache operations. Both policies retain draw identity and seed on transport retry. Explicit fresh intent bypasses stored artifacts and existing sample work; finalized decisions cannot be reopened. Neither policy permits cross-citizen or cross-run sharing. Program reuse intentionally couples choices and is not fresh independent inference.
>
> **Proposed defaults:** Retain `off` plus `fresh_per_decision` until practical benefit is qualified. Experiments explicitly select `reuse_valid_plan`; its cache-off and exact variants use the same generation contract. The unimplemented `reuse_per_context` policy is replaced, not accepted as a silent alias. Any later standard-profile change requires published qualification evidence.

Reason/consequence: removes an unused whole-response capability instead of building a compatibility layer solely for fixtures. MOD-01 and MOD-03–05 keep their mode, lifecycle, fresh-intent and RNG protections. Update the Section 13 concluding paragraph to:

> Fresh decisions and authoritative duplicate retrieval are baselines, not evidence of application-cache benefit. `reuse_valid_plan` targets explicitly parameterized work across opportunities with recorded sampling dependence. Unique citizen work and uncached mayor work still require live inference.

Replace the four policy-related rows in specification Section 11 with these exact rows:

| Setting | Proposed default or rule |
| --- | --- |
| Standard mode | `off` until practical benefit is qualified |
| Standard sampling policy | `fresh_per_decision` |
| Uncached baseline profile | `off`, with no cache operations or cache coalescing |
| Plan reuse | Explicit pre-run `reuse_valid_plan`; compare `off` and `exact` using the same plan-generation contract |

**P3 — Append this applicability rule to Section 5, governing KEY-01–KEY-07 and TIM-01.**

> Source-generation identity shall contain the complete exact model request, including timestamps, observations, memories, identity, generation options and backend contract. Citizen-plan applicability is a separate versioned computation contract: every relevant input must either match its fixed source dependency exactly or be an explicitly declared typed current-snapshot argument. The initial runtime arguments are only time, personal needs and activity. No field is implicitly omitted. Unknown fields, unsupported arguments or invalid guards invalidate reuse. Each use records the complete current input, source artifact and evaluated arguments. Changes outside declared runtime arguments prevent reuse. This exception permits parameterized plan evaluation only; it does not authorize approximate whole-response matching or hidden-state selection.

Replace the KEY-01 identity table's Sampling row with:

| Identity group | Required content |
| --- | --- |
| Sampling | Logical decision and draw identity, actual effective seed, computation-policy version, and explicit fresh intent. Reuse additionally records the source artifact/sample and the exact fixed-dependency plus typed-runtime-input contract. New decisions remain distinct even when they use one source program. |

Reason/consequence: explicitly changes TIM-01's treatment of specified personal-state fields and the KEY sampling row. Source canonicalization and all visibility/integrity protections remain exact.

**P4 — Append to FLW-01–FLW-03 and replace CON-02.**

> A validated reusable response may contain a finite declarative citizen plan, never executable host code or applied effects. Separate decision admission, backend-generation capacity and result-delivery capacity. Each use creates a distinct current-draw proposal, records its source and branch, and passes authoritative draw fencing and current-state validation before effects. New programs must pass structural validation and source-snapshot permissions before population; later uses must satisfy the declared validity contract. Invalid or exhausted plans require normal bounded live admission, not suppressed decisions.
>
> **R1a-CON-02 — Subscription and draw lifecycles [D].** A subscription is an observer of an authoritative draw, not an independent decision. Detaching or timing out a subscriber shall not finalize or cancel a valid draw. Canceling, expiring or superseding the authoritative draw shall revoke all its deliveries, including queued actions. A generation may continue only for other eligible authoritative work. Retry budgets belong to draws and shall not multiply with subscriptions.

Reason/consequence: removes ambiguous waiter authority. CON-01 and CON-03–07 continue to require one compatible owner, bounded cleanup, concurrency, fairness and mayor exclusion; Section 5 below supplies their precise semantics.

**P5 — Add to LOG-02/03 and replace PER-03.**

> Record source plan bytes and fingerprint, source generation and transport attempts, complete per-use snapshot and runtime arguments, selected branch, draw revision, authoritative outcome, compatibility tokens, and whether a result is a fresh sample, program reuse, duplicate retrieval, model-selected no-action, delegation or technical fallback. Reused program decisions are separate consequences of one model sample, not independent generations.
>
> **R1a-PER-03 — Claims and targets [D].** Controlled duplicate fixtures establish component correctness separately from practical benefit. Qualification of R1a's workload objective requires fewer actual citizen backend attempts and lower total citizen inference cost on declared ordinary independent-citizen workloads against matched cache-off execution, including the unchanged reference population. Count larger or additional generations, retries, invalidation, processing overhead and backend warming. Fix finite resource and benefit criteria before qualification and retain failed evidence. Component success, universal cache bypass, skipped opportunities, or synthetic duplicate callers alone do not fulfill the workload objective. No intelligence, political preference or successful-governance threshold is imposed.

Reason/consequence: raises the release bar from a contrived duplicate demonstration to the stated purpose. Replace PER-04's sentence beginning "For any experiment using `reuse_per_context`" with:

> For any experiment using `reuse_valid_plan`, report the number and concentration of reused program samples and compare at least decision-source mix, action distribution, response timing, and civic outcomes against both the same-contract uncached baseline and the single-action baseline.

**P6 — Replace only the conflicting acceptance/workload text, preserving all scenario IDs.**

> **R1a-AT-03:** Generate and admit one eligible citizen plan, then reuse it at a later ordinary opportunity with permitted changed runtime arguments and unchanged fixed dependencies. Record separate draw/proposal identities, unchanged source bytes, zero new backend attempt on the hit, and intact provenance. Repeating a finalized draw returns its authoritative outcome without lookup or duplicate effects.
>
> **R1a-AT-06:** Verify fresh-per-decision opportunities generate separate samples. Verify reuse-valid-plan opportunities may share a source only under the declared exact dependency and parameter contract. Fresh intent bypasses stored/in-flight samples; retries retain draw identity/seed; superseded draws cannot commit, including after response admission; cache operations do not advance world RNG.
>
> **R1a-AT-09:** Attach 20 controlled internal subscriptions to one pending authoritative draw. Exactly one generation and at most one authoritative action result; every subscription has a delivery/detachment outcome. Repeat subscriptions do not multiply retry budgets. Distinct fresh draws and mayor requests never join citizen cache work. This fixture is not population-scaling or practical-benefit evidence.
>
> **R1a-AT-19:** Run all four performance workload families, independent-citizen population characterization, and the ordinary-workload benefit gate. Report component correctness, practical benefit, behavioral effects and supported capacity separately, including failures and zero reuse.
>
> **PER-01 workload 1:** Use a controlled component fixture for one source insertion and 99 storage reads that do not admit program consumptions. Separately verify at most the configured number of admitted uses, authoritative same-draw outcome retrieval, and independent production decisions. This tests storage/deduplication only. Do not raise production validity/use limits or manufacture timestamp equality as practical-benefit evidence.

AT-01/02/04/05/07/08/10–18/20 retain their protections; references to cached proposals include validated programs and per-use proposals, with the additional subcases in Section 13. Add to AT-01: "Warm an entry only in a policy supporting reuse; off and fresh-per-decision instead demonstrate zero cache operations without synthetic warming." No test passes merely because its required capability has been proposed for amendment. Publish acceptance against the eventual approved revision, with this revision's changed clauses explicitly traceable.

## 4. Preferred architecture and migration

Use one current native contract, shared by live execution and replay reducers. The mayor routes from trusted actor identity directly to uncached generation before any citizen-cache capability or key is constructed. The citizen boundary independently checks engine-owned run/actor/driver scope. Rule decisions bypass the entire inference coordinator. Configuration cannot widen scope; missing/spoofed identity is rejected. Shared HTTP connections and a shared daemon do not imply shared samples.

Freeze source identity from the actual emitted `/api/chat` body: ordered system/user messages, complete input JSON, dynamic action/program output schema, `stream=False`, `think=False`, context/output limits, temperature, seed, thread option and every supported output-affecting field, together with resolved model/template/default and parser/interpreter versions. Keep exact text, array order, numeric distinctions and absent/null/explicit values; canonical object ordering alone is harmless. Record transport/residency options such as current `keep_alive=10m` separately where they do not affect the sample. Unknown multimodal/tool/continuation inputs require a complete supported identity or an explicit uncached bypass. Preserve the current effective seed read without advancing the world RNG; no seed fixing or input truncation to obtain hits.

Keep a shallow package with focused responsibilities; these are proposed ownership boundaries, not inviolable filenames:

| Component | Sole responsibility and migration |
| --- | --- |
| `decisions.py` | Opportunity admission, decision/draw reducers, deadlines, supersession, authoritative finalization; replaces request-owned lifecycle in `InferenceService` |
| `generation.py` and `ollama.py` | Finite fair generation broker and actual transport respectively; replace request-keyed pump/tasks and transport-shaped result admission |
| `citizen_plans.py` | Versioned finite grammar, exact dependency validation, pure evaluation and current-snapshot proposal construction |
| `citizen_cache.py` | Disposable immutable artifact store, TTL/LRU/byte accounting, selection reservations and fault state; no action authority or transport retry policy |
| `history.py`, existing audit/export modules | Immutable payload storage and durable identity/source/outcome lookup; extend the existing authoritative journal rather than create a second history authority |
| Existing engine/actions/observations | Fresh snapshots, phase ordering, transaction and commit fencing, domain validation/effects; refactor transaction ownership as Section 9 requires |

Composition in `simulation.py` creates the coordinator, broker, citizen store, history and transport once. The CLI/live driver submits opportunities and consumes owner-thread ingress facts through that composition. Replay supplies recorded facts to the same reducers with no live store or transport. API/UI and telemetry consume read-only projections. Migrate all production call sites in one build; remove the old `InferenceService` state machine rather than keep an adapter around it.

Replace/remove `_opportunity`'s historical request scans and queue-before-snapshot rejection; request-owned `attempts`/completion/cost fields; request-ID-keyed transport tasks and holding messages; `ingest`'s mandatory started-attempt assumption; `_retry_or_fallback` and `_finish` ownership tied to one caller; terminal full-history scans; and `_action_outcome`'s too-late cancellation guard. Replace the old proposal identity contract with decision ID plus draw revision/source eligibility. Keep pure model parsing, snapshot permission and domain validation logic where correct, rewriting callers to the one contract. No fake HTTP-start events for hits, legacy/current runtime forks, duplicate state machines, or unused multi-caller public API.

## 5. Ownership, transitions, cancellation, and commit fencing

### 5.1 Authoritative objects

| Object / owner | Identity and transitions | Authority, costs and retention |
| --- | --- | --- |
| Opportunity / scheduler | `(run, actor, cadence sequence)`; due → admitted, busy, bounded-wait, unavailable or technical loss | Never created by a hit. Every denominator/disposition retained |
| Logical decision / coordinator | Stable decision ID and snapshot reference; open → finalized or canceled/expired | One authoritative outcome, deadline and active draw revision; no reopening after finalization |
| Draw / coordinator | `(decision, revision)` plus complete input/computation identity and seed; created → selecting/waiting → result-admitted → queued → committed/rejected, or superseded/canceled/expired | Owns retry budget and current-source eligibility; new draw cannot extend decision deadline or reset budget |
| Generation / broker | Generation ID; queued → attempting → completed/failed/draining/canceled | Owns one backend computation and eligible draw beneficiary set, never subscriber handles; requests with explicit fresh intent cannot join another draw |
| Transport attempt / transport | `(generation, attempt)`; start → response/error/timeout/cancel acknowledgment | Only actual HTTP creates an attempt and incurs recorded backend cost; remote timeout/cancel does not prove backend non-execution |
| Subscription / coordinator observer registry | `(draw, subscriber)`; attached → notified/detached/timed-out | Observer interest only, no retry, action or finalization authority; repeated attachment idempotent |
| Recipient delivery / coordinator | `(draw, delivery)` with source ID, revision, compatibility token, full proposal/current-input refs; reserved → admitted → queued → consumed/revoked | One proposal delivery per active draw; bounded result ticket; subscription notifications reference it without duplicating actions |
| Proposal and outcome / engine commit boundary | Decision, draw revision, delivery, source token, proposal digest | Validate current draw before domain effects or logical identity consumption; journal one outcome and release active state |

For ordinary production, a new citizen decision can reuse a **completed applicable plan**. A draw with live generation can have completion observers; reattachment/recovery does not launch more work. With one outstanding decision per citizen and no cross-citizen sharing, there is no separate ordinary cross-draw in-flight reuse opportunity. The broker nevertheless owns its beneficiary set correctly; it does not infer new work from subscriber count. This is lifecycle correctness, not a claimed population benefit.

### 5.2 Separate cancellation operations

| Operation | Before completion | After response / before action commit |
| --- | --- | --- |
| `detach_subscription` or observer timeout | Remove only that observer; authoritative draw and generation continue if valid, even with zero observers | Prevent that observer notification; do not revoke the draw's delivery or finalize it |
| Authoritative draw cancel/expiry | Revoke revision, all its deliveries and source eligibility; remove generation beneficiary and terminalize the logical decision. Only atomic supersession keeps a decision open with a replacement draw | Queued proposal becomes obsolete at commit; attached observers are notified, detached observers may retrieve the durable canceled outcome; no effect |
| Supersede draw A with B | Atomically revoke A and allocate B under same decision/deadline/remaining budget; B is fresh | A's already-admitted/queued result is fenced; B retains its unconsumed logical action identity |
| Cancel generation | Broker cancellation only when no eligible authoritative beneficiaries remain, or run/backend failure requires it | Late callback cannot resurrect a draw or populate cache; preserve actual attempt cost and uncertainty |
| Terminate run | Close decision/source namespaces, cancel/drain transport, revoke all result tickets | No further action or usable population; retain terminal audit and late-result accounting |

Retry budgets belong to authoritative draws under the decision's inherited cap. A broker attempt charges each participating draw's retry exposure once, not once per subscriber; a retry proceeds only for beneficiaries still eligible with remaining budget. Joining/reattaching never creates budget. Do not create separate replacement generations for observers. A valid response racing a retry is admitted at most once by current-draw arbitration; subsequent responses are cost-bearing late duplicates, not fresh sample evidence.

### 5.3 Effect-commit fence and the A/B race

Every scheduled inference proposal carries decision ID, draw revision, delivery ID and source/compatibility token through pause and event scheduling. First resolve exact duplicate submissions against durable delivery identity and proposal fingerprint: return that delivery's recorded disposition without effects; reject fingerprint conflicts. An explicit decision-result query returns the decision's final outcome, whereas a stale A delivery query returns A's obsolete disposition, never substitutes B's action result. For a new effect attempt, at the **same authoritative transaction that would apply the effect**, check run active, decision open, current draw equals proposal draw, delivery admitted/not revoked, simulated deadline valid under the existing phase contract, source eligible for its declared live/reuse route, and input/proposal identity consistent. Only then run current-state action validation and consume the logical decision identity.

If A queued an action and B superseded it, A fails the revision check even if A's event executes first. Record `obsolete_delivery` against A's delivery; do **not** write a final action result under B's decision key or mark B consumed. B may subsequently commit once. Repeating A yields the same obsolete-delivery disposition; repeating a finalized decision returns its durable authoritative outcome. Domain-invalid current B follows the ordinary rejection policy; this is different from obsolete A.

Cancellation uses the same revocation check. Removing queue nodes is an optimization, never the safety mechanism. Cache TTL/eviction after valid source admission does not revoke an already-admitted proposal. Backend/model compatibility invalidation or detected source corruption does revoke affected queued proposals; a mere cache write fault does not. Relevant invalidations update the authoritative source token, so callbacks cannot evade the fence. Pause suspends effects, not these revocations. Successful civic removal still terminates immediately under R1's established event/deadline ordering; no cache-specific civic settlement is introduced.

## 6. Capacity, delivery, and atomic fault disablement

### 6.1 Three finite capacities

1. **Decision capacity:** one outstanding decision per actor, explicit total equal to admitted LLM population plus mayor, with a proposed population ceiling of 100 LLM citizens for characterization. Actor validity and a fresh snapshot precede cache selection; a full backend queue is not grounds to skip looking for a valid plan. Bound full-snapshot bytes and waiting decisions; busy/expired opportunities remain in metrics.
2. **Generation capacity:** retain one active HTTP attempt and eight queued generations initially. One waiting position is reserved for the mayor. Alternate eligible mayor/citizen work at dispatch, preserving the mayor's bounded access; do not let citizen hits monopolize the owner loop. Each generation reserves one completion-body budget before starting. The 2 MiB body pool reserves one 256 KiB position exclusively for mayor work; citizens may occupy at most the other seven positions. That reservation persists through generation, holding and delivery until release. Hits consume no generation slot or queue position.
3. **Delivery capacity:** eight admitted/queued result tickets initially, with one reserved for mayor and one for citizen work, plus a finite per-loop delivery quantum. Tickets remain occupied through pause and until commit/revocation, not merely until an action enters the event heap. Store immutable bodies once; tickets carry references. Bound bytes per body, aggregate body bytes, subscription notifications and selected-hit reservations. A shared source does not permit an unbounded fanout buffer.

On full delivery capacity, leave the decision in a bounded wait state without materializing repeated proposals; revalidate before selecting/admitting when a ticket becomes free. No bypass of the cap, synchronous effect, or technical loss hidden as no-action. Simulated expiry still applies; wall queue/transport deadlines remain separately recorded. Acquire reservations in a fixed order and release exactly once on every completion, cancellation, disable or terminal path. The mayor can use its reserved completion/delivery capacity even when citizen buffers are full. No active request is preempted solely to serve a hit.

A response whose cache envelope exceeds the entry limit may still be delivered uncached if it fits the separate transport-body and delivery bounds. A transport response exceeding its body bound is explicitly rejected with finite cleanup; uncached fallback never permits an unbounded response buffer.

A warm eligible citizen hit must progress while the mayor occupies the sole backend slot, provided a citizen delivery ticket is available. A full backend queue affects only new generations. A full result buffer can delay both hits and completed live results within the declared bounded pools. Under saturation, continue city physics, rule decisions, hazards and civic timers; do not globally pause simulation to wait for inference. New supported playback/population claims require Section 11's per-actor participation criteria.

### 6.2 Atomic transition to cache-disabled

Proposed threshold: three consecutive internal cache failures, reset by a successful cache operation, disable caching for the remainder of the run. Integrity failures invalidate the affected source immediately even before this threshold. Audit failure is a distinct R1 incomplete-record failure, not silently treated as a cache fault.

The coordinator performs one serialized `enabled → disabled` transition: increment cache generation, close read/join/population admission, revoke unadmitted selections, mark existing broker groups `draining`, and detach disposable store ownership. No subsequent callback may read, join, populate or recreate that namespace. Record the reason, affected source/draw IDs, reservation dispositions and transition sequence.

| Work at transition | Required disposition |
| --- | --- |
| Queued or running live generation, including several observers | Keep its one broker owner and valid draw beneficiaries; drain once through uncached result admission. No replacement request per observer |
| Successful live response whose cache write fails | Preserve valid source bytes, source generation/cost and authoritative delivery; report write failure separately |
| Selected hit not yet admitted | Revoke selection and release its reservation. Reenter uncached generation admission at most once per still-valid draw, with original budget/deadline; observers do not create requests |
| Already admitted hit or partially delivered group | Preserve admitted immutable source deliveries if identity/integrity is sound. Revoke only unadmitted selections; notify observers from the one outcome. Do not reexecute already committed recipients |
| Corrupt source or lost backend compatibility | Separately revoke all affected uncommitted source tokens, including admitted/queued deliveries; commit fence rejects them. Already committed history remains factual |
| Reservations / late callbacks | Every reservation has one owner and release flag. Draining live groups retain required reservations until resolved; unused hit/store reservations release during transition. Accept only matching live-group callbacks for accounting/delivery, never for cache writes; reject retired callback tokens |

An in-progress group with multiple eligible authoritative beneficiaries, if introduced by a future approved contract, may continue only for those beneficiaries. Current same-draw subscribers are never such separate beneficiaries. Repeated disable calls are idempotent. Disabling storage is not a blanket cancellation of valid live inference, and disabling reuse must not manufacture a retry storm.

## 7. Backend compatibility and deployment proposal

### 7.1 Pinned-source findings and supported route

Existing qualification used Linux x86_64, CPU-only Ollama **0.40.19**, `qwen3:0.6b` Q4_K_M with digest `7df6b6e09427a769808717c0a93cadc4ae99ed4eb8bf5ca557c90846becea435`, and `LLAMA_ARG_CACHE_RAM=2048`. This daemon-level prompt-cache bound followed a retained OOM failure at a larger setting. Preserve it, 16,384-token request context, eight threads, one active generation and existing finite queue limits unless separately measured and versioned. Prompt-cache size is not total RSS.

Inspection of pinned source supports a stronger proposal than tag polling: [manifest/paths.go](https://github.com/ollama/ollama/blob/v0.40.19/manifest/paths.go) recognizes full `sha256-<64 hex>` manifest references and resolves blob-backed manifests; [server/routes.go](https://github.com/ollama/ollama/blob/v0.40.19/server/routes.go) distinguishes full references in chat model resolution. However, [server/images.go](https://github.com/ollama/ollama/blob/v0.40.19/server/images.go) loads referenced layer/config/template files. A digest selector alone does **not** prevent mutation of those bytes. Startup also performs storage maintenance, so successful operation with a read-only model snapshot is not established merely by reading these sources.

**Preferred supported proposal:** one operator-managed Linux daemon, using an exact full-manifest selector and a prepared, OS-protected immutable model snapshot, plus independently observable process incarnation. Reconfigure/restart the existing daemon **in place during later authorized maintenance**; do not add a second citizen daemon or compatibility proxy. Mayor and citizens share that daemon and its model residency; mayor application-cache traffic remains zero. This is a concrete design awaiting deployment verification, not demonstrated runtime feasibility.

| Concern | Proposed contract |
| --- | --- |
| Platform/facilities | Linux x86_64, pinned executable, nonprivileged service account, filesystem permissions/read-only bind mount, distinct writable runtime/scratch location, readable service/proc identity, operator-controlled maintenance |
| Startup/shutdown/restart | Existing operator/service supervisor owns daemon lifecycle. Python attaches/verifies; it never silently starts another model process. Service definition records exact executable/options/environment and model snapshot |
| Preventing mutation | Unprivileged daemon has read-only manifest and all referenced layers/templates/config; filesystem enforcement denies mutating API writes. Do not assume Ollama has path-level management authorization. Restrict local service access with OS/network policy; trusted maintenance closes the epoch and stops the daemon before modifying the snapshot. No owner-writable alternate model path; trusted root is outside the threat boundary |
| Binding requests | Use verified full manifest reference, verify referenced bytes and effective template/options once within enforced immutable storage, pin supported request/response contract. `/api/tags` digest listing is corroboration only |
| Incarnation into Python | Verify service identity plus host boot ID, PID and process start time, executable/environment fingerprints and immutable snapshot identity. Read from trusted local OS/service metadata; record verification/failure as external facts. Process identity is not inferred from HTTP health |
| Maintenance/verification failure | Close compatibility epoch before mutation/restart; cancel or invalidate affected reuse sources and queued actions. Unverifiable endpoints may continue ordinary live inference with explicit uncertainty, but cannot read/join/populate reusable plans. No qualification pass for universal bypass |
| Resources | One existing runner, no duplicate model/context allocation. Count snapshot disk use, page cache, Python store/history/index memory and observer overhead separately. Do not claim read-only mapping is free memory |

Process restart between request admission and completion invalidates reuse eligibility even when the tag/digest is unchanged. Close and revoke affected verified-epoch source tokens on a detected change or lost verification; do not relabel their queued reused actions as live. A new direct-live request admitted while identity is unverified may follow R1's ordinary response validation with an explicitly live-only, non-reusable source token and uncertainty recorded. A detected backend change during that generation rejects its response under the remaining retry/fallback budget. A selected cached source whose epoch becomes unverified cannot commit. HTTP unavailability may permit an otherwise valid citizen plan only while the same running incarnation and immutable snapshot remain positively verified. Daemon exit/restart or lost verification closes that epoch. Citizen reuse cannot restore mayor/server availability or bypass R1 terminal rules.

### 7.2 Alternatives and unresolved deployment gate

| Option | Assessment |
| --- | --- |
| Existing unmanaged tag daemon with periodic digest polling | Rejected for cache qualification: misses tag A→B→A and file mutation between checks |
| One existing daemon, immutable full reference plus protected model bytes | Preferred: avoids extra model memory and proxy; requires proving pinned startup/runtime storage behavior and trusted incarnation observation |
| Second dedicated citizen daemon/container | Rejected by default: duplicates residency/context/prompt-cache resources on the 11.24 GiB reference host; isolation alone does not prove byte immutability |
| HTTP compatibility proxy | Rejected: adds lifecycle/service ownership and cannot itself prevent direct file mutation; no demonstrated need |
| Unsupported/remote backend | Live-capable where R1 supports it, but cache-ineligible until an equivalent verifiable contract is approved |

A bounded future deployment probe must demonstrate full-reference chat, read-only startup, writable scratch separation, denied model mutation, restart detection, request/completion races and preserved memory controls. If pinned Ollama requires writable authoritative model files or reliable incarnation metadata is unavailable, this route is an **unresolved blocker**, not permission to weaken identity. Bring an alternative with measured cost to the owner. No such probe, service change or live request is authorized by this planning task.

## 8. Configuration, provenance, replay, and controls

### 8.1 One current internal model; version-specific input migration

Introduce an explicit new run/config/event/export schema family, proposed `2.0.0`, with mandatory cache mode, computation policy, limits, dependency/interpreter versions, fault behavior and backend identity policy. Omitted fields in a new version are errors. Reject unknown versions, inconsistent policy/mode fields, unsupported persistence, unlimited bounds, forbidden scopes and the replaced `reuse_per_context` name; never silently fall back to off for malformed new data.

Recognize only documented legacy `1.0.0` records and explicitly enumerated legacy file forms already emitted by R1. A missing version is accepted only if an exact documented legacy file envelope identifies that format; otherwise reject it. A pure file-input migration validates the complete legacy record, assigns explicit off/fresh settings, records source schema/hash, and normalizes once into the current internal model. No legacy runtime coordinator or response adapter persists.

A legacy export bundle must have a coherent manifest, file hashes and consistent known record versions. Missing/ mixed/incomplete bundles are rejected for exact replay or clearly marked incomplete for permitted analysis; do not repair them by inventing defaults or source relationships. Historical exact R1 replay retains the existing matching-original-build requirement. Importing legacy configuration/analysis does not promise identical old execution in the new engine. New exact replay uses the new matching source build and complete new source graph. Exports never restore a live response cache.

### 8.2 Records and cost ownership

Extend existing audit/export schemas with opportunity, decision, draw revision, source plan/sample/generation, actual attempt, delivery, branch, source-admission and outcome references. Retain immutable raw source request/response once, complete per-use snapshots/arguments, validation reasons, compatibility evidence, cache clock observations and policy versions. Distinguish live generation, program reuse, observer notification, authoritative duplicate retrieval, explicit model no-action, delegation, invalid model choice, expiry, cancellation and technical fallback.

Only actual transport attempts incur backend counts/tokens/durations; charge source cost once regardless of reuses or observers. Unknown backend metrics remain null/unknown, not the current parser's default zero. A hit has zero **new** backend generation, separately linked to historical source cost. Timed-out attempts may have run remotely; disclose uncertainty rather than claim exactly-once remote generation or precise energy savings. No hit/miss or political outcome becomes a correctness/significance training label.

Read-only API/headless/UI summaries expose eligibility, miss reasons, plan use/concentration, queues, result tickets, faults, compatibility state and per-role/actor participation. Keep these diagnostics outside prompts. No runtime operator action to edit/flush/populate cache, replace a sample, steer civic behavior or alter policy. Fresh intent is internal or preconfigured only.

### 8.3 Replay event ownership

Live external effects produce facts; the coordinator/engine reducer is the sole author of deterministic transitions. Replay feeds only recorded external facts and clock boundaries once, then compares regenerated transitions/audit. It does not execute HTTP, read a live cache, consult today's monotonic clock, or inject derived events as additional inputs.

| Category | Examples | Live author / replay responsibility |
| --- | --- | --- |
| Nondeterministic external facts | Actual transport start/response bytes/error/timeout/cancel acknowledgment, wall arrival/queue timeout observation, backend incarnation verification/loss, cache clock observation, storage read/write/corruption failure, operator inputs permitted by R1 | Adapters record fact with ingress sequence and phase before reducer consumption; replay injects exactly once with original values and payload references |
| Source selection facts at external storage boundary | Selected artifact ID/digest and retrieval result, including unavailable/corrupt payload; selected source bytes retained in authoritative history | Live cache adapter records retrieval outcome. Replay supplies recorded outcome from history, never searches today's store; reducer verifies eligibility against recorded current draw/dependencies |
| Deterministic transitions | Opportunity admission, draw revision/supersession/cancel, reservation ownership, compatible join/dedup, TTL eligibility using recorded clock observations, LRU eviction selection, failure-count disablement, source admission, branch evaluation, action fence/finalization | Same versioned reducer live/replay; bounded logical store metadata may reproduce selection/eviction bookkeeping without an actual payload cache. Do not inject these again |
| Derived audit events and metrics | Hit/miss/eviction/disabled events, proposal/outcome, released ticket, cost/source graph projections, summaries | Emit once from those transitions; compare with recorded journal, not replay as commands |

An eviction's deterministic victim comes from recorded accesses, entry metadata, capacities and recorded clock facts; a physical storage failure is a separate external fact. Supersession from a deterministic configured experiment is regenerated; if an allowed external experiment command caused it, inject that command once instead. Neither form permits an operator steering API. Source admission and partial delivery use recorded ingress order and finite tickets, so replay never races present wall time. Analysis-only replay metadata remains outside compared logical events.

Exact replay cases must cover: TTL expiry before selection and after admission; LRU/byte eviction; failure threshold disablement; A→B supersession after admission; successful source admission followed by cache-write failure; and disable/cancel after only some subscriber notifications. Replay each with no live cache/backend and deliberately different wall timing; compare event ordering, source/outcome graph, state roots, finances, civic outcome and terminal reason. Missing raw sources prohibit an exact-reconstruction claim.

## 9. Authoritative history and transaction refactor

Bounding disposable storage does not bound identity/outcome/source history. Retain every required decision/draw binding, final disposition and source relationship for idempotency/replay; do not delete them because the cache expires.

**Active work:** maintain indexes by actor/current draw, role-ready queue, generation, delivery and deadline heap. Scheduling and cancellation inspect active indexes, not all historical requests. Archive completed opportunities/draws; retain bounded active references until the durable outcome is committed. Use a monotonic ingress counter instead of `len(engine.inputs)` and an ever-growing in-memory list of external payloads. Preserve snapshot retirement.

**Authoritative history:** store canonical requests, snapshots, responses and programs once as immutable content-addressed payloads in the existing audit/export storage. Journal references and an append-only history commitment retain identity and outcome. A disk-backed derived index (proposed standard-library SQLite) maps run/decision/draw IDs to fingerprints, outcomes and source offsets; its RAM page cache is bounded. It is rebuildable from committed audit records, not a second authority. A lookup must catch up through the committed sequence before reporting absence; missing/corrupt index state cannot authorize a second effect. Duplicate-result retrieval uses this index/history, never the disposable cache. Keep omission/completeness flags for analysis exports; live authoritative records needed for idempotency cannot be omitted.

**Transactions:** replace complete-world deep copies and repeated full-state hashing with copy-on-write entity/chunk updates and a transaction write set. Domain handlers, immediate removal evaluation and action rejection use the same transaction/read-view contract and savepoints; no nested full-world copy or legacy mutation branch. An incremental versioned canonical state commitment covers changed chunks plus the append-only history root. Construct the history commitment over canonical payload/identity/outcome records excluding the audit commit envelope and its state-root field, then put the resulting state root into that envelope; hashing is acyclic. Full materialization/hash checks at verification points prove equivalence; this is not a new live checkpoint/resume feature. All domain writers migrate, including financial/civic/dispatch effects, so commit and rollback semantics stay coherent.

Before publishing a new state root: stage immutable payloads durably, commit the audit batch/root, then publish the authoritative state and advance the derived index. Fail closed on required journal failure; an uncommitted blob/index row cannot authorize an action. A crash does not imply supported live resume. Replay and exports ignore uncommitted artifacts and can rebuild indexes from committed history. Update state-digest schema/build, retaining old matching-build replay instead of a parallel old engine.

Historical observations/entity history may also grow; archive them with actor-visible query indexes while preserving all required visibility/memory semantics. Do not change the current observation/memory selection to solve storage growth. Audit storage grows with history by design; publish disk usage, retention requirements and a finite run/disk budget with explicit stop/incomplete-record behavior on exhaustion.

Future long-duration measurements: 1-, 7-, and 30-simulated-day recorded-backend runs at fixed active population/load, then a bounded live-duration sample after feasibility. Track RSS, active objects, total historical records, disk bytes, index/cache sizes, transaction copy/hash/commit time, opportunity/scheduling time and simulation throughput by run age. Proposed gate: fixed-load day-30 p95 transaction/scheduling cost no more than 20% above day-1 after warm-up, no full-history scan, bounded active-memory growth apart from declared caches, and complete duplicate retrieval/replay for earliest and latest outcomes. Record unavoidable append-only disk growth; do not claim constant total storage.

## 10. Finite candidate resource model

These are provisional engineering values, **not owner requirements or measured promises**. Freeze exact values/protocol before qualification; retain failed evidence and version any revision. They do not approve R1's unresolved gameplay choices.

| Resource / behavior | Proposed initial bound and qualification rule |
| --- | --- |
| Artifact store | 10,000 entries, 128 MiB accounted bytes, 256 KiB single entry including identity/program/metadata; expired-first then stable LRU; monotonic TTL 600 seconds |
| Plan applicability | Three total consumptions, source time +360 simulated seconds, finite grammar/branch count (initial maximum eight), runtime arguments only time/needs/activity |
| Active decisions | One per LLM actor plus mayor; explicit profile ceiling, initially at most 101 total; snapshots and bodies each have validated byte bounds |
| Backend | One active generation, eight queued, mayor reserved waiting capacity; existing role deadlines and zero-retry reference preserved |
| Results | Eight delivery tickets with role reserves; total completed-body budget 2 MiB initially, 256 KiB body bound with one body position reserved for mayor; paused results retain tickets and body reservations |
| Subscriptions | At most four observers per production draw, 404 total at the characterization ceiling; controlled 20-observer fixture declares a separate finite test profile, not a production feature |
| History index | Bounded 32 MiB RAM page cache initially; immutable payloads and exact outcome index on disk; proposed 10 GiB per-run evidence budget with explicit exhaustion failure |
| Cache overhead | Proposed p95 lookup/dependency evaluation ≤10 ms; incremental Python RSS ≤192 MiB against matched uncached history workload; unique-workload throughput ≥95% of matched off |
| Mayor regression | Proposed p95 queue increase ≤max(10% of matched off, 50 ms), plus existing per-actor participation gates; no cache capability calls |
| Fault policy | Three consecutive internal failures disable until next run; integrity/compatibility fencing immediate, independently of threshold |

TTL is wall time; plan horizon and decision expiry are simulation time. At playback speed s, a wall delay w consumes approximately s×w simulated time while the city runs. Queue wait, generation time and delivery wait all contribute to age. Pause stops simulation effects but wall TTL can expire; already-admitted source validity follows Section 5.3. No speed increase is presumed from a hit-rate calculation. Higher population/profile limits are characterization candidates, not supported capacity until qualified.

## 11. Feasibility, production benefit, and scaling protocol

### 11.1 Cheap gates before expensive qualification

**G1 — usefulness screen, before broad implementation commitment:** preserve Section 1.3's exact whole-response impossibility and small candidate window. Specify a finite grammar, complete dependency partition and source/per-use record examples. Use existing recorded inputs to calculate per-actor applicability upper bounds without generating or executing actions. Estimate break-even from total source generation/input/output size, permitted reuse count and interpreter overhead; do not call candidate transitions hits. Reject candidates whose optimistic bound cannot meet the declared net-cost target. The current evidence leaves benefit unresolved.

**G2 — bounded future feasibility, only after amendments and start authorization:** use a fresh preserved `.tmp/` probe under repository rules, not a permanent harness or an unused production API. Maximum proposed screen budget: 200 citizen backend attempts or two wall hours, whichever first; no retries beyond declared draw budgets. Pair single-action and plan-contract requests from bounded recorded workloads, plus a short ordinary city sample if the compiler screen succeeds. Include invalid outputs/delegation/extra output in cost. Separately perform the deployment probe in Section 7 with one existing daemon and preserved memory limits. Exit requires a valid plan that actually serves a later ordinary same-citizen opportunity, exact dependency/permission handling, measured net-cost plausibility and one enforceable supported deployment. Otherwise stop broader work and report failure/blocker with evidence.

This future probe may require a small disposable interpreter/contract experiment, not production integration. It cannot be launched by this document revision. Passing G2 permits the planned refactor under the later start scope; it is not production acceptance.

### 11.2 Controlled comparisons

Keep these arms distinct: (A) current single-action cache-off baseline; (B) refactored single-action off, isolating lifecycle/history overhead; (C) refactored plan contract off, generating a program every opportunity without reuse; (D) that same plan contract with exact valid-plan reuse. C versus D attributes application-cache benefit; A/B versus D measures total benefit including decomposition cost. A configuration that improves C but costs more than A/B does not meet the workload objective.

Hold population, cadence, expiry, input limits, context, seeds, exogenous hazard schedule, playback, rendering and logging fixed within a pair. Do not force later live snapshots to match when behavior/arrival differences change them; use two separate methods: recorded-input controlled comparisons for causal computation cost, and complete live-city comparisons for realized workloads, participation and behavior. Report their different conclusions.

| Factor | Control / disclosure |
| --- | --- |
| Application cache | Cold at every new run; warm only through eligible same-run work, never imported exports or synthetic prewarming |
| Model residency | Record cold/load/warm state, runner PID/start identity, unload/restart events and memory. Balance run order; cold-start cost reported separately |
| Backend prompt cache | Preserve `LLAMA_ARG_CACHE_RAM=2048`; record observed reuse metrics where supplied. No unverified flush claim. Use declared cold-daemon versus steady-resident strata; if exact prompt-cache state cannot be controlled, say so and avoid attributing timing alone to R1a |
| Order/warm-up | Predeclare counterbalanced A/B or C/D order, warm-up window and retained cold records; do not discard bad first runs |
| Generations/samples | Count actual generations, every HTTP attempt/retry/canceled remote attempt, plan source uses and observer duplicates separately |
| Arrival/workload | Record offered/admitted opportunities, busy/lost opportunities, current-input fingerprints, simulated age and source of every action; hit latency may change a live trajectory |

Run the four required families: controlled duplicate/component fixture; unique requests with no eligible plan; full reference city with mayor/hazards/dispatch/logging/UI; and burst/failure/saturation. Then characterize independent LLM citizen populations **2, 5, 10, 25, 50, 100** out of the same total 100, with the remaining residents rule-driven and the mayor additional. Each population's matched arms share its mix. Twenty subscriptions to one draw never substitute for twenty citizens.

Inexpensive screens stop unsupported populations before long live runs. Provisional campaign cap: 24 backend wall hours or 10,000 actual attempts, whichever first, after G2; a failed/unfinished cell is FAIL/NOT_RUN, never silently dropped. Freeze allocation before the campaign. Proposed aggregate behavior protocol is five seeds with three replicates per claimed policy/profile; if that cannot fit the finite campaign, reduce the number of claimed profiles, not the retained failures or reporting denominators. Authorize/freeze a separate finite extension before additional qualification work.

### 11.3 Acceptance criteria and separate conclusions

**Component correctness:** every required identity, scope, lifecycle, race, capacity, fault and replay scenario passes; synthetic 99-lookups and 20-observer results belong here only.

**Practical workload benefit:** provisional reference target is at least **10% fewer actual citizen backend attempts and 5% lower measured total citizen inference service cost**, including prompt evaluation plus generation and all additional/retried/delegated work, on matched ordinary workloads. Require improvement in both C→D and total A/B→D comparison, with no increased technical losses or reduced opportunity denominator. Use actual backend prompt/eval durations or controlled process CPU service measurements attributed to serialized, labeled citizen request windows; mixed mayor/citizen daemon CPU totals cannot establish citizen-only savings. Report loading cost and prompt/output token totals separately, never assert equal cost per token. Missing cost measurements mean NOT_RUN for this criterion. Repeat paired evidence and publish uncertainty; do not infer benefit from source token estimates or backend warming. Thresholds remain provisional until G2 fixes a feasible protocol; changing them requires reason/version and retained failed results. No universal hit rate is promised, but **zero ordinary reuse cannot pass**. The observed ≤16.1% candidate-call ceiling may fail once overhead is included.

**Behavior:** report source concentration, reused versus fresh draws, action distributions, response timing and civic/financial outcomes across seeds, without a required political preference, intelligence level, policy success or trajectory equivalence. Poor judgment and failed governance remain valid outcomes.

Interpreter/dependency-check CPU cost, lookup latency and engine throughput are reported and gated separately by Section 10. Do not add backend wall durations and Python CPU durations as interchangeable units. If a combined CPU-service comparison is used, measure both in that same unit and isolate mayor/loading work explicitly; retain separate backend and interpreter measurements so a decomposition cannot conceal its processing overhead.

**Supported capacity:** retain the 98-rule/two-LLM baseline as a regression gate at its previously qualified playback points. For each newly claimed population/playback profile, require at least 20 eligible opportunities per actor, ≥80% timely validation, ≤10% technical loss, no gap over five cadences, p95 simulated response age ≤288 seconds and p95 wall queue wait ≤90 seconds under the unchanged 360-second expiry. Count busy, canceled, expired and fallback decisions; distinguish model no-action and domain-invalid completed choices. Demonstrate both mayor and every LLM citizen can reach execution, with controlled effectful companions supplementing live participation without requiring intelligent live actions. Publish minimum/maximum supported playback, all per-role/per-actor counts and unsupported points. No population is supported just because aggregate throughput is high.

Long-duration history results from Section 9, frontend/engine pacing regressions, memory high-water values and all finite bounds are additional gates. R1a cannot inherit R1's acceptance for changed code without rerunning affected checks.

## 12. Milestones, dependencies, and remaining owner decisions

All work below is future work requiring a separate start instruction. Use current branch only, per-file local commits after staged review, fresh preserved `.tmp/` scratch paths, and no permanent package-wide harness without authorization. Do not publish or change branches. This document does not authorize background tasks.

| Milestone | Dependencies | Concrete exit evidence |
| --- | --- | --- |
| A0 — specification/feasibility contracts | Owner decision on P1–P6; later start for any execution | Freeze grammar/dependency partition, lifecycle/source contracts, finite G2 budgets and measurement protocol. Complete G1 on retained inputs. No dependency on later qualification results |
| A1 — bounded usefulness and deployment probes | A0 | G2 evidence for actual useful plan generation/reuse and total-cost plausibility; pinned one-daemon immutable binding demonstrated. Failure stops broad implementation; unavailable deployment is a named blocker |
| A2 — authoritative engine/history foundation | A1 | COW transaction/savepoint/state-root contract, durable source/outcome index, active indexes, current draw/action fence, old scan/copy assumptions removed; cache-off domain and replay regressions |
| A3 — native decisions/generation/delivery integration | A2 | One coordinator/broker contract, structural mayor exclusion, separate capacities, subscriber/draw/generation cancellation, no request-owned response assumptions; supersession and saturation cases |
| A4 — citizen plans/store and fault lifecycle | A3 | Complete source identity/dependencies, bounded interpreter and store, consumption/expiry, atomic disable/drain/source fencing; no extra generation calls hidden in reuse |
| A5 — provenance/replay/configuration/inspection | Contract design in A0; completion after A2–A4 | Strict v2 input/export rules, one-time legacy normalization, complete source graph, single-owner replay events, exact no-cache replays, read-only UI/headless status |
| A6 — integration and qualification | A1–A5 | All R1a scenarios/subcases and affected R1 checks, measured four-family/scaling/long-duration evidence, distinct correctness/benefit/behavior/capacity conclusions, supported deployment guide and unresolved limitations |

A0 resolves foundational contracts and valid candidate settings, not measured performance. A1 is an inexpensive go/no-go before broad refactoring. A2–A4 may be split into reviewable per-file operations but not parallel old/new runtime paths. A5 schema design can begin with stable A0 contracts; acceptance waits for implemented transitions. A6 cannot pass with universal bypass, missing live checks or only synthetic reuse.

| Remaining decision | Recommendation and consequences | Owner gate / completion evidence |
| --- | --- | --- |
| Reusable computation and R1 RES-05 interpretation | Approve P1–P6 for bounded model-authored plans; fewer independent model samples, same fresh observations/opportunities/permissions. If fresh LLM action each cadence is mandatory, do not claim this design satisfies it | Owner before A0 implementation contract; exact approved amendment record |
| Benefit feasibility | Do not commit to broad production cache implementation until G1/G2 pass; existing stability window is small | A1 go/no-go report with per-actor bounds, actual valid programs and full cost, or explicit failure |
| Backend enforcement route | One existing Linux daemon, full manifest binding plus protected bytes/incarnation; no extra process/proxy | A1 pinned deployment probe and maintenance/failure guide; blocker if read-only startup cannot work |
| Program limits/output budget | Start runtime paths at time/needs/activity, three uses, eight branches, 360 simulated seconds; test current 192-token output first. Any larger budget counts against benefit | A0 candidate grammar; A1 measured size/validity/cost and versioned decision |
| Mode/default | Keep off/fresh as standard until qualification; exact/reuse-valid-plan explicitly selected | Owner policy amendment; A6 evidence before any default change |
| Resource/performance values | Use Sections 10–11 as finite provisional budgets, not promised results | A0/A1 protocol freeze; A6 measured pass/fail and justified revisions |
| History durability/transaction contract | Audit authority plus derived bounded-RAM SQLite index and incremental state commitments | A2 crash/rollback/idempotency/replay evidence; A6 long-duration cost evidence |
| Configuration/export compatibility | Explicit v2 mandatory fields; enumerate actual v1 inputs, normalize once; historical replay uses original build | A5 migration inventory, unknown/mixed/incomplete rejection evidence |
| R1 gameplay proposals | No R1a change to zero-authority blocking, election/protest thresholds, forceful removal, population/horizon/Boston interpretation or borrowing policy | Existing R1 owners/gates remain; this addendum neither reopens nor silently approves them |

## 13. Acceptance, requirement coverage, and finding resolution

Every future report uses PASS/FAIL/NOT_RUN with exact build/config/schema/model/contract versions and evidence location. The following are planned scenarios, not results. Existing R1a IDs are preserved; P6 explicitly identifies changed semantics pending approval.

| Scenario | Required evidence and added subcases | Milestones |
| --- | --- | --- |
| R1a-AT-01 | Zero mayor cache calls in every supported mode/policy, identical-input/outage cases; separate mayor backend generation and preserved server rules | A3–A6 |
| R1a-AT-02 | Rule/unknown/spoofed identity never grants inference/cache; forbidden mayor/wildcard config rejected | A3/A5 |
| R1a-AT-03 | P6 ordinary plan reuse plus finalized-draw authoritative retrieval; 03a cache hit while mayor occupies sole generation slot; 03b full backend queue still permits a valid hit | A3/A4 |
| R1a-AT-04 | Exact source field mutation/canonicalization, absent/null/type/string/order tests, digest collision verification; 04a every undeclared changed dependency invalidates; 04b typed runtime change evaluates/logs current full input, unknown field invalidates | A1/A4 |
| R1a-AT-05 | No cross-citizen/run entries, source plans or generation joins, including equal prompts/seeds/names | A3/A4 |
| R1a-AT-06 | P6 policy/fresh/retry/RNG cases; 06a A superseded after response admission; 06b during pause; 06c after cache hit; 06d both A/B queued in either execution order; obsolete A never consumes/finalizes B | A2–A4 |
| R1a-AT-07 | Current permissions/resources/injury/location/terminal rejection; 07a queued action after authoritative cancel; 07b compatibility/source-integrity revocation before commit; 07c ordinary TTL/eviction after admission does not revoke a valid source | A2–A4 |
| R1a-AT-08 | Partial/malformed/invalid/errors/no-eligible-draw/fallback never populate; valid model no-action may; 08a malformed new program follows bounded retry/fallback; 08b valid cached program with no matched guard delegates to at most one normal live admission, never fabricated model judgment | A1/A4 |
| R1a-AT-09 | Twenty internal observers, one draw/generation/authoritative result; no production-only fixture API; repeated subscriptions do not multiply attempts or retry budgets; distinct fresh and mayor work excluded | A3 |
| R1a-AT-10 | 10a detach initiator with draw still valid; 10b timeout all observers while valid draw continues; 10c cancel draw revokes every delivery; 10d no valid generation beneficiary cancels upstream; repeat before completion, after response, before execution, including late callback/retry races | A3/A4 |
| R1a-AT-11 | TTL/count/byte/body/index/observer limits, stable LRU, oversize uncached delivery; 11a full result buffer including paused queued actions; 11b mixed hit/miss saturation and mayor fairness; 11c long-duration history/transaction measurements | A2–A6 |
| R1a-AT-12 | Corrupt/schema/epoch mismatch, calendar-clock change, restart/new-run coldness; 12a protected mutation denied; 12b A→B→A/tag race irrelevant to full protected binding; 12c incarnation verification loss fences queued source | A1/A4 |
| R1a-AT-13 | Off means no reads/writes/restore/joins; disable during 13a queued generation, 13b running generation, 13c successful response/write fault, 13d selected-hit delivery, 13e partial notifications. Assert one atomic closure, valid live delivery, exact reservation release, no waiter fanout and fenced late callbacks | A3/A4 |
| R1a-AT-14 | Pause/resume/termination for live/hit deliveries; no effect while paused/after terminal, wall TTL distinct from simulated expiry; mayor unavailable despite warm citizens | A3/A4 |
| R1a-AT-15 | No-cache/no-Ollama exact replay: 15a expiry, 15b eviction, 15c disable, 15d supersession, 15e source admission/write fault, 15f partial delivery. Different wall timing, one event owner, exact state/source/outcome comparison | A2/A5 |
| R1a-AT-16 | Hidden world change cannot affect plan selection/arguments absent delivered evidence; changed delivered observation invalidates; no technical/privileged diagnostics in prompts | A4/A5 |
| R1a-AT-17 | Full source graph after eviction, costs once, unknown counters explicit; 17a earliest/latest historical duplicate retrieval; 17b valid legacy/new files; 17c missing mandatory new fields, unknown versions, mixed/incomplete bundles rejected; omission limits explicit | A2/A5 |
| R1a-AT-18 | Actual pinned daemon: citizen source generation and later ordinary valid-plan reuse with no extra HTTP, separate uncached mayor call, actual supported fields and enforced identity | A1/A6 |
| R1a-AT-19 | Four families, ordinary benefit gate, independent 2/5/10/25/50/100 citizen characterization, controlled warming/order, per-actor participation and long duration; separate synthetic correctness from benefit | A1/A6 |
| R1a-AT-20 | UI/API/operator restrictions and all affected R1 regressions; no artifact injection/flush or civic steering; new implementation support explicitly qualified | A5/A6 |

Preserve **R1 AT-01 through AT-26 and all existing subcases**. Rerun setup/defaults (01); both drivers and live action paths (02–03); mayor/dispatch authority and urgent-response accounting (04–06); finances, corrective options and insolvency consequences (07–10); server availability/late results (11–12); removal/protest/election/forceful pathways and precise deadline/phase ordering (13–15, 25); hazards and continued city operation (16–17); visibility (18–19); controls/failures (20–21); exports/replay (22–23); pause/reconnect (24); and participation/capacity (26a–c). R1 remains independent of other projects; financial failure is not automatically citizen removal; successful removal remains immediately terminal. No change to civic ordering is smuggled into a cache transition.

### 13.1 Complete R1a requirement ownership

All 55 existing requirement IDs remain accounted for. An amended row means proposed changed contract, not satisfaction of the original text.

| Requirement IDs | Design ownership / amendment status | Acceptance |
| --- | --- | --- |
| R1a-SCP-01–R1a-SCP-03 | Sections 1–4; SCP-02/03 amended by P1 | AT-18–20; all R1 regressions |
| R1a-ELG-01–R1a-ELG-05 | Section 4 structural scope, unchanged | AT-01/02/05/14 |
| R1a-MOD-01–R1a-MOD-05 | Sections 3–5, 8; MOD-02 replaced by P2; other protections unchanged | AT-03/06/13/20 |
| R1a-KEY-01–R1a-KEY-07 | Sections 2, 3 P3, 7; exact source plus explicit program-applicability exception | AT-04–06/12/16 |
| R1a-FLW-01–R1a-FLW-06 | Sections 3 P4, 5–6; program admission extension, unchanged at-most-once/write-fault protections | AT-03/07/08/13/14 |
| R1a-TIM-01–R1a-TIM-05 | Sections 3 P3, 5–6, 8, 10; TIM-01 parameter exception, other timing protections unchanged | AT-07/10–15 |
| R1a-STO-01–R1a-STO-06 | Sections 6, 8–10; disposable cache separate from authoritative archive, unchanged | AT-11–13/15/17/20 |
| R1a-CON-01–R1a-CON-07 | Sections 3 P4, 5–6; precise subscription/draw ownership replaces CON-02 | AT-01/05/09–14/19 |
| R1a-LOG-01–R1a-LOG-07 | Sections 3 P5, 8–9; source/branch provenance extension, no new labels | AT-15–19 |
| R1a-PER-01–R1a-PER-04 | Sections 3 P5/P6, 10–11; practical-benefit gate and fixture/policy text amended | AT-18/19 |

### 13.2 F01–F11 resolution matrix

| Finding | Replacement design | Acceptance / gate |
| --- | --- | --- |
| F01 useful production opportunity | Sections 1.3, 2, 3: structural impossibility documented, explicit model-plan alternative and unapproved amendments; small candidate window not a hit claim | G1/G2; AT-03/18/19; ordinary net-cost gate |
| F02 lifecycle refactor | Sections 4–5: one coordinator/broker contract, objects and removals/migration named | A2/A3; AT-03/06/09/10/17 |
| F03 commit-time supersession | Section 5.3: revision/source fence before effects or identity consumption | AT-06a–d, 07a–c |
| F04 cancellation authority | Section 5.2: observer detach, draw cancel and generation cancel separated, draw-owned retry budget | AT-09, 10a–d before/after response and before effects |
| F05 atomic disable | Section 6.2: namespace closure, selected/admitted distinction, drain, reservation release and late fencing | AT-13a–e |
| F06 separate capacities | Section 6.1: decision, generation and result limits; mayor reserve and fair service | AT-03a/b, 11a/b, 19 participation |
| F07 deployment | Section 7: pinned full-selector source findings, one protected daemon proposal, no extra model process, explicit feasibility blocker | A1 deployment gate; AT-12a–c/18 |
| F08 historical growth | Section 9: active indexes, immutable history/durable outcomes, incremental transactions and one migration contract | A2; AT-11c/15/17a; long-duration budgets |
| F09 replay ownership | Section 8.3: external facts versus transitions versus derived events, one author and no live cache | AT-15a–f |
| F10 performance/scaling | Sections 10–11: warming/order controls, four comparisons, independent populations, finite gates and separate conclusions | G1/G2; AT-19, R1 AT-26a–c |
| F11 versioned legacy inputs | Section 8.1: explicit known-v1 migration once, mandatory new fields, coherent bundle validation | A5; AT-17b/c |

## 14. Revision summary and documentation verification

This replacement changes the proposal from an additive whole-response cache to a proposed citizen-plan computation requiring owner approval and an early usefulness stop gate. It replaces request-centric lifecycle assumptions, adds action-commit fencing and atomic fault handling, selects one concrete deployment route, and includes history/transaction ownership in the refactor. It separates component correctness, ordinary benefit, behavioral effects and supported capacity. The 55 requirement IDs, 20 R1a scenarios and all R1 scenarios remain traceable, with proposed semantic changes marked explicitly.

This planning task inspected current requirements/plans/rules; inference, observation, action, engine, configuration, audit, replay, export, telemetry, composition and inspection code; existing acceptance/capacity reports; bounded retained prompt records; and pinned upstream backend source. The request analysis establishes input uniqueness and candidate dependency windows only. Source inspection establishes relevant backend code paths, not successful immutable deployment. Existing acceptance and performance reports remain historical evidence.

Documentation checks cover requirement/scenario completeness, F01–F11 mappings, milestone dependencies, relative links/internal section references, proposal-versus-requirement distinctions, and the final file diff. Only this plan is to be changed and locally committed under the per-file rule after staged review. Specifications, R1 plan, runtime configuration and application implementation remain untouched. No application tests, live workloads, services, dependency installation, production refactoring or test harness were run or created for this revision; no runtime correctness, feasibility, benefit or acceptance pass is claimed.
