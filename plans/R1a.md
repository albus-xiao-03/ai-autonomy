# R1a implementation and refactor plan — replacement proposal

Date: 2026-11-30 (client date)

Status: Proposed, not approved for implementation. This revision authorizes no implementation, refactoring, installation, configuration change, service operation, or live workload. Approval of R1 does not approve R1a, the specification amendments below, or a start call.

Sources: [R1 requirements](../specs/R1.md), [R1a revision 1](../specs/R1a.md), [approved R1 plan](R1.md), and [development rules](../CONSTRICTION.md). Neither specification nor R1's plan is changed here.

## 1. Objective, baseline, and evidence

R1a must reduce actual LLM work for **LLM-driven citizens** through a native AI Autonomy cache. A working cache with no ordinary production reuse does not meet that objective. The mayor must never read, write, populate, refresh, restore, prewarm, or join work through it. Rule-driven citizens remain independent of inference. Preserve individuality, partial observability, opportunities, permissions, civic/financial/dispatch behavior, provenance, and exact recorded replay. No dependency on another research project is introduced.

The preferred design is a bounded cache of **model-authored contingent citizen plans**, with explicit current-snapshot inputs and exact validity dependencies. This is a proposed specification change, not an interpretation that silently permits dropping timestamps from response keys. It changes the citizen prompt/output and sampling contract. Sections 2 and 3 explain the conflict and exact proposed amendments. Production implementation must wait for those decisions and a separate start instruction; usefulness must then pass an inexpensive feasibility gate before the broader refactor is committed to.

### 1.1 Current-branch baseline

The baseline reestablished for the R01–R08 revision is current HEAD `13867708bf8869e9479e7af6f89d2dc51dbe68b5`, with a clean working tree before editing. The previous plan baseline `babc5fb6d1d670ec40ad199f06188a11875429ea`, reviewed implementation `fdd02b13ed664a15bf50023732367141a8b8a129` and merge `8fef64f78f567aa579b21740fd53f0695315da5e` are historical references. This review inspected current files, not another branch. No filesystem `AGENTS.md` was found in the project or applicable ancestors; the supplied AGENTS instructions and current `CONSTRICTION.md` govern this task. R1's Git blob is `731bad9a2994d6af258b2f23d9fcd00ab19f662c`; R1a's is `adf34f0128603f0a7c683f9fef0287f7ab5eeb58`.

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

These counts come from the previous planning revision's read-only analysis; they were not rerun in this revision. Its broad activity-variable partition is deliberately more permissive than the closed language now proposed in Section 2.3. Thus 27/168 remains only an optimistic historical bound, not established eligibility for `citizen-plan/1`; a later authorized G1 must recompute the narrower bound. No retained artifact demonstrates valid useful plan generation or net benefit. Existing runs end at simulation time 3,360 and do not establish long-duration history bounds. They also use a cold run followed by two runs with a resident backend, so naïve timing comparisons are confounded by warming.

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

The selected proposed language is the closed `citizen-plan/1` grammar in Section 2.3. It permits ordered guards over four enumerated scalar paths, literal action choices, explicit model-selected `no_action`, and `request_fresh_generation`. It cannot invent targets or execute arbitrary expressions. Every choice must fit the source action contract and later current validation. False guards are normal; invalid model programs, delegation and internal evaluator failures have distinct dispositions.

All other input fields are exact fixed dependencies: actor/run, static information, observations and memory including IDs/times/text, known IDs, action definitions, and every remaining personal-state field. Only `time`, `self.needs.hunger`, `self.needs.fatigue`, and conditionally `self.activity.type` may vary, under Section 2.3's exact shape rules. Travel, destination, journey, civic-process and blocked-reason data remain fixed. New evidence or a change to any fixed field invalidates the plan. Compare the complete current input against the complete source input; unknown input/schema fields invalidate rather than disappear. Health, location, money and permissions remain fixed. A broader grammar needs a new version and renewed benefit/behavior review.

Every scheduled opportunity remains counted at the unchanged cadence and receives an explicit disposition, including busy or unavailable. At **each eligible admitted opportunity**, build a new full snapshot and a new logical decision/draw. Look up the actor's immutable plan artifact and exact fixed-dependency/contract identity. Evaluate it with the complete recorded current snapshot and explicit runtime argument values. Record the selected branch, source sample and result. This is exact artifact retrieval plus a declared parameterized computation, **not approximate matching of whole prompts**. Source-generation fingerprint always includes the full original timestamp and all source input. The draw's immutable input binding covers its complete current snapshot, computation policy and seed; a separate evaluation fingerprint also covers the selected artifact, interpreter version and arguments. Delegation changes the source route under that declared computation, not the draw's bound input. Different effective input requires an explicit valid new-draw transition, never silent rebinding.

Candidate limits: at most three total consumptions including source-immediate admission, at most 360 simulated seconds from source snapshot, and 600 monotonic wall seconds in disposable storage; the earliest limit wins. Section 2.4 defines consumption/retirement exactly, including delegation. One draw may evaluate one cached program and then request one normal live generation; that generation's immediate choice cannot itself delegate. Section 5.4 bounds all actual attempts and replacements across the whole decision. No recursive generation chain, extra opportunity, background refresh, or prewarming is added.

Store artifacts by complete source identity and immutable artifact digest. A bounded per-citizen index selects the first activated still-applicable artifact; a newly generated continuation is quarantined until its immediate proposal commits accepted. Delegation explicitly retires the old selection before admitting a replacement generation. Racing or explicit-fresh completions cannot overwrite a still-active selection; they may populate only an empty slot, otherwise remaining live-only. Source retirement is authoritative, separate from disposable bytes. Trusted inspection and disposal of closed-run cache resources are allowed outside active runs; exports never provide a live restore path.

A miss generates the immediate action and continuation in **one** model call. It does not add a compiler/summary call ahead of a still-mandatory action call. Count all larger outputs, malformed generations, delegated calls, retries and interpreter processing. If the existing 192-token budget cannot support a useful grammar, the measured alternatives must include the full cost of an explicitly proposed larger limit; do not quietly shrink observations or context. All citizen actions, including civic actions, remain available through live generation. Model-chosen no-action and model-chosen delegation are distinct from technical fallback, expiry or invalid-program rejection.

Reuse intentionally correlates decisions across time. A citizen remains driven by its own model-authored program, but receives fewer independent model generation opportunities. Owner approval of this interpretation of R1 RES-05 is required. Neither temperature zero nor a fixed seed makes that behavioral change disappear.

### 2.3 Closed citizen-program language and applicability (R04)

Current `DecisionInput.self` is generic JSON, not a closed activity schema. `residents.py` initializes hunger/fatigue and writes atomic activity, travel, arrival, civic and blocked objects; `civic.py` also restores idle. The new parser must validate these actual variants rather than assume the whole activity object is a safe runtime variable. This is a proposed internal language, not implemented functionality.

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

There is no variable substitution in action names, targets or parameters. IDs must already be in source `known_ids`, with all target-declaration and action-specific permission checks retained. `no_action` is a Choice with that action type, empty targets and empty parameters. `immediate` cannot be Delegate. The full source snapshot is supplied unchanged; this grammar changes the output contract and system instruction only under unapproved P1–P6.

| Runtime path | Exact type/range and comparison rules | Applicability |
| --- | --- | --- |
| `time` | JSON integer 0…2^53−1; `true` is not integer; literal must also be integer | May vary; reject out-of-range current/source input for reuse |
| `self.needs.hunger`, `self.needs.fatigue` | Finite JSON number 0…100; Boolean/null/string excluded. Int/float compare in this declared numeric domain without rounding or tolerance; exact source identity still distinguishes representation | `needs` must contain exactly these two keys; each may vary |
| `self.activity.type` | Exact string enum `rest`, `work`, `shop`, `idle`, `travel`, `arrived`, `civic`, `blocked`; only `eq/ne` against an enum literal | May vary **only** when both source/current activity are exact atomic rest/work/shop/idle objects. Otherwise the entire activity object must match exactly |

Recognized non-atomic activity shapes are: `arrived={type,destination_id}`; `civic={type,process_id}`; `blocked={type}` or `{type,reason}` with reason `road_closed|interrupted`; and committed `travel={type,journey_id,destination_id,remaining_nodes,distance_meters,segment_road,final_approach,to_position,departing_at,arriving_at,from_position}`. IDs are nonempty UTF-8 strings ≤512 bytes; `remaining_nodes` is ≤1,024 such IDs; distance is finite and nonnegative ≤10^9 meters; segment road is ID or null; final approach is strict Boolean; positions have exactly finite numeric `x,z` within ±100,000; times are integer 0…2^53−1 with arrival ≥ departure. A travel object transiently incomplete inside a transaction is never a committed snapshot. A legitimately larger/unknown future shape is unsupported for reuse, not silently truncated or a reason to remove the underlying R1 action. Fields in all these non-atomic variants, including missing versus present blocked reason, remain fixed dependencies even though their type can be read by a guard. Moving between atomic and non-atomic variants invalidates reuse.

No path accepts missing/null values. Missing/unknown snapshot fields or unsupported variants cause an explicit applicability miss; they do not become false guards. Equality is exact in the path's declared scalar domain; comparisons across numeric/string/Boolean domains are invalid programs, not false. No string ordering, coercion, epsilon, arithmetic, regex, dynamic lookup, clock access, loops or user functions. Validate **all** branches before evaluation, including short-circuited branches. Evaluate branches in array order, `all/any` left-to-right with short circuit, and `not` on one Boolean condition; first true branch wins. No match uses the mandatory Delegate default.

Proposed parser bounds: 16 KiB UTF-8 program bytes, JSON nesting depth 12 and 512 total JSON value nodes, eight branches, condition depth six and 128 total condition AST nodes; strings ≤512 UTF-8 bytes, numeric lexemes ≤64 characters, arrays/objects ≤32 elements/keys except the separate snapshot travel-node bound, action-parameter depth four and 64 nodes. Existing action schema bounds also apply; the tighter bound wins. A bounded lexical pass checks bytes/depth/lexeme sizes before recursive decoding. Reject duplicate keys, invalid UTF-8, nonfinite numbers including overflowed exponents, unknown keys, excessive container/node count and unsupported versions. Never run `eval`, import code or deserialize executable objects.

Evaluation is pure, uses at most 1,024 counted primitive node/compare operations and reads only the validated immutable snapshot/program. Parse at source admission; do not repeatedly parse on a hit. Per owner-loop turn, process at most four program admissions/evaluations or 2 ms of cooperative work, whichever is first; one evaluation remains bounded by fuel. Record continuation scheduling order for replay if a wall-time yield changes which ready result is promoted. This is a responsiveness target to verify, not a measured execution-time guarantee.

Representative valid program (subject to ordinary snapshot permissions):

```json
{"version":"citizen-plan/1","immediate":{"action_type":"resident.activity","targets":[],"parameters":{"activity":"rest"}},"branches":[{"when":{"cmp":{"path":"self.needs.fatigue","op":"ge","value":60}},"then":{"action_type":"resident.activity","targets":[],"parameters":{"activity":"rest"}}}],"default":{"request_fresh_generation":true}}
```

Invalid examples: fatigue compared to `true`; `path:"self.activity.destination_id"`; `op:"contains"`; a Delegate immediate; a duplicate `version` key; nine branches; `NaN`/`1e999`; an unknown activity variant; or a target absent from source known IDs. A well-typed false fatigue guard is valid and delegates if no later branch matches. Invalid model output is `invalid_model_program` and uses the finite retry/fallback budget, **not** the cache-malfunction counter. Stored-byte corruption is an integrity/cache fault. Unexpected evaluator exception or fuel exhaustion after successful bounded validation is an internal evaluator fault: invalidate the source, record technical failure, and apply the cache fault policy. None is fabricated model no-action. Adversarial parser/fuel/responsiveness and exact replay cases are mapped in Section 13.3.

### 2.4 Consumption, delegation and permanent selection retirement (R05)

These cache-candidate/quarantine/activation transitions apply only to `exact` plus `reuse_valid_plan`. Off/fresh paths retain required source provenance but construct no cache candidate and perform no store/activation operation. Consumption belongs to a recorded source artifact use, not a storage read or subscriber. An evaluation-admission transition atomically checks eligibility, records its result and consumes one use. Duplicate delivery/evaluation IDs return that record without consuming again. Every counted use remains spent even if the resulting proposal later fails. Retirement marks the artifact permanently ineligible in this run, with a durable reason/source identity in the history index; matching inputs, TTL changes, eviction, late callback or new subscription cannot resurrect it. A newly generated sample is a different artifact even if its output text matches.

| Event | Use accounting | Selection/continuation transition |
| --- | --- | --- |
| Complete new program and immediate proposal admitted | First use consumed once | Continuation quarantined, not reusable; preserve source provenance |
| Immediate commits accepted, including model no-action | No additional use | Activate only if cache enabled, cache-generation token unchanged, slot empty and dependency/compatibility/TTL/use checks pass. Otherwise permanently mark this artifact ineligible for selection while preserving live outcome/provenance; no delayed activation when a slot later empties |
| Source immediate is rejected, canceled or superseded | No refund | Permanently retire quarantined continuation; do not assume the immediate action succeeded |
| Cached evaluation admitted, selects action/no-action | Consume one use | Queue one proposal; retain selection only while uses/validity remain |
| Cached evaluation selects explicit or default Delegate | Consume one use | Atomically retire selection and clear slot **before** requesting live admission; record model delegation, not fallback |
| Live generation after delegation succeeds | New source's immediate admission consumes its own first use | New sample may occupy the now-empty quarantine slot; this is explicit retire-and-replace, never overwrite of an active sample |
| Live generation after delegation fails or cannot obtain budget | No further old-source use | Old source stays retired; explicit technical disposition/finite retry, empty slot |
| Selection canceled before evaluation admission | No use | Release reservation only; source validity remains unchanged unless an independent invalidation applies |
| Later cached proposal rejected, canceled or superseded | No refund | Conservatively retire that source for future uses; already committed decisions remain factual |
| Third use, expiry, eviction or fixed-dependency/compatibility invalidation | No refund or extra use | Retire selection; last already-admitted proposal retains eligibility except for cancellation/integrity/compatibility fences |
| Retired source reinserted/reselected | None | Reject against authoritative retirement history; no usable population |

A draw evaluates at most one existing artifact. Its delegation may enqueue one generation; retries of that generation are governed by Section 5.4. A freshly generated program must supply immediate action/no-action, so it cannot recursively delegate within this decision. A later decision can delegate from a different newly activated sample, but cannot repeatedly select the same retired artifact. This choice deliberately trades some potential reuse for clear semantics; G1/G2 must count it. Following even an accepted immediate action, applicability uses actual fresh state, not predicted post-action updates. Explicit fresh intent alone does not retire an unrelated active selection or grant overwrite permission.

### 2.5 Alternatives and decision boundary

Exact whole-response caching is rejected as the workload solution on this baseline. Static prompt serialization saves Python work, not LLM work. Cached summaries followed by a fresh action model call might reduce input tokens but add generations and have weak opportunity with memory limit zero; they are not the preferred design. Ollama's internal prompt cache remains separately measured. Cross-citizen sharing, timestamp omission, approximate matching, altered seeds and skipped opportunities are not authorized alternatives.

The contingent-plan proposal is selected for a **bounded feasibility investigation**, not declared feasible. Sections 11–12 require a net-cost gate before broad production integration. If its upper bound or measured result fails, report the workload objective unmet and return the scope decision to the owner. Do not ship an exact-response component and relabel zero ordinary reuse as success.

## 3. Exact proposed specification amendments — unapproved

These are proposed edits for a later owner decision. **P1–P6 remain proposed and unapproved; do not apply them to `specs/R1a.md` in this task.** Existing requirements remain the baseline until amended. Specification approval, bounded-investigation authorization, and production-refactor authorization after evidence are three distinct decisions (Section 12). Permission to plan major refactoring approves none of them. Unchanged requirement IDs and scenarios remain mandatory; no approval of numerical defaults is inferred.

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

> Source-generation identity shall contain the complete exact model request, including timestamps, observations, memories, identity, generation options and backend contract. Citizen-plan applicability is a separate versioned computation contract: every relevant input must either match its fixed source dependency exactly or be an explicitly declared typed current-snapshot argument. The only variable paths in the initial language are `time`, `self.needs.hunger`, `self.needs.fatigue`, and `self.activity.type` when both source and current activity are exactly an atomic rest/work/shop/idle object. All travel, arrived, civic and blocked activity fields remain exact fixed dependencies. Adopt the closed `citizen-plan/1` grammar, shape/type rules, operator semantics and hard parser/evaluation bounds in plan Section 2.3 as the proposed normative language contract. No field is implicitly omitted. Unknown fields, unsupported arguments or invalid guards invalidate reuse. Each use records the complete current input, source artifact and evaluated arguments. This exception permits parameterized plan evaluation only; it does not authorize approximate whole-response matching or hidden-state selection.

Replace the KEY-01 identity table's Sampling row with:

| Identity group | Required content |
| --- | --- |
| Sampling | Logical decision and draw identity, actual effective seed, computation-policy version, and explicit fresh intent. Reuse additionally records the source artifact/sample and the exact fixed-dependency plus typed-runtime-input contract. New decisions remain distinct even when they use one source program. |

Reason/consequence: explicitly changes TIM-01's treatment of specified personal-state fields and the KEY sampling row. Source canonicalization and all visibility/integrity protections remain exact.

**P4 — Append to FLW-01–FLW-03 and replace CON-02.**

> A validated reusable response may contain a finite declarative citizen plan, never executable host code or applied effects. Separate decision admission, backend-generation capacity and result-delivery capacity. Each admitted evaluation consumes one use, including model no-action or delegation, and records its source/branch. Action-producing uses pass authoritative draw fencing and current-state validation before effects. A source continuation remains quarantined until its immediate proposal commits accepted; rejection, cancellation or supersession retires it. Delegation permanently retires the selected artifact for the run before bounded live admission; a new sample may then populate the empty slot without overwriting an active sample. Retirement and consumption survive eviction. Immediate delegation is invalid; at most one stored program may be evaluated per draw. Invalid model output follows bounded retry/fallback and does not itself increment the cache-malfunction counter.
>
> **R1a-CON-02 — Subscription and draw lifecycles [D].** A subscription is an observer of an authoritative draw, not an independent decision. Detaching or timing out a subscriber shall not finalize or cancel a valid draw. Canceling, expiring or superseding the authoritative draw shall revoke all its deliveries, including queued actions. A generation may continue only for other eligible authoritative work. Draw-local attempt accounting shall remain under separate immutable decision-wide total-attempt, retry and replacement-revision limits; subscriptions and new revisions shall never replenish them. All replacements preserve the original decision deadline.

Reason/consequence: removes ambiguous waiter authority. CON-01 and CON-03–07 continue to require one compatible owner, bounded cleanup, concurrency, fairness and mayor exclusion; Section 5 below supplies their precise semantics.

**P5 — Add to LOG-02/03 and replace PER-03.**

> Record source plan bytes and fingerprint, source generation and transport attempts, complete per-use snapshot and runtime arguments, selected branch, draw revision, authoritative outcome, compatibility tokens, and whether a result is a fresh sample, program reuse, duplicate retrieval, model-selected no-action, delegation or technical fallback. Reused program decisions are separate consequences of one model sample, not independent generations.
>
> **R1a-PER-03 — Claims and targets [D].** Controlled duplicate fixtures establish component correctness separately from practical benefit. Qualification of R1a's workload objective requires fewer actual citizen backend attempts and lower total citizen inference cost on declared ordinary independent-citizen workloads against matched cache-off execution, including the unchanged reference population. Count larger or additional generations, retries, invalidation, processing overhead and backend warming. Before qualification freeze the exposure denominator, cost metric, paired seed/replicate aggregation, uncertainty rule, missing/censored-data treatment, finite budgets and pass thresholds. Separately require same-contract application-cache benefit and total benefit against both single-action baselines; retain all failed evidence. No post-result change of statistic, baseline or threshold may convert failure to a pass. Component success, universal cache bypass, skipped opportunities, or synthetic duplicate callers alone do not fulfill the workload objective. No intelligence, political preference or successful-governance threshold is imposed.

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
| Draw / coordinator | `(decision, revision)` plus complete input/computation identity and seed; created → selecting/waiting → result-admitted → queued → committed/rejected, or superseded/canceled/expired | Owns local attempt/source accounting under decision-wide B/R/V limits (Section 5.4); cannot extend deadline or reset budget |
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

Retry/attempt exposure is recorded per draw but charged to the decision-wide caps in Section 5.4, once per attempt rather than per subscriber. A retry proceeds only for beneficiaries still eligible with remaining budget. Joining/reattaching never creates budget. Do not create separate replacement generations for observers. A valid response racing a retry is admitted at most once by current-draw arbitration; subsequent responses are cost-bearing late duplicates, not fresh sample evidence.

### 5.3 Effect-commit fence and the A/B race

Every scheduled inference proposal carries decision ID, draw revision, delivery ID and source/compatibility token through pause and event scheduling. First resolve exact duplicate submissions against durable delivery identity and proposal fingerprint: return that delivery's recorded disposition without effects; reject fingerprint conflicts. An explicit decision-result query returns the decision's final outcome, whereas a stale A delivery query returns A's obsolete disposition, never substitutes B's action result. For a new effect attempt, at the **same authoritative transaction that would apply the effect**, check run active, decision open, current draw equals proposal draw, delivery admitted/not revoked, simulated deadline valid under the existing phase contract, source eligible for its declared live/reuse route, and input/proposal identity consistent. Only then run current-state action validation and consume the logical decision identity.

If A queued an action and B superseded it, A fails the revision check even if A's event executes first. Record `obsolete_delivery` against A's delivery; do **not** write a final action result under B's decision key or mark B consumed. B may subsequently commit once. Repeating A yields the same obsolete-delivery disposition; repeating a finalized decision returns its durable authoritative outcome. Domain-invalid current B follows the ordinary rejection policy; this is different from obsolete A.

Cancellation uses the same revocation check. Removing queue nodes is an optimization, never the safety mechanism. Cache TTL/eviction after valid source admission does not revoke an already-admitted proposal. Backend/model compatibility invalidation or detected source corruption does revoke affected queued proposals; a mere cache write fault does not. Relevant invalidations update the authoritative source token, so callbacks cannot evade the fence. Pause suspends effects, not these revocations. Successful civic removal still terminates immediately under R1's established event/deadline ordering; no cache-specific civic settlement is introduced.

### 5.4 Decision-wide attempts, retries and replacement revisions (R06)

Use three mandatory resolved configuration limits: **B** total backend-attempt dispatch allocations per logical decision, bounding actual attempts; **R** additional allocations in an already-attempted draw, summed across the decision; **V** accepted replacement revisions after initial draw A. All are finite nonnegative integers; B must be positive for a live-capable profile. Draws retain their own attempt IDs/counts, but counters never reset on revision change. The reference recommendation is **B=1, R=0, V=1**: preserving zero retries does not grant a replacement another initial attempt. A preconfigured replacement fixture uses **B=2, R=0, V=1**; a boundary fixture uses **B=3, R=1, V=2**. These are proposed budgets, not a diagnosis of an existing unlimited production loop.

Reserve available B capacity before placing a generation in its queue; reserve R too if that draw has already allocated an attempt. Convert reservations to spent counters at the **durable dispatch-intent** transition immediately before transport handoff. After that point the budget allocation is permanent, even if handoff later proves not to have occurred; distinguish `allocated_not_sent`, `handed_off` and `handoff_uncertain`. Only conclusive cancellation before the intent is sealed releases a queued reservation. This conservative allocation bounds actual/possibly executed attempts without needing exactly-once remote execution. It is not an assertion that every allocated intent became HTTP; actual-work measurements in Section 11.4 exclude proven-not-sent intents. No fake HTTP-start event is emitted for hits or unhanded intents.

Actual transport handoff occurs only after that intent's marker acknowledgment, successful state publication, current index coverage and a still-valid run/draw check. Neither a sealed candidate nor the storage worker may send HTTP. Publication/index failure or an authoritative cancellation admitted before handoff leaves the allocation spent and `allocated_not_sent`; a queued continuation cannot launch it later. Serialize handoff with coordinator dispatch so a concurrent callback cannot bypass this final validity check.

| Event | B / R / V consequence |
| --- | --- |
| Hit, observer attachment, duplicate retrieval | Zero attempt/retry/revision charge |
| Cached delegation | Zero itself; subsequent first live attempt uses B, not R; no new revision |
| Same-draw retry after transport timeout/error or invalid model output | One additional B and one R; identical bound input/seed; impossible when R=0 |
| Accepted supersession | One V; fresh replacement must reserve a remaining B before A is revoked; A's unsealed, unspent reservation may be transferred atomically, but a sealed intent's allocation cannot |
| Queued attempt canceled before dispatch intent is sealed | Release unspent B/R reservation; accepted V remains spent |
| Started/uncertain attempt canceled, compatibility failure or timeout | B/R charges remain; remote completion may still occur |
| Late response or duplicate callback | Retain original attempt's cost once; no additional charge, refund, renewed deadline or new revision |
| Voluntary replacement without V/B/time | Reject atomically and leave a still-valid A intact; do not install a draw that cannot make its required fresh attempt |
| Forced source invalidation without remaining B/R/V allowance | Revoke affected A and finalize explicit technical failure/cancellation; no drawless open decision or automatic fresh revision |

A compatibility failure during one actual generation may use an ordinary same-draw retry only within B/R and a valid unchanged effective request; changed input/backend binding requires an explicit new revision within B/V. Original simulation expiry and wall queue budget never restart. Supersession after a durable effect is forbidden. Budget reservations, decrements and cancellation arbitration use the one coordinator reducer and survive cache disablement. New requests from later **scheduled** decisions have their own declared budgets; they are not replacements of the old identity.

Worked cases, all subject to remaining deadline and capacity:

- **B1/R0/V1, A generated and queued:** A has spent B=1. Fresh B is rejected; A stays valid. If A was merely queued with no sealed dispatch intent, transfer its reservation, spend V=1, and B may make the sole attempt. A sealed/uncertain intent is already allocated and cannot be transferred.
- **B1/R0/V1, A is a cache hit:** A spent no B. Superseding with fresh B spends V=1 and may dispatch B=1; C is prohibited. A's queued action remains fenced.
- **B2/R0/V1:** A responds (one B); B supersedes and responds (second B, first V); C is rejected even though both attempts were each a draw's first. Old A cannot consume B's action identity.
- **B3/R1/V2:** A times out (B1), retries (B2/R1), then B supersedes (V1) and dispatches (B3). C is rejected despite spare V. Separately, without A's retry, A→B→C can dispatch exactly three attempts and consume two V; D cannot.

Attempt exhaustion is not extra model no-action. Store budget-exhausted reason, technical disposition and remotely uncertain work explicitly. Boundary scenarios include queued/started cancellation, delegation, malformed output, compatibility changes and late responses.

## 6. Capacity, delivery, and atomic fault disablement

### 6.1 Three finite capacities

1. **Decision capacity:** one outstanding decision per actor, explicit total equal to admitted LLM population plus mayor, with a proposed population ceiling of 100 LLM citizens for characterization. Actor validity and a fresh snapshot precede cache selection; a full backend queue is not grounds to skip looking for a valid plan. Bound full-snapshot bytes and waiting decisions; busy/expired opportunities remain in metrics.
2. **Generation capacity:** retain one active HTTP attempt and eight queued generations initially. One waiting position is reserved for the mayor. Alternate eligible mayor/citizen work at dispatch, preserving the mayor's bounded access; do not let citizen hits monopolize the owner loop. Each generation reserves one completion-body budget before starting. The 2 MiB body pool reserves one 256 KiB position exclusively for mayor work; citizens may occupy at most the other seven positions. That reservation persists through generation, holding and delivery until release. Hits consume no generation slot or queue position.
3. **Delivery capacity:** eight admitted/queued result tickets initially, with one reserved for mayor and one for citizen work, plus a finite per-loop delivery quantum. Tickets remain occupied through pause and until commit/revocation, not merely until an action enters the event heap. Store immutable bodies once; tickets carry references. Bound bytes per body, aggregate body bytes, subscription notifications and selected-hit reservations. A shared source does not permit an unbounded fanout buffer.

On full delivery capacity, leave the decision in a bounded wait state without materializing repeated proposals; revalidate before selecting/admitting when a ticket becomes free. No bypass of the cap, synchronous effect, or technical loss hidden as no-action. Simulated expiry still applies; wall queue/transport deadlines remain separately recorded. Acquire reservations in a fixed order and release exactly once on every completion, cancellation, disable or terminal path. The mayor can use its reserved completion/delivery capacity even when citizen buffers are full. No active request is preempted solely to serve a hit.

A response whose cache envelope exceeds the entry limit may still be delivered uncached if it fits the separate transport-body and delivery bounds. A transport response exceeding its body bound is explicitly rejected with finite cleanup; uncached fallback never permits an unbounded response buffer.

A warm eligible citizen hit must progress while the mayor occupies the sole backend slot, provided a citizen delivery ticket is available. A full backend queue affects only new generations. A full result buffer can delay both hits and completed live results within the declared bounded pools. Under inference saturation, continue city physics, rule decisions, hazards and civic timers; do not globally pause simulation to wait for inference. Mandatory storage durability is a separate explicitly visible bounded suspension/failure case (Section 9.2). New supported playback/population claims require Section 11's per-actor participation criteria.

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

### 6.3 Citizen fairness at each waiting stage (R07)

Use deterministic role arbitration plus **stable FIFO tickets**, not dictionary traversal. Allocate stage/readiness tickets from one recorded monotonic engine sequence so competing body requests are comparable. Separate mayor/citizen queues retain mayor-exclusive queue/body/result reservations. Each waiting stage has its **own** role-alternation cursor; hit delivery cannot reset backend-dispatch preference. When both roles have resource-eligible work, alternate that stage's grants and move its cursor only on a successful grant. If one role is eligible, serve it without wasting capacity. Within a role grant the oldest currently resource-eligible ticket. Actor ID is a final stable tie-break, never priority over an earlier ticket. No preference by cache status, prompt contents or perceived importance.

| Stage | Ticket and ordering | Shortage, replacement and hit/miss rule |
| --- | --- | --- |
| Opportunity/decision promotion | `(scheduled_due_time, recorded_engine_sequence, actor_id)`; one outstanding actor slot including a pending promotion | Busy opportunities are counted, not enqueued as extra decisions. Preserve original due/deadline while awaiting promotion; a missed budget does not reset age |
| Generation admission and dispatch | One monotonically allocated `generation_service_sequence`, then decision ID/revision; keep it from waiting-for-queue through dispatch | Capacity shortage preserves ticket. A genuine retry or replacement after any attempt started is new service at the tail. Supersession before any dispatch inherits the old service ticket, within V/B limits |
| Shared body reservations | Same generation-service ticket for misses; a ready-hit ticket assigned at first eligibility; one serialized resource-grant arbiter | Acquire each stage's required resources atomically or none. Preserve blocked item's ticket. When backend capacity opens, promote the oldest now-eligible miss before newer hits can take its available shared body reservation |
| Completed-result delivery | First readiness sequence, then decision ID/revision; one citizen FIFO for both ready hits and ready live responses | Unfinished HTTP is not ready and holds no delivery ticket. A later hit cannot repeatedly overtake an already-ready live result. Full buffer, pause and polling preserve readiness position |

A backend-blocked miss is skipped only for grants it cannot currently use; a later hit needing no backend slot may proceed. The blocked miss keeps its priority and wins over later resource-eligible work once its resources are available. Conversely an old waiting result cannot monopolize all capacity with partial reservations. Work submitted during a turn is appended after previously recorded readiness; service releases and existing waiters are processed before new arrivals can reacquire the released resource.

Before each grant, remove expired/revoked entries with a recorded reason and release once. Subscriber attachment never changes a ticket. Visit decision promotion, generation admission, resource/dispatch promotion, result delivery and observer notification in a persistent round-robin stage order, granting at most two items per stage visit and eight total per turn; resume at the next stage after yielding or storage suspension. Thus notifications or hits cannot consume every turn before misses are visited. Allow at most four program evaluations within Section 2.3's work bound, then yield to city scheduling. Pause stops effects but preserves queues; original simulated deadlines still apply on resume. All grant sequences and external readiness/yield facts affecting order are replayable; replay does not race its current wall clock.

No-overtaking applies among **eligible ready** items, not work still waiting for a response or unavailable resource. It is a scheduling defect when a newer eligible citizen repeatedly passes an older eligible citizen; expiry with insufficient service capacity is overload, still a qualification failure for that profile. Report per actor/stage wait, queue position, grants, eligible overtakes (required zero), expiry/technical losses and maximum gap. Retain participation gates. Independent-citizen tests inject recurring arrivals immediately around releases, saturated hits/misses, ready live results, retries, supersession and pause/expiry; synthetic observers do not prove fairness.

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

The same ownership applies to program evaluation/retirement/consumption, budget allocations, FIFO grants and savepoint effects: deterministic reducer transitions emitted once. Record external cooperative-yield/readiness observations only when they affect promotion order; replay supplies those observations without using its wall clock. Storage markers verify authoritative batches, not additional action commands. Replay does not inject a successful commit acknowledgment and then reapply its already-derived effects. Storage-delay/query/error facts affecting live ingress are recorded at their next valid journal boundary; if storage fails first, disclose the unrecorded suffix rather than claim complete replay. Verify the committed prefix using Section 9.3, preserving post-commit failure versus rollback distinctions.

Exact replay cases must cover: TTL expiry before selection and after admission; LRU/byte eviction; failure threshold disablement; A→B supersession after admission; successful source admission followed by cache-write failure; and disable/cancel after only some subscriber notifications. Replay each with no live cache/backend and deliberately different wall timing; compare event ordering, source/outcome graph, state roots, finances, civic outcome and terminal reason. Missing raw sources prohibit an exact-reconstruction claim.

## 9. Authoritative history and transaction refactor

Bounding disposable storage does not bound identity/outcome/source history. Retain every required decision/draw binding, final disposition and source relationship for idempotency/replay; do not delete them because the cache expires.

**Active work:** maintain indexes by actor/current draw, role-ready queue, generation, delivery and deadline heap. Scheduling and cancellation inspect active indexes, not all historical requests. Archive completed opportunities/draws; retain bounded active references until the durable outcome is committed. Use a monotonic ingress counter instead of `len(engine.inputs)` and an ever-growing in-memory list of external payloads. Preserve snapshot retirement.

**Authoritative history:** store canonical requests, snapshots, responses and programs once as immutable content-addressed payloads in the existing audit/export storage. Journal references and an append-only history commitment retain identity and outcome. A disk-backed derived index (proposed standard-library SQLite) maps run/decision/draw IDs to fingerprints, outcomes and source offsets; its RAM page cache is bounded. It is rebuildable from committed audit records, not a second authority. A lookup must catch up through the committed sequence before reporting absence; missing/corrupt index state cannot authorize a second effect. Duplicate-result retrieval uses this index/history, never the disposable cache. Keep omission/completeness flags for analysis exports; live authoritative records needed for idempotency cannot be omitted.

### 9.1 Deep immutability and revocable transaction ownership (R01)

Current `Engine.transact` copies before mutation and again after `audit.append_batch` specifically because callbacks may retain candidate aliases. `Engine.state` and removal evaluators also receive copies. `WorldState` is nested mutable dictionaries/lists; domain writers directly edit them, `emit` retains caller payloads and `schedule` copies them. Removing those copies without replacing alias protection would be incorrect.

Choose a native, deeply immutable committed state graph with structural sharing: maps own frozen key/value nodes, sequences are immutable tuples, records contain only recursively frozen values. No exposed immutable wrapper may be backed by a caller-owned mutable dictionary. Mutable construction is private and copied/frozen on ingress; committed roots never contain builders. Domain Python code remains trusted code, not an adversarial sandbox, but ordinary retained references cannot mutate committed values.

One current transaction API replaces mutable `tx.state` access:

| Value/capability | Ownership and permitted use |
| --- | --- |
| Committed root, nested maps/lists | Engine owns immutable graph. Readers may retain immutable snapshots; mutations raise or produce a detached value, never edit a root |
| `tx.read(path)` and read-only hook arguments | Immutable snapshot of transaction view at that read; no write-through aliases or live mutable backing |
| `tx.edit(path)` | Revocable capability containing transaction ID, owner-thread ID, handle epoch, path/entity and structural version; exposes explicit set/remove/append operations, never a raw dictionary/list |
| Mutation arguments, scheduled payloads, emitted events | Recursively freeze at ingress; subsequent mutation of the caller's original object has no effect. Validate types/bounds and record every write/event through the same transaction |
| Mutating hooks | Receive the same transaction capability; read-only removal/inspection hooks receive immutable values only. No external side effects from domain callbacks |
| Returned values | Before sealing, convert to immutable values or detached serialization projections; never return a mutation capability/builder. Results are not exposed as committed until Section 9.3 succeeds |
| Savepoint | Immutable candidate-root and event/write-set/counter positions; rollback restores all of them and increments the transaction handle epoch, invalidating **all** previously issued edit handles |

Every edit checks owner thread, open transaction, epoch, target existence/structural version and path permissions before path-copy replacement. Structural list edits invalidate descendant index handles; callers reacquire handles rather than editing a shifted target. Rollback can retain harmless old immutable read values but no live authority. Sealing for durability, full rollback, commit or failure closes mutation authority. Reusing an expired master transaction or handle deterministically fails before writes; no callback may modify the sealed candidate while storage is pending.

The write set drives validation, journal effects and incremental state-root updates. Check the draw/action fence before sealing the exclusive candidate; all domain effects, counters/RNG, queue edits, events and removal checks participate in the same savepoint/commit contract. Freeze publication metadata and result values before I/O. No callbacks run between durable acknowledgment and publication. Immutable retention must also be accounted for in memory measurements; no engine registry keeps unlimited old roots alive.

Migrate **all** writers and hooks in residents, civic, finance, government, dispatch, hazards, infrastructure, projects, observations, inference and engine scheduling to this contract. Remove mutable `tx.state` exposure, full-world clone/update savepoints and old mutation adapters together. Preserve supported public commands and serialized formats through versioned boundaries, not a second mutable runtime path. Planned cases retain a nested object after commit, attempt read-view mutation, mutate supplied event/parameter containers, roll back a savepoint with aliases outstanding, shift list targets, and use handles after seal/commit/rollback/failure or from another thread. Each must leave committed state, root and journal unchanged and cannot bypass the action fence.

### 9.2 Bounded storage execution and ordering (R02)

Use one supervised per-run **storage worker process** for blocking file operations and SQLite queries, with bounded IPC. It owns writable file descriptors; it receives immutable envelopes and no world-mutation capability. This is an internal I/O boundary, not a required external service, second history authority or extra model process. Include its memory/IPC cost in qualification. Blocking `write`, `fsync`, index repair and archive scans never execute on the simulation owner thread.

Proposed hard bounds: one sealed domain batch in flight, **no speculative transaction queue**; ≤4 MiB journal bytes plus ≤16 MiB referenced new payload bytes per batch; ≤64 pending ingress records and ≤8 MiB total ingress, counting rather than duplicating existing held-response buffers; eight queued historical queries with ≤256 KiB response each. Owner processing checks health at least every 50 ms. Show `storage_pending` immediately, warn of backpressure at two wall seconds, and enforce a five-second end-to-end durability deadline. Queries have a two-second deadline including queue wait; commit/control operations take priority over queries, whose individual slices are bounded. Oversized batches are rejected before I/O with explicit system/evidence failure; do not split an atomic domain action into partial commits.

While a candidate is sealed, the owner remains responsive for status and bounded ingress but **does not advance simulated time or execute another authoritative transaction**. UI/API reads expose only the last published root plus storage status. Arrivals receive monotonic ingress sequence numbers ordered after that candidate; they are pending, not already-effective cancellation/supersession/operator actions. Acknowledge only receipt/pending status, never committed effects or durable input acceptance. Apply buffered inputs in recorded order after commitment/index catch-up at the established phase boundary. No later domain mutation can intervene between the candidate's action fence and its marker. A cancellation arriving after sealing cannot retroactively undo that earlier ordered action.

At buffer high water stop new inference dispatch and input admission; reject unaccepted operator inputs with explicit busy status. Required already-started completion/ingress facts use existing reserved bounds. If those cannot be retained, stop with incomplete evidence rather than drop them silently or allocate unbounded memory. A soft stall resolving within the deadline is recoverable backpressure; record its wall duration/pacing effect. A mandatory durability timeout, worker failure or disk exhaustion is an explicit system/evidence failure. City progress through inference is required; uninterrupted progress through unavailable mandatory storage is **not promised**.

On hard timeout, block further commits and fence the worker command epoch. A status query for the **same** batch may resolve uncertainty within one further two-second failure-resolution budget. Do not rerun the transaction. Cancel/terminate the worker with a one-second shutdown grace; OS-level I/O may remain uninterruptible, so neither cancellation nor process termination proves an outstanding write did not commit. Retain `commit_uncertain` if unresolved and stop the run. A late acknowledgment can refine diagnostic commitment knowledge, never resume the run or authorize another effect.

### 9.3 Irrevocable commit marker and failure boundaries (R03)

An incremental canonical state commitment covers changed immutable chunks plus the append-only history root. History hashes cover canonical payload/identity/outcome records **excluding** the enclosing commit envelope and state-root field, avoiding a circular hash. The authoritative marker contains run/batch ID, previous marker digest, exact record range and hashes, payload references/hashes, source/outcome commitments and new state root. The marker and preceding records must be complete and durably synchronized. Derived index rows are never markers.

The single ordered protocol is:

1. Validate/fence the exclusive candidate, freeze it and preallocate publication metadata/results; revoke edit handles.
2. Worker persists immutable payload bytes and new directory entries with required file/directory durability operations.
3. Append journal records and the complete marker; synchronize them. **This successful durability boundary is the irrevocable commit point**, even if the acknowledgment is lost.
4. Worker acknowledges the exact marker identity. Owner publishes the prebuilt immutable root by pointer replacement; no fallible user callback or re-execution occurs here.
5. Advance the derived index atomically through that marker, then allow subsequent transactions and authoritative absence results. Publication/index notifications refer to the same marker.

| Failure boundary | Authoritative outcome and required disposition |
| --- | --- |
| Validation, action fence or sealing fails before submission | Candidate uncommitted; rollback/savepoint behavior permitted, last root remains. No storage marker exists |
| Payload/journal preparation failure with conclusive worker evidence that marker was never begun | Candidate uncommitted; mandatory storage failure stops the run incomplete. Unreferenced payloads are not effects |
| Marker write/sync error, lost acknowledgment, worker loss or timeout after submission | **Uncertain**, unless conclusively resolved. Block all further transactions/absence lookups; no replacement batch ID, no claim of rollback |
| Same-batch status proves valid complete marker and completes required durability within failure-resolution bound | Committed. Publish only if still in the resolving state; if the run has already stopped, refine diagnostics and leave it stopped |
| Marker acknowledged; root publication fails | Committed action remains authoritative in journal. Stop as post-commit publication failure; show last known published root as stale with committed marker ID. Never continue from it or describe rollback |
| Publication succeeds; index advancement fails | Action stays committed and visible. Block subsequent transactions and absence-based authorization; attempt only Section 9.4's bounded tail repair |
| Tail repair succeeds | Resume from exactly the already-published root/marker; no action replay or second debit |
| Repair fails/exceeds bounds, corrupt base, or disk exhausted after commitment | Stop with index-degraded/incomplete-finalization status. Preserve all committed actions; export/replay verified journal prefix independently of index |
| Final summary/manifest fails after domain commits | Incomplete evidence/finalization; earlier commitments unchanged. Do not publish `complete=true` |

An absence result during uncertainty is never proof of no commitment while a worker could still finish a write. Only a fenced, conclusively stopped writer plus bounded journal verification can prove noncommitment; otherwise preserve uncertainty for offline inspection. Status resolution may sync/check the existing marker, never write a new domain batch or repeat an action. Duplicate acknowledgments are idempotent by marker ID/hash; conflicting acknowledgments cause explicit failure.

Separate process execution health from canonical simulation state. If failed storage cannot persist a terminal system-failure event, UI/status still stops execution and reports last known committed/published sequences, uncertainty and incomplete evidence; it must not invent a durably logged terminal transition. A committed removal/horizon marker retains its original terminal reason even if finalization later fails. Offline verification may establish the complete committed prefix after an uncertain result, but does not resume a crashed/stopped live run. Replay regenerates each committed batch once from recorded inputs and verifies it against its marker; the marker is not another action command. Incomplete suffixes remain disclosed.

### 9.4 Historical queries, index repair and evidence capacity (R02–R03)

Historical queries run asynchronously in the worker and return `pending`, `unavailable`, or a result with covered commit sequence. A negative lookup is authoritative only when the validated index covers the current committed marker. Query timeout never becomes `absent`. No owner-thread archive rebuild, speculative duplicate execution or forgotten finalized identity is allowed. Active-work indexes and already-committed outcome metadata can answer positive lookups without disk, but cannot bypass completeness checks for a negative result.

Live catch-up is limited to a validated index checkpoint plus **128 batches, 16 MiB of journal tail, and two wall seconds**, whichever first; payload hash references are used without repeatedly loading full bodies. No new transaction proceeds until it catches the current marker. Because normal operation waits for index advancement after each commit, one missing tail is ordinarily small; missing/corrupt base or excess backlog stops the run rather than attempting full recovery. A bounded retry repairs only the derived index from existing markers, never reexecutes domain writers.

The proposed 10 GiB per-run budget includes journal, blobs, SQLite/WAL and temporary index space. Reserve 32 MiB within it for bounded failure/finalization metadata; ordinary writes stop before consuming that reserve. Preflight each batch's maximum bytes and required free filesystem space; another process can still cause ENOSPC, so this is admission control, not a guarantee. Index rebuild requires separately checked headroom for its temporary output; near the limit, report insufficient capacity rather than assume a second copy fits or delete authoritative records.

A later authorized **offline inspection/export** may reconstruct a derived index, never live resume: candidate maximum one pass over ≤10 GiB, 8 MiB chunks, 32 MiB RAM index cache, 10 seconds per I/O operation and 10 wall minutes overall. Cancellation leaves preserved incomplete output in a fresh task location and never replaces a valid index. If budget/headroom is insufficient, exact reconstruction stays unavailable until an explicit separately bounded operation is authorized; no unbounded automatic retry. Historical observations/entity history use indexed archival queries while preserving actor visibility/memory semantics, not reduced contexts to save storage.

### 9.5 Planned isolation, storage and duration evidence

Fault injection targets every step/boundary above: retained aliases; read-view mutation; savepoint rollback; slow writes; stalled sync; disk exhaustion before/after marker; acknowledgment loss/duplication; publication failure; lag/corruption/missing index; query timeout; insufficient repair space near 10 GiB; late worker completion; and failure to write a final manifest. Verify bounded owner responsiveness, no uncommitted exposure, no duplicate effect/false rollback, and correct replay of the committed prefix. These are planned checks only.

Future long-duration measurements remain 1-, 7-, and 30-simulated-day recorded-backend runs at fixed reference population/load, then a bounded live-duration sample after feasibility. Track owner/worker RSS, active objects, historical counts/disk bytes, pending bytes/batches, index coverage/repair time, storage stalls, transaction copy/hash/commit latency, scheduling cost and throughput by run age. Proposed gate: fixed-load day-30 p95 transaction/scheduling cost ≤120% of day-1 after warm-up, no full-history owner scan, bounded active memory and correct earliest/latest duplicate retrieval/replay. Any budget-exhausted run is reported incomplete, not a completed duration test; append-only disk growth is not claimed constant.

## 10. Finite candidate resource model

These are provisional engineering values, **not owner requirements or measured promises**. Freeze exact values/protocol before qualification; retain failed evidence and version any revision. They do not approve R1's unresolved gameplay choices.

| Resource / behavior | Proposed initial bound and qualification rule |
| --- | --- |
| Artifact store | 10,000 entries, 128 MiB accounted bytes, 256 KiB single entry including identity/program/metadata; expired-first then stable LRU; monotonic TTL 600 seconds |
| Plan applicability | Three total consumptions including delegation; source time +360 simulated seconds; Section 2.3's closed scalar paths, 16 KiB program/128 condition nodes/eight branches/1,024 fuel; permanent retirement per Section 2.4 |
| Active decisions | One per LLM actor plus mayor; explicit profile ceiling, initially at most 101 total; snapshots and bodies each have validated byte bounds |
| Backend | One active generation, eight queued, mayor reserved waiting capacity; original deadlines; decision B=1/R=0/V=1 reference, explicitly separate replacement fixtures |
| Results | Eight delivery tickets with role reserves; total completed-body budget 2 MiB initially, 256 KiB body bound with one body position reserved for mayor; paused results retain tickets and body reservations |
| Subscriptions | At most four observers per production draw, 404 total at the characterization ceiling; controlled 20-observer fixture declares a separate finite test profile, not a production feature |
| History index | Bounded 32 MiB RAM page cache initially; immutable payloads and exact outcome index on disk; proposed 10 GiB per-run evidence budget with explicit exhaustion failure |
| Storage pipeline | One worker/one sealed batch, ≤4 MiB journal plus ≤16 MiB new blobs; ≤64/8 MiB pending ingress; two-second slow notice/five-second hard durability deadline, two-second resolution and one-second shutdown grace |
| Index/query recovery | Eight queries, two-second deadline, ≤256 KiB result; live tail repair ≤128 batches/16 MiB/two seconds; no live full rebuild; 32 MiB reserved evidence headroom |
| Fairness | Stable stage tickets and role alternation; at most eight grants/notifications and four evaluations per owner turn; zero overtaking of older eligible same-stage citizens |
| Cache overhead | Proposed p95 lookup/dependency evaluation ≤10 ms; incremental Python RSS ≤192 MiB against matched uncached history workload; unique-workload throughput ≥95% of matched off |
| Mayor regression | Proposed p95 queue increase ≤max(10% of matched off, 50 ms), plus existing per-actor participation gates; no cache capability calls |
| Fault policy | Three consecutive internal failures disable until next run; integrity/compatibility fencing immediate, independently of threshold |

TTL is wall time; plan horizon and decision expiry are simulation time. At playback speed s, a wall delay w consumes approximately s×w simulated time while the city runs. Queue wait, generation time and delivery wait all contribute to age. Pause stops simulation effects but wall TTL can expire; already-admitted source validity follows Section 5.3. No speed increase is presumed from a hit-rate calculation. Higher population/profile limits are characterization candidates, not supported capacity until qualified.

## 11. Feasibility, production benefit, and scaling protocol

### 11.1 Cheap gates before expensive qualification

**G1 — usefulness screen, before broad implementation commitment:** preserve Section 1.3's exact whole-response impossibility and small candidate window. The recommended grammar/dependency/retirement contracts are now specified in Sections 2.3–2.4, not left to unspecified A0 design. Recalculate per-actor upper bounds on existing inputs for the narrowed activity partition and conservative immediate-acceptance/retirement rules, without generating/executing actions. Estimate break-even including larger input/output, invalid programs, delegation and interpreter work; do not call candidate transitions hits. Reject candidates whose optimistic bound cannot meet the declared target. The current evidence leaves benefit unresolved.

**G2 — bounded future feasibility, only after specification approval and separate investigation authorization:** use a fresh preserved `.tmp/` probe under repository rules, not a permanent harness or an unused production API. Maximum proposed combined usefulness/deployment budget: 200 total backend attempts or two wall hours, whichever first; all roles' calls and elapsed time count, and no retry exceeds decision B/R/V. Pair single-action and plan-contract requests from bounded recorded workloads, plus a short ordinary city sample if the compiler screen succeeds. Include invalid outputs/delegation/extra output in cost. Verify Section 7's deployment on one existing daemon with preserved memory limits. Exit requires a valid plan that serves a later ordinary same-citizen opportunity, exact dependency/permission handling, measured net-cost plausibility and one enforceable supported deployment. Otherwise stop broader work and report failure/blocker with evidence.

This future probe may require a small disposable interpreter/contract experiment, not production integration. It cannot be launched by this document revision. Passing G2 supplies evidence for a **separate production-start decision**; it does not itself authorize the refactor, establish practical benefit or constitute acceptance.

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

Inexpensive screens stop unsupported populations before long live runs. The former 24-hour cap cannot cover five seeds × three replicates × four arms = 60 reference runs: historical 31.35–56.02-minute windows alone imply about 31–56 hours. Recommend a separately authorized **reference campaign cap of 72 backend wall hours or 12,000 dispatched/uncertain attempts**, whichever first, for the 1.5× reference profile and its fixed 60-run panel. Allocate remaining time before execution to required regression/controlled comparisons. A separate increasing-population characterization has a candidate cap of 24 hours/10,000 attempts; it is not a second benefit qualification panel. All calls, including mayor, and setup/warming/drain time count toward campaign budgets. Complete additional benefit claims need their own predeclared full panel and finite authorization. A budget-exhausted cell remains NOT_RUN; no post-result reduction of seeds/replicates or replacement of unfavorable runs. Retain failed evidence.

### 11.3 Acceptance criteria and separate conclusions

**Component correctness:** every required identity, scope, lifecycle, race, capacity, fault and replay scenario passes; synthetic 99-lookups and 20-observer results belong here only.

**Practical workload benefit:** candidate release thresholds remain **10% attempt reduction and 5% inference-service-cost reduction**, with the exact estimands and qualification rule frozen by Section 11.4 before data collection. Require C→D application-cache benefit **and both** A→D and B→D total benefit; do not choose the more favorable baseline. These engineering thresholds are proposed, not owner-approved or measured. G2 may reject the design, but may not lower the thresholds or change the statistic to turn its evidence into a pass. A later owner-approved revised protocol is a new version, retains earlier failures and uses new qualification data. Zero ordinary reuse cannot pass; the historical broad-activity ceiling may shrink further and fail after all overhead is counted.

**Behavior:** report source concentration, reused versus fresh draws, action distributions, response timing and civic/financial outcomes across seeds, without a required political preference, intelligence level, policy success or trajectory equivalence. Poor judgment and failed governance remain valid outcomes.

Interpreter/dependency-check CPU cost, lookup latency and engine throughput are reported and gated separately by Section 10. Do not add backend wall durations and Python CPU durations as interchangeable units. The primary inference-cost metric in Section 11.4 is fixed; CPU measurement may supplement it but cannot replace it after results are observed.

**Supported capacity:** retain the 98-rule/two-LLM baseline as a regression gate at its previously qualified playback points. For each newly claimed population/playback profile, require at least 20 eligible opportunities per actor, ≥80% timely validation, ≤10% technical loss, no gap over five cadences, p95 simulated response age ≤288 seconds and p95 wall queue wait ≤90 seconds under the unchanged 360-second expiry. Count busy, canceled, expired and fallback decisions; distinguish model no-action and domain-invalid completed choices. Demonstrate both mayor and every LLM citizen can reach execution, with controlled effectful companions supplementing live participation without requiring intelligent live actions. Publish minimum/maximum supported playback, all per-role/per-actor counts and unsupported points. No population is supported just because aggregate throughput is high.

Long-duration history results from Section 9, frontend/engine pacing regressions, memory high-water values and all finite bounds are additional gates. R1a cannot inherit R1's acceptance for changed code without rerunning affected checks.

### 11.4 Frozen estimands, paired aggregation and qualification (R08)

**Unit and exposure.** One matched unit is `(profile, playback, workload/seed, replicate, residency stratum)` with all four arms A/B/C/D. Primary reference benefit uses the unchanged 98-rule/two-LLM population at 1.5×, seeds **1–5**, three replicates each, the same 3,360-second horizon/exogenous schedule and the offered citizen opportunities in **[0,3001)**. That earlier cutoff permits the original 360-second deadlines to resolve before horizon; the city and later opportunities continue normally and are reported separately. Attribute **all** work of a selected decision to it even when its response arrives after the cutoff. Retain all startup work from simulation start; no free priming artifacts. Steady-window [121,3001) rates are secondary, never qualification substitutes. Existing R1 participation windows/gates remain separately reported.

The primary residency stratum is a verified already-resident model with one fixed mayor-only preconditioning request before each run; it cannot warm the citizen application cache. The future authorized sequence is: stop the existing daemon and verify daemon/runner exit; restart that same pinned daemon with identical protected snapshot/environment/memory settings; issue one preconditioning request; verify complete response and model residency; start the city with no intervening requests. Freeze the exact preconditioning body/hash from the baseline mayor's seed-1 initial request before the campaign, with its fixed model/options; record it as measurement setup, not a city action. No extra warmups/retries after preconditioning failure and no second daemon/proxy. Record prompt-cache observations; restart is process-state reset, not a claimed unsupported prompt-cache flush API. If the reset/preconditioning cannot be verified, the panel is NOT_RUN. Preconditioning/load count in campaign totals but not citizen inference-service cost. Cold-start/uncontrolled-resident results stay separate descriptive strata. Use fixed four-arm order rotations ABCD, BCDA, CDAB, DABC, repeated by panel index `3×(seed−1)+(replicate−1)` modulo four; disclose the slight 15-panel imbalance.

Let `O_sr` be the predeclared number of **scheduled citizen opportunities**, including busy/unavailable/technical-loss opportunities, in the exposure window for seed s/replicate r. It is identical across arms in a qualifying unit. Also publish eligible/admitted/completed counts per actor; never divide work by completed responses. A valid early civic terminal outcome is not a simulator defect, but leaves this fixed-exposure claim NOT_RUN; do not invent the unobserved opportunities, replace its seed, or require a preferred political outcome. Recorded-input comparisons use the same prescribed input sequence in every arm and are reported as a separate attribution panel; they cannot replace the ordinary-city benefit panel. Live input/eligibility differences remain visible as behavioral/timing effects.

**Two primary work measures.** `W^attempt_asr` counts every confirmed citizen transport handoff once: failed, timed-out, canceled-after-handoff, malformed-output, replacement, delegated and late attempts included. Known handoff with uncertain remote execution still counts one invoked attempt. Definite pre-handoff cancellation counts zero actual work even if its conservative budget allocation was spent. If whether handoff happened is itself unknown, retain a [0,1] interval for that allocation and resolve within the fixed drain; unresolved handoff makes the attempt endpoint NOT_RUN. Adding uncertain calls to a comparator could falsely inflate savings, so do not assign all unknowns one or zero for qualification. Observer notifications and duplicate results count zero. Publish confirmed/uncertain/budget-allocated counts separately.

`W^cost_asr` is the sum of backend-reported **prompt_eval_duration + eval_duration in nanoseconds**, once per such citizen attempt. It includes larger outputs, malformed responses, retries and delegation calls. It excludes model loading, queue/delivery delay, mayor service and Python interpreter CPU, all reported separately. Do not substitute output tokens, historical source cost, process-wide mixed-role CPU or end-to-end latency. A possibly executed attempt missing either duration leaves only a known lower bound and makes the cost endpoint NOT_RUN; never impute zero. Collect late metrics for at most 60 wall seconds after terminal/cancellation within the campaign budget, without new inference or post-terminal effects. Unknown remote execution/cost remains unknown after that drain. A proven not-sent intent has zero backend cost, with proof recorded.

Current `_transport` retains message content, wall-inference duration and token counts but discards these two backend duration fields. Historical A records therefore cannot supply this cost estimand. Future qualification requires bounded measurement-only capture of the complete response metrics at the actual transport boundary for **all** arms, including A, with identical recorder policy and disclosed overhead. It may not change prompts, sampling, action validation or scheduling, add a compatibility proxy, or create a parallel legacy production path. Record baseline build plus instrumentation version/hash; if comparable capture is unavailable, A→D cost remains NOT_RUN, not replaced by wall inference or token estimates. This instrumentation is future authorized measurement work, not part of this documentation task.

**Aggregation fixed before measurement.** For endpoint e (attempt or cost), compute each seed's rate `m^e_as = (1/3) × sum_r(W^e_asr / O_sr)`. For each comparator X∈{A,B,C}, compute `q^e_X = mean_s(m^e_Ds) / mean_s(m^e_Xs)` and report reduction `1−q^e_X`. This is an equal-seed, equal-replicate rate ratio, not a mean of whichever per-run reductions looks best. Publish raw totals, per-seed/per-actor rates and denominators alongside it. Zero comparator work is not a qualifying denominator (NOT_RUN); missing cells are never silently removed.

**Uncertainty rule.** Use a paired seed-cluster bootstrap, keeping all three replicates, arms and endpoints together in a seed block. Enumerate all **5^5=3,125 ordered resamples** of five seed blocks with replacement; recompute each ratio for each. For the six endpoints (two metrics × three comparators), take the nearest-rank upper quantile `ceil(3125 × (1−0.05/6))` in the sorted ratios. This predeclared conservative multiple-endpoint rule preserves pairing and needs no chosen random resampling seed. Five seed clusters give limited population evidence and bootstrap coverage is approximate; no universal speedup claim follows. Zero-denominator bootstrap samples make that endpoint unqualified, not discarded.

**Pass rule.** For all three comparators, both point estimate and upper bound must be ≤0.90 for attempts and ≤0.95 for cost. Also require all planned cells complete with full selected-outcome/cost accounting, component correctness, Section 10 overhead bounds and per-actor participation. D's per-actor technical-loss proportion must not exceed its matched comparator's over the panel; savings caused by lost opportunities, pending outcomes or premature termination do not pass. The corresponding recorded-input attribution panel must also meet the same six endpoint rules before claiming that R1a caused a reduction; report its smaller/different generalization scope separately.

A complete panel whose bound crosses a target **fails to qualify benefit** even if its point estimate improves; this is not proof of a simulator defect. Missing metrics, unfinished/budget-exhausted cells or valid early terminal censoring mean NOT_RUN for the affected qualification claim. Technical failures are reported as FAIL with any unavailable metrics separately NOT_RUN, never excluded. No optional stopping after a favorable seed, median/best-run substitution, switching baselines/metric/stratum, or weakening thresholds after observation. Any new protocol needs explicit versioning/approval and a new fixed campaign. Component correctness, practical benefit, behavior and capacity remain four separate conclusions; one valid reused plan proves only part of the first.

## 12. Milestones, dependencies, and remaining owner decisions

The authorization sequence is explicit: **S — owner approves the proposed behavior/specification amendments P1–P6; E — owner separately authorizes the bounded feasibility/deployment investigation; P — after G1/G2 evidence, owner separately authorizes the production refactor.** None is granted by this documentation revision, and success at E does not grant P. Ordinary engineering contracts are selected in this plan; they do not await a generic permission question during revision. Use the current branch, per-file local commits after staged review, fresh preserved `.tmp/` scratch paths and no permanent package-wide harness without authorization. Do not publish or change branches. This document authorizes no background implementation.

| Milestone | Dependencies | Concrete exit evidence |
| --- | --- | --- |
| A0 — adopt and freeze contracts | S for behavioral amendments; E before executable investigation | Adopt Sections 2/5/6/9/11 contracts, freeze their versions/finite budgets, complete narrowed G1 analysis. No dependency on later runtime or qualification results |
| A1 — bounded usefulness and deployment probes | A0 + E, within 200-attempt/two-hour cap | G2 actual useful plan generation/reuse and total-cost plausibility; pinned one-daemon immutable binding demonstrated. Failure stops broad work; success is evidence for P, not authorization |
| A2 — authoritative engine/history foundation | A1 evidence + separate P | Deeply immutable state/revocable capabilities, savepoints, bounded storage worker, irrevocable markers and index recovery, current draw/action fence; remove mutable/scan/copy assumptions and verify R01–R03 faults/cache-off replay |
| A3 — native decisions/generation/delivery integration | A2 | One coordinator/broker, mayor exclusion, B/R/V budgets, stable per-citizen FIFO/role reservations, separate capacities/cancellations; R06–R07 boundary and saturation cases |
| A4 — citizen plans/store and fault lifecycle | A3 | Closed `citizen-plan/1`, exact dependency partition, bounded parser/evaluator, quarantine/use/delegation/retirement transitions, atomic disable/drain/source fencing; R04–R05 adversarial/lifecycle cases |
| A5 — provenance/replay/configuration/inspection | Contract design in A0; completion after A2–A4 | Strict v2 input/export rules, one-time legacy normalization, complete source graph, single-owner replay events, exact no-cache replays, read-only UI/headless status |
| A6 — integration and qualification | A1–A5; frozen Section 11.4 protocol and authorized finite campaign | All R1a scenarios/subcases and affected R1 checks, R01–R08 evidence, four-family/scaling/duration results, six fixed paired benefit endpoints, four separate conclusions, supported deployment guide and limitations |

A0 freezes the concrete selected contracts rather than deferring their design; A1 tests feasibility rather than claiming qualification. A2–A4 may be split into reviewable per-file operations but not parallel old/new runtime paths. A5 schema design can begin with stable A0 contracts; acceptance waits for implemented transitions. A6 cannot pass with universal bypass, missing live checks, incomplete statistical panels or only synthetic reuse.

| Remaining decision | Recommendation and consequences | Owner gate / completion evidence |
| --- | --- | --- |
| S: behavior/R1 RES-05 interpretation and proposed P1–P6 | Recommend the narrowed closed program contract, conservative retirement and off/fresh default until qualification. It changes sampling and may fail benefit; a requirement for fresh LLM generation each cadence blocks this route | Owner amendment decision; no specification edits/approval inferred here |
| E: bounded investigation | Recommend only after S, with 200 total attempts/two wall hours including deployment. Feasibility work is separate from production | Explicit owner execution authorization and A1 report |
| P: production refactor | Recommend only after narrowed G1 and measured G2 pass, with evidence reviewed. A useful program alone does not establish release benefit | Separate owner start call after A1; A2–A6 scope |
| Qualification scope/resources | Recommend fixed 10%/5% rule, 60-run reference panel at 1.5× under 72-hour/12,000-attempt cap; independent characterization budget. No post-result weakening | Freeze/authorize campaign before A6; incomplete cells remain NOT_RUN |
| R1 gameplay proposals | No R1a change to zero-authority blocking, election/protest thresholds, forceful removal, population/horizon/Boston interpretation or borrowing policy | Existing R1 owners/gates remain; this addendum neither reopens nor silently approves them |

Execution-dependent uncertainties have concrete owners: **A1** must establish useful valid programs within output limits, net-cost plausibility under narrowed dependencies/retirement, and protected single-daemon startup; test the current 192-token budget first and count any proposed enlargement. **A2/A3** must verify immutable ownership, bounded storage/failure behavior and fairness under the selected contracts. **A5** must enumerate known v1 file envelopes and validate one-time migration. **A6** must establish actual latency/memory/history limits, all six benefit endpoints and supported profiles. Recommendation on failure is to stop the affected gate, retain evidence and propose a versioned correction; these are proof obligations, not unresolved invitations to preserve obsolete internals.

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
| F04 cancellation authority | Sections 5.2/5.4: observer/draw/generation cancel separated; draw-local accounting under decision-wide caps | AT-09, 10a–d before/after response and before effects |
| F05 atomic disable | Section 6.2: namespace closure, selected/admitted distinction, drain, reservation release and late fencing | AT-13a–e |
| F06 separate capacities | Section 6.1: decision, generation and result limits; mayor reserve and fair service | AT-03a/b, 11a/b, 19 participation |
| F07 deployment | Section 7: pinned full-selector source findings, one protected daemon proposal, no extra model process, explicit feasibility blocker | A1 deployment gate; AT-12a–c/18 |
| F08 historical growth | Section 9: active indexes, immutable history/durable outcomes, incremental transactions and one migration contract | A2; AT-11c/15/17a; long-duration budgets |
| F09 replay ownership | Section 8.3: external facts versus transitions versus derived events, one author and no live cache | AT-15a–f |
| F10 performance/scaling | Sections 10–11: warming/order controls, four comparisons, independent populations, finite gates and separate conclusions | G1/G2; AT-19, R1 AT-26a–c |
| F11 versioned legacy inputs | Section 8.1: explicit known-v1 migration once, mandatory new fields, coherent bundle validation | A5; AT-17b/c |

### 13.3 R01–R08 resolution and planned acceptance evidence

R identifiers refer to this review, separately from the preserved F01–F11 matrix. The following extend existing parent scenarios, not a new permanent harness or claims of passed checks. They also extend the relevant R1 transaction, replay, failure and capacity regressions.

| Finding | Integrated correction | Planned evidence / gate |
| --- | --- | --- |
| R01 mutation isolation | Section 9.1: deep immutability, revocable path capabilities, frozen ingress/results/hooks, savepoint epoch invalidation; all writers migrate | A2; R1a-AT-20-R01a/b/c and R1 transaction/rollback regressions |
| R02 storage latency/recovery | Sections 9.2/9.4: one bounded worker/batch, bounded ingress and queries, explicit storage suspension/failure, finite tail repair/offline reconstruction | A2/A6; R1a-AT-11-R02a/b/c, R1 AT-26b |
| R03 commit/failure boundary | Section 9.3: durable marker irrevocable, uncertain results never replayed, post-commit publication/index failures preserve outcome | A2/A5; R1a-AT-15-R03a/b/c, R1 audit/finalization regressions |
| R04 closed language | Sections 2.3, 3 P3/P4: exact scalar paths/activity variants, closed grammar/type semantics, parser/fuel bounds and fault categories | A1/A4/A5; R1a-AT-04-R04a/b, R1a-AT-08-R04c, R1a-AT-15-R04d |
| R05 delegation/retirement | Section 2.4: consume once, retire before delegation, quarantine continuation, reject resurrection, no overwrite of active sample | A4/A5; R1a-AT-03-R05a/b, R1a-AT-07-R05c, R1a-AT-15-R05d |
| R06 attempt/replacement budgets | Sections 5.4, 3 P4: decision-wide B/R/V, predispatch reservations, permanently charged intent, zero-retry examples and exhausted replacement policy | A3/A5; R1a-AT-06-R06a/b/c, R1a-AT-10-R06d |
| R07 citizen fairness | Section 6.3: stable role/FIFO tickets at promotion/backend/body/delivery, no ticket reset on shortages, hits independent of backend slots | A3/A6; R1a-AT-11-R07a/b/c, R1a-AT-19-R07d |
| R08 fixed qualification | Sections 11.2–11.4: exact units/metrics, equal-seed paired ratios, fixed bootstrap rule, incomplete/unknown handling, six required endpoints and finite campaigns | A6; R1a-AT-19-R08a/b/c; no qualified benefit from G2 alone |

| New subcases | Setup and explicit expected outcome |
| --- | --- |
| R1a-AT-20-R01a | Handler retains nested actor/list/event/input/result values and modifies them after commit. Committed graph/root/audit unchanged; read-view writes and expired edit handles fail before writes |
| R1a-AT-20-R01b | Savepoint rollback restores root, counters/RNG, queue and emitted events. Handles acquired before/inside savepoint, shifted-list handles and wrong-thread handles all fail; only freshly reacquired open handles may write |
| R1a-AT-20-R01c | Try edits after seal during pending durability, after full rollback/failure and from retained hooks. No mutation of candidate/committed roots or bypass of action fence/journal; immutable old snapshots remain readable |
| R1a-AT-11-R02a | Slow storage resolves before five-second deadline: owner status/ingress responsive, last committed root visible, no simulated advancement/uncommitted effect, ordered buffered inputs resume once. Required-buffer saturation produces explicit failure, not dropped facts |
| R1a-AT-11-R02b | Stalled write/fsync/worker, query timeout and disk exhaustion hit fixed deadlines/byte bounds; no owner-thread block or unbounded queue. Distinguish known precommit failure from uncertain commitment; late callback cannot restart |
| R1a-AT-11-R02c | Lagged valid index repairs within all tail bounds; missing/corrupt base or inadequate space near 10 GiB stops live work. No negative result from incomplete coverage, no synchronous full rebuild; bounded offline operation cannot resume live run |
| R1a-AT-15-R03a | Inject failures before payload sync, before marker, during marker write/sync and after sync before acknowledgment. Only proven precommit cases are rolled back; uncertain cases block duplicate authorization and preserve diagnostic uncertainty |
| R1a-AT-15-R03b | Lose/duplicate acknowledgment; fail root publication after marker; fail index advancement after publication. Durable effect remains committed exactly once; repair cannot reexecute it, stale index cannot report authoritative absence |
| R1a-AT-15-R03c | Fail final manifest/terminal logging and replay verified prefix without live storage timing. Retain committed removal/financial outcome, mark incomplete suffix/health accurately; no invented terminal journal event or doubled commit command |
| R1a-AT-04-R04a | Test every runtime path/operator boundary, Boolean versus number, numeric lexeme/finite/range limits, null/missing/unknown fields, all activity variants and atomic↔non-atomic changes. Fixed journey/destination/civic/reason changes invalidate; they never become free variables |
| R1a-AT-04-R04b | Duplicate keys, invalid UTF-8, oversized/deep strings/containers/AST, invalid branches hidden behind short circuit, nine branches and out-of-snapshot targets are bounded rejections. Valid false guards use order/default correctly; owner responsiveness and primitive fuel bounds hold |
| R1a-AT-08-R04c | Separate valid no-action, model delegation, malformed source program, stored corruption and injected evaluator fault. Only implementation/integrity faults affect cache-malfunction policy; invalid model output uses declared B/R budget |
| R1a-AT-15-R04d | Replay scalar/variant boundary cases, branch order and cooperative-yield ordering with different wall timing; no live evaluator clock, backend or cache lookup |
| R1a-AT-03-R05a | Delegate then successful live program: exactly one old-source consumption and permanent retirement before live admission; new source quarantined then activated only on accepted immediate. Failure leaves old retired/slot empty; repeated delegation delivery causes no second call/use |
| R1a-AT-03-R05b | Exhaust third use, expiry/eviction, and attempt reinsert/reselect retired source after inputs match again. Durable retirement prevents resurrection; a distinct new sample is allowed without overwriting active bytes |
| R1a-AT-07-R05c | Reject/cancel/supersede source immediate or later reused action; no refund, continuation retires. Cancellation before evaluation admission consumes none. Accepted immediate that changes a fixed dependency still invalidates later applicability |
| R1a-AT-15-R05d | Replay quarantine, activation, delegation, retirement and duplicate consumption exactly once; deletion of disposable store cannot erase tombstones/source outcomes |
| R1a-AT-06-R06a | Reference B1/R0/V1: response A blocks fresh B; unsealed queued A transfers reservation to B; cache-hit A permits one fresh B. Failed voluntary replacement leaves valid A unchanged |
| R1a-AT-06-R06b | B2/R0/V1 and B3/R1/V2 execute the Section 5.4 A→B→C examples. All revisions share deadline/counters; C/D over budget reject, stale queued A never finalizes replacement |
| R1a-AT-06-R06c | Delegation, invalid output, compatibility rebinding and retry hit each exact B/R/V boundary; no new initial-attempt allowance per revision. Missing/invalid budget settings fail pre-run |
| R1a-AT-10-R06d | Cancel before sealed intent versus after durable intent/actual handoff; verify released reservation versus permanent allocation, known-not-sent/remote-uncertain accounting and late metric attribution without another effect |
| R1a-AT-11-R07a | Independent citizens waiting at promotion/backend/body stages; insert arrivals immediately before/after recurring releases. Older eligible ticket wins; blocked item retains its position and expiry |
| R1a-AT-11-R07b | Sustained hits compete with misses and ready live responses; hits progress during mayor's active HTTP, misses obtain freed backend/body resources, ready live results cannot be repeatedly overtaken |
| R1a-AT-11-R07c | Full buffers, pause/resume, retry/new revision and expiry: preserved versus new tickets follow exact rules, role reservations remain, replay reproduces grant order and no partial-reservation deadlock |
| R1a-AT-19-R07d | Publish per-actor/stage waits, eligible overtakes, losses and maximum gaps under sustained independent-citizen load; distinguish overload from policy starvation and fail unsupported capacity either way |
| R1a-AT-19-R08a | On controlled recorded measurement tables, verify W/O, equal-seed aggregation, 3,125 paired bootstrap enumeration, nearest-rank bounds and all six targets; no switching statistics after values are known |
| R1a-AT-19-R08b | Include startup source cost, invalid outputs, delegation/retry/replacement, late/canceled/uncertain calls; missing durations produce NOT_RUN/lower bounds. Early terminal, missing cell and exhausted campaign are retained and never replaced or assigned zero work |
| R1a-AT-19-R08c | Complete predeclared ordinary-city and recorded-input panels; report C→D separately from A→D/B→D and four separate conclusions. A good point estimate with a failing bound does not qualify; gate cannot inherit G2's small sample |

The existing AT-06 supersession-after-live-response fixtures explicitly use B2/R0/V1 (or the larger stated boundary fixture), not the B1 zero-retry reference. Existing AT-08 no-action population checks use accepted source-immediate activation. Existing AT-11 oversize-entry checks still distinguish bounded uncached delivery from oversized transport rejection. These clarifications preserve prior scenarios without contradictory budget or continuation assumptions.

## 14. Revision summary and documentation verification

The R01–R08 revision preserves the earlier native lifecycle, action fence, independent cancellation, atomic cache disablement, bounded capacities, history independence and replay ownership. It now specifies immutable/revocable mutation ownership; bounded storage and irrevocable commitment; a closed activity-aware language; permanent delegation/continuation retirement; decision-wide B/R/V budgets; citizen FIFO fairness; and frozen paired benefit estimands. P1–P6 remain unapproved, with investigation and production authorization explicitly separate. All 55 requirement IDs, 20 R1a scenarios, R1 scenarios and F01–F11 mappings remain traceable.

For this revision, newly performed read-only work reestablished HEAD/clean status and applicable instruction-file availability, reread R1/R1a requirements and plans/rules, and inspected relevant engine/state/audit, observation/resident/civic/action, inference/configuration/replay/telemetry code and historical acceptance/capacity reports. It confirmed actual alias-protection copies, synchronous audit durability, activity variants, current retry accounting and role-only scheduling. No new trace execution or feasibility analysis was performed; the 168-request/27-candidate calculations and pinned-upstream source investigation are retained from the prior planning revision and labeled accordingly. The narrowed grammar has not been measured against those traces. Historical application test/capacity results are not new results for this plan.

Documentation checks cover requirement/scenario completeness, both F01–F11 and R01–R08 mappings, milestone/authorization dependencies, relative links/internal section references, tables/examples, proposal-versus-requirement distinctions and the final file diff. Only this plan is to be changed and locally committed under the per-file rule after staged review. Specifications, R1 plan, runtime configuration and application implementation remain untouched. No application tests, feasibility probes, benchmarks, live workloads, services, dependency installation, production refactoring or test harness were run or created for this revision; no runtime correctness, feasibility, benefit or acceptance pass is claimed.
