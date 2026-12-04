# Run exports and analysis

`ai_autonomy.exports.export_run(source, destination, include_raw_prompts=True)`
creates a new export directory from a finalized audit run. The destination must
be separate from the source and must not already exist. An export never changes
the original run. An incomplete run, torn transaction, digest mismatch, missing
frozen snapshot or unresolved explicit entity reference rejects publication.

Each artifact uses UTF-8 JSON or JSONL.

| Artifact | Contents |
| --- | --- |
| `export-manifest.json` | Version, source commit/summary digests, reconstruction limits, counts and byte length/SHA-256 for each artifact |
| `decisions.jsonl` | One row per recorded frozen snapshot, including decisions that never obtained a model response |
| `entities.jsonl` | Retained final entity records, including tombstones, with ordered event-reference history |
| `links.jsonl` | Explicit event-to-entity references, causal references and correlation identities |
| `analysis-summary.json` | Terminal evidence, final state digest and complete per-actor/per-role inference accounting |
| `*.schema.json` | Schemas for the manifest, decision, entity, analysis summary and hook outcome versions used by this bundle |
| `audit/` | Unchanged original manifest, event stream and summary, when raw prompts are included |

The entity history is an index over retained records and events. It does not
invent missing intermediate entity images or infer causal effects from temporal
coincidence. Replay of the original configuration and logical inputs reconstructs
intermediate world states. Explicit event entity references and snapshot known
entity IDs must resolve to retained records, even after destruction or removal.
Correlation identities group related records; they are distinct from causal
references and are not proof that a policy caused an observed improvement.

## Frozen input and later labels

Every full training row preserves the original `input_json` byte-for-byte as a JSON
string, its SHA-256 digest, original snapshot/decision/actor identities and
observation provenance. These fields come only from the audited
`decision.snapshot`; final world state is never used to recreate an actor view.
Schema validation checks exact input digests, actor ownership, delivered evidence
and observation times. Rule selection and model attempts remain distinguishable.

A v2 decision carries a `hook_outcome` for each frozen LLM opportunity. Its
`raw_digest` links to the actor's original input. For `bound_raw` and
`unbound_raw`, the selected content is the row's `input_json`. For a
`transformed` outcome, `effective_json` contains the exact UTF-8 user message
text, including JSON quoting when the view is a string. `effective_digest`
hashes those UTF-8 bytes. A selected view that exceeds the context budget
retains its selection and request with an empty attempt list. A `skipped`
outcome has no request or effective content. A rule decision carries its
rule selection and a null hook outcome.

Model attempts preserve the actual serialized messages, model/digest/options,
prompt digest and raw recorded responses. Retries are associated with responses
between that attempt's start and the next start, so an earlier failed transport
does not incorrectly acquire a later attempt's output. Validation records expose
the actual proposal and accepted/rejected disposition. A snapshot without a
response or validation is still exported; absent values are explicit nulls or
empty arrays, not synthetic no-actions.

`later_outcomes` is separately labeled privileged analysis. It includes explicit
decision correlations, events referencing entities created by that decision,
their retained final records, inference disposition and terminal evidence. It
can contain hidden facts and observations obtained after the decision. These
labels must not be concatenated into the input when evaluating a model's
historical information. Broader complaint, policy, project, ledger and service
relationships remain accessible through retained entity records and event links.

For a fallback, the source audit ties the final cause to the lifecycle event
that triggered it. Both v2 export readers check the cause against the request's
attempt history and reconcile the totals for each actor and role. A context
budget failure precedes the first send. A queue timeout can also occur while
waiting for a retry. To distinguish an HTTP failure from a wall request timeout
for a recorded `transport_error`, the full audit carries the transport event
and its specific cause.

## Raw-prompt omission and replay

With `include_raw_prompts=False` (CLI `--omit-prompts`), snapshot `input_json`,
hook `effective_json` and model `messages` are null. Digests, provenance, decisions, model outputs and later labels remain.
The bundle omits the complete `audit/` directory because that stream and final
summary contain raw inputs. Its manifest explicitly declares that exact actor
context reconstruction and complete deterministic replay are unavailable;
the original run is required. Hashes are identifiers, not substitutes for the
omitted content. This option is not anonymization or removal of quoted content
from model outputs. Actor inputs contain simulated context; credential metadata
is sanitized when the original audit is created, not by rewriting exact prompts.

A full export retains byte-identical original audit files. Pass `audit/` to
`audit.read_events`, then replay using the matching engine build, configuration,
map, recorded hook outcomes and checked inference lifecycle. Replay consumes the
ordered selections offline and requires no experiment or research packages. Replay does not call Ollama. Exporting
records does not itself claim that a different code version will replay them.

## Completion and verification

Files are flushed and fsynced before publication. An `incomplete.json` guard
survives partial writes or failed finalization; consumers must not rely on the
manifest's `complete` field alone. `read_export_manifest(directory)` rejects the
guard, validates the manifest and every listed file's bytes/digest, and verifies
the embedded audit when present. Preexisting destinations remain untouched.
The exporter returns only after final publication and directory synchronization.

R1b bundles declare v2 manifest, training-decision, analysis-summary and
participation contracts, and retain entity-history v1. The reader checks the
shipped schemas, row identities, ordered opportunity links, admissions, attempts
and accounting for each actor and role. In full bundles it derives the rows
again from the included source audit and compares them to the published data.
The v1 reader uses the original manifest, decision, entity and historical
analysis-summary layouts for existing R1 bundles.

Export generation is an offline analysis operation that scans the audit and
retained state. It runs separately from the owner inference pump and adds no
world mutation or actor-query capability. Large runs require storage for both
their original audit and a full copied bundle; prompt omission reduces size but
also removes the reconstruction guarantee. Live memory retention and disk usage
are measured separately in the release workload evidence.

Owner evidence is under `.tmp/m10-exports-N5Dfh7yc/`; independent QA is under
`.tmp/qa-full-FF1seQD8/exports-corrected/`. Temporary fixtures cover exact inputs,
hidden later facts, tombstones, complete/omitted reconstruction, checksums,
incomplete sources, destination preservation and finalization faults.

## File-backed runs

Version 3 bundles commit both role bindings, the reviewed revision, the map frame
and digest, and the source initialization batch digest in the export manifest.
Each submitted attempt identifies its endpoint, model, pool, instruction digest
and serialized body digest. Completed attempts also record the model name
reported by Ollama and the identity check outcome.

A full bundle retains the exact TOML, map and both UTF-8 prompt files in
`audit/inputs/`. The reader reopens those bytes, reconstructs the configuration
and checks them against the first audit batch before deriving decisions.
Shared prompt files still produce an independently verifiable binding for each
role, including a configured role with no model requests. Run
`python -m ai_autonomy replay EXPORT/audit` on the recording build.

With `--omit-prompts`, the reader verifies the source recording before
derivation. The resulting bundle retains hashes and role-to-attempt joins.
`initialization.json` carries the original first batch of city initialization
events and its commit header. The reader recomputes the event and commit
digests and compares the role declarations and verification results with the
committed input event, including roles with zero attempts. The initialization
commit digest can also be compared with an independently retained source digest.
Checking the original bytes or replaying the city requires the full recording.
