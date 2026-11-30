# Authoritative engine v1

`ai_autonomy.engine.Engine` implements the M1 owner, scheduler and transaction
boundary; domain modules register named handlers and removal evaluators. The
engine is usable without HTTP, Three.js or Ollama. Runtime state is represented
by `WorldState`, independently of the immutable startup profile.

## Ownership and transactions

Construct the engine on its owning thread. Other threads must enqueue messages
for admission by that owner. `state` returns a detached copy for inspection.
`initialize(prepare)` is available only before `start()`. Domain handlers receive
a `Transaction` containing a detached candidate state; successful publication
copies it again, so a retained callback reference cannot mutate committed state.
Changes and emitted records are validated/serialized and durably written through
the audit writer before publication. Exceptions fail the engine closed, except
explicit action rejections, whose speculative changes are discarded and whose
no-effect disposition is logged. Identity, seed and horizon are immutable.

`Transaction.schedule(at, phase, kind, payload, domain_key)` stores serializable
work in world state. It cannot schedule into the past or an already opened phase.
Only trusted domain modules register handlers; this is not an operator or model
capability. Public input admission schedules unopened timestamps. Phase 1 work
is reserved for closing civic processes after the deadline barrier, never
ordinary actions, hazards, admissions or observations.

Entity IDs combine run identity, kind and a deterministic per-kind sequence.
Removal creates tombstones with cause/time and retains the original record.
Randomness uses SHA-256 counter streams (`rng-v1`, seed, domain name, draw index),
so unrelated event/audit counts cannot change a domain's draws.

## Advancement and terminal ordering

`step()` advances to the earliest queued timestamp or horizon, whichever is
first. It never jumps past a scheduled deadline. Before any task at T, all
registered deadline evaluators inspect detached copies of S(T−), with evaluation
time T, and all successful causes are collected before terminal publication.
Tasks then execute by phase, domain key, kind and per-kind sequence:

1. Civic deadline barrier and failed-process closure.
2. Environment/dependencies.
3. Operations.
4. Deliveries and decisions (domain keys place delivery before decisions).
5. Horizon completion.

Every transaction in phases 2–4 invokes all immediate evaluators before another
transaction. Those evaluators may report already-effective conditions, never
mature future deadlines. Removal clears pending domain work, writes one terminal
event with all effective causes, and finalizes once. Horizon completion only
happens if no removal has terminated the run. There is no successor mayor.
Later civic modules own vote/protest/control predicates and continuity history;
M1 synthetic predicates verify the interface, not completed civic acceptance.

`run_until(until, max_steps=...)` performs only complete timestamps. If no work
is scheduled before `until`, it leaves the clock at its last committed boundary;
it does not fabricate idle domain transactions.

## Inputs, actions and lifecycle

`operator` is a closed union of pause/resume/stop/playback, with a logical command
identity and conflicting-reuse rejection. The API later adds typed environmental
injection through its own admission boundary, never arbitrary schedule access.
Pause rejects domain transactions and prevents the next timestamp. Audit-only
input bookkeeping and internal future-work admission may continue. Stop works
while paused and terminal runs cannot resume. Playback affects wall pacing only;
the configured supported envelope is enforced at the command boundary.

`submit` serializes an action immediately and schedules phase 4 at the next
unopened timestamp. The [action registry](actions.md) revalidates the frozen
snapshot and current conditions at commit. Engine-owned request identity stores
both accepted and rejected dispositions. Identical retries never repeat effects;
changed semantic content is rejected. Domain handlers receive validated typed
parameters. Direct emergency-unit operations are internal capabilities.

M7 owns bounded asynchronous holding, lifecycle accounting, cancellations and
availability invalidation. The scheduler itself never waits for model output.

## Audit and replay

[Audit v1](audit.md) defines durable transaction batches, incomplete manifests,
reader integrity checks and failure behavior. In-memory audit is available for
headless component checks. An audit failure leaves terminal `system_failure`
and process diagnostics, without falsely claiming the failed event was written.

`replay.replay(factory, records, input_handlers=...)` reconstructs the same
initialization and invokes the engine for each recorded input and clock boundary.
It does not apply recorded state patches or trust recorded action acceptance.
Logical equality includes state digests, rejected/accepted actions, causal links
and terminal evidence; wall timestamps are excluded. The original logical run
ID is retained inside an isolated replay instance for exact comparison; replay
output must use a separate directory. New live runs always get new IDs.
Additional recorded lifecycle kinds require explicit handlers, not ignored input.
Live inference is disabled by the replay factory. M7 supplies inference handlers;
M10 verifies full city replay and export reconstruction.

## Lifecycle extension and active-context retention

Trusted components may register `terminal_hooks(transaction, reason)` to close
pending domain work inside the terminal transaction, and
`action_outcome_hooks(transaction, proposal, disposition)` to account for a newly
accepted/rejected action before immediate removal evaluation. Duplicate retries
and conflicting identity reuse do not invoke outcome hooks or double-count a
model opportunity. Hooks stage changes only; asynchronous transport cancellation
occurs outside the engine. System failures that prevent a terminal transaction
require the owning transport runner to cancel work without using the failed log.

After a nonsuccessful deadline barrier, the engine retires in-memory snapshots
whose decision windows have expired. Exact input and provenance remain in the
append-only decision.snapshot audit records; retirement records retain their
IDs/digests. A successful civic barrier finalizes immediately without later
retirement. Pause freezes retirement. Late proposals receive decision_expired,
not a fresh context, and idempotent request dispositions remain retained. This
bounds active snapshot storage by decision lifetime rather than total run time;
report/request retention and complete workload memory remain M10 measurements.

Delivery hooks run inside the observation transaction so independent dispatch
can react to newly received evidence without scanning privileged incident truth.
State-change hooks run after each phase 2–4 domain mutation and before the
already-effective removal check. Civic continuity uses this hook to start/reset
timers and schedule deadlines. Hooks do not run for admission/audit-only
transactions or settle future deadlines; the phase-1 barrier remains unique.
Canonical state hashing reads the isolated candidate directly, avoiding an
additional recursive serialization copy while preserving both ownership copies.
