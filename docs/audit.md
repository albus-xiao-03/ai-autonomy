# Audit format v1.0.0

M1 implements UTF-8 JSONL transaction framing in `ai_autonomy/audit.py`.
`AuditWriter(run_id, directory, metadata)` exclusively creates a new run
export directory; existing paths are rejected without modification. The
constructor writes an incomplete `manifest.json` before opening `events.jsonl`.
`MemoryAudit(run_id, metadata=None)` implements the same contract without disk
persistence for isolated headless verification.

## Publication boundary

The engine stages changes privately and calls
`append_batch(sim_time, phase, events, state_digest)` before publishing them.
The writer validates and serializes the complete batch, appends its event records
and final commit marker, flushes, and calls `fsync`. It returns copied event
records only after successful persistence. The writer never mutates engine state.
An empty event list still creates a commit marker for a state-only transaction.

If any validation/write/flush/fsync step fails, `AuditFailure` is raised and the
writer becomes unusable for further appends or finalization. The engine must
report unrecoverable system failure without acknowledging or publishing the
staged effects. Available structured diagnostics retain operation and exception
class, without exposing payload or credential values. Disk diagnostics are best
effort; their failure is exposed in `diagnostic_failures`, never treated as a
successful replacement for the audit stream.

A run directory contains normal runtime output, including uniquely named
`.pending` files when an atomic write fails. These artifacts are preserved for
diagnosis. No previous run is resumed, truncated or overwritten.

## Records and batch framing

An event specification contains `event_type` and optional `source` (default
`engine`), `classification` (default `truth`), `entity_refs`, `causal_refs`,
`correlation_id`, and an object `payload`. Unknown fields are rejected.
Classification is one of `truth`, `observation`, `hypothesis`, `operator_input`,
or `analysis`. Text remains data; the audit layer never executes it.

The normalized record adds:

| Field | Meaning |
| --- | --- |
| `schema_version` | `1.0.0` |
| `record_type` | `engine_event` |
| `run_id`, `event_id` | Run identity and `{run_id}/event/{sequence}` |
| `sequence` | Positive, contiguous domain-event sequence, independent of entity IDs |
| `batch_id` | Positive, contiguous transaction sequence |
| `sim_time`, `phase` | Nonnegative integer simulation seconds and phase 0–5; phase 0 is boundary/initialization bookkeeping |
| `wall_time` | UTC RFC 3339 timestamp, separate from simulation time |

Each batch ends with one `batch_commit` record containing run/schema identity,
`batch_id`, `first_sequence`, `event_count`, simulation time/phase, the supplied
canonical state digest, digest of the complete normalized event list, previous
commit digest, and its own commit digest. The first previous digest is 64 zeroes.
Commit-marker hashing excludes its own `commit_digest` field. Markers are not
returned as domain events and never change domain ordering or entity allocation.

`canonical(value)` uses compact JSON, sorted string object keys, preserved list
ordering, UTF-8 and finite numbers. Arbitrary Python objects, non-string keys,
NaN and infinities are rejected. `digest(value)` is SHA-256 over those UTF-8
bytes. Wall times are included in integrity hashes, but logical replay comparison
must exclude them as defined in `contracts.md`. A state digest validates the
caller-supplied state identity; the reader cannot independently derive state
from a digest alone. The engine/replay layer is responsible for that comparison.

## Finalization and failure

`finalize(summary)` durably writes `summary.json` first, adding fixed schema,
run and `run_summary` identity fields. It then atomically replaces the manifest
with a complete version containing event/batch counts, final commit/state digest,
summary digest and finish time. Atomic JSON writes fsync the new file before
rename and fsync the containing directory afterwards. Completion is latched once.
Before publishing completion, finalization durably prepares an incomplete
manifest rollback and an unfinished-finalization guard. Only after the complete
manifest sync succeeds is the guard removed and that removal synchronized.
On failure, the prewritten rollback replaces the visible manifest using a rename
before attempting any new write/fsync. Thus a persistent fsync failure cannot
prevent restoration merely because a newly written rollback cannot be synced.
The reader also rejects an unfinished guard even if rollback rename is unavailable.
Diagnostic failures remain visible. Storage that refuses every subsequent
mutation cannot be promised a successful repair; its incomplete guard and
available artifacts are retained rather than claiming a complete export.

`close()` releases resources without finalization. Finalized, closed or failed
writers reject later appends; no transport callback may reopen the run.
Finalization failure leaves the run incomplete and must surface as fatal even
when terminal domain evidence was already durably appended.
`fail(reason)` marks an engine-origin failure through the same incomplete-state
and diagnostic path. The supplied reason text is not persisted because exception
messages can contain credentials. A late failure cannot alter a finalized run.

Metadata is supplied explicitly by the engine. The writer never scans process
environment or host configuration. Credential-named metadata fields are redacted;
HTTP(S) metadata URLs omit embedded credentials and query parameters. This is a
defensive safeguard, not permission to feed credentials into event payloads.
Exact actor decision inputs remain unchanged and must come from the permitted
snapshot builder, not privileged configuration or unrelated secrets.

## Reading and evidence

`read_events(directory)` rejects incomplete manifests by default. It validates
supported schemas, field sets, identities, contiguous event and batch sequences,
UTC wall time, simulation-time monotonicity, event/transaction time agreement,
batch hashes/chaining, final counts, and summary integrity. Duplicate JSON keys,
uncommitted records, missing final newline and corrupt records are rejected.
A valid prefix followed by a torn tail is not accepted as a complete run.

`read_events(directory, require_complete=False)` allows inspection of an
unfinished run but still rejects torn/corrupt framing. It does not certify exact
replay or imply that a batch whose write failed was published by the engine.
After an abrupt crash or persistence failure, inspection cannot infer the engine's
last in-memory acknowledgment from storage alone; the run remains incomplete.

The M1 temporary checks in `.tmp/m1-audit-ZA1X9YWx/` passed 55 cases covering
normal batches and empty transactions, immutable returned records, schema/type
rejection, existing-path protection, incomplete/closed/finalized states, injected
append fsync and summary-write failures, torn tails, and six corrupt-record
variants. Ruff lint/format checks pass. Engine atomicity/replay and later domain
acceptance require their own integrated checks; these audit checks are not full
R1 acceptance or a permanent test harness.

Independent QA found and reproduced a completion bug when directory fsync failed
after the complete manifest rename and all subsequent fsync calls also failed.
The prewritten rollback/guard protocol fixes that case. The fresh regression in
`.tmp/m1-audit-fix-qBdRWohh/` passes all five independent audit cases, the original
55 cases, and four additional cases for guard-removal sync failure, rollback
rename failure, engine-origin failure and a late failure after finalization.
Independent rerun `.tmp/qa-full-FF1seQD8/audit-fixed-1/result.txt` passes 5/5.

## Disk retention and analysis

Production `AuditWriter` retains no historical event list in memory and keeps
only its last commit for chain/time validation. Monotonic event/batch counters
come from its manifest. Calling `.records` explicitly verifies and reads the
disk stream; ordinary live appends do not reread it. `MemoryAudit` deliberately
retains full history for isolated replay and temporary verification. Independent
QA verifies thirty durable batches, contiguous identities, detached reads and
the zero-event/one-commit writer cache. Complete offline analysis can require
memory proportional to the audit; long-run world/entity/request history also
remains retained. Reference measurements disclose those separate costs.

See [exports](exports.md) for verified bundles, exact actor input provenance,
separate later labels and the limitations of omitting prompts.

## Observation-filter audits

A new inference run records its hook contract and binding in both the manifest
metadata and the committed inference configuration. Each frozen LLM opportunity
has one ordered `inference.hook_outcome` linked to its snapshot, raw digest
and selected input. An admitted physical send commits its external ingress,
attempt ordinal and exact messages in one batch immediately before HTTP client
entry. Disk-backed engines keep a committed ingress counter and load
`engine.inputs` on explicit inspection.

On a hook failure the last healthy batch records the snapshot, failure,
cancellations and terminal evidence together. Inspect the incomplete prefix
with `read_events(directory, require_complete=False)`. A failed write has
only best-effort process diagnostics for the candidate. Finalized replay
consumes the recorded outcomes at decision time and verifies events, cursor
exhaustion and the final state digest. It needs the matching build and audit
and runs with the original experiment and backend offline.
