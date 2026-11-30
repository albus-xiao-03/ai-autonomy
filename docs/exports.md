# Run exports and analysis

`ai_autonomy.exports.export_run(source, destination, include_raw_prompts=True)`
creates a new export directory from a finalized audit run. The destination must
be separate from the source and must not already exist. An export never changes
the original run. An incomplete run, torn transaction, digest mismatch, missing
frozen snapshot or unresolved explicit entity reference rejects publication.

The export contains UTF-8 JSON/JSONL files:

| Artifact | Contents |
| --- | --- |
| `export-manifest.json` | Version, source commit/summary digests, reconstruction limits, counts and byte length/SHA-256 for each artifact |
| `decisions.jsonl` | One row per recorded frozen snapshot, including decisions that never obtained a model response |
| `entities.jsonl` | Retained final entity records, including tombstones, with ordered event-reference history |
| `links.jsonl` | Explicit event-to-entity references, causal references and correlation identities |
| `analysis-summary.json` | Terminal evidence, final state digest and complete per-actor/per-role inference accounting |
| `*-v1.schema.json` | Strict manifest, training-decision and entity-history JSON Schemas |
| `audit/` | Unchanged original manifest, event stream and summary, when raw prompts are included |

The entity history is an index over retained records and events. It does not
invent missing intermediate entity images or infer causal effects from temporal
coincidence. Replay of the original configuration and logical inputs reconstructs
intermediate world states. Explicit event entity references and snapshot known
entity IDs must resolve to retained records, even after destruction or removal.
Correlation identities group related records; they are distinct from causal
references and are not proof that a policy caused an observed improvement.

## Frozen input and later labels

Every training row preserves the original `input_json` byte-for-byte as a JSON
string, its SHA-256 digest, original snapshot/decision/actor identities and
observation provenance. These fields come only from the audited
`decision.snapshot`; final world state is never used to recreate an actor view.
Schema validation checks exact input digests, actor ownership, delivered evidence
and observation times. Rule selection and model attempts remain distinguishable.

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

## Raw-prompt omission and replay

With `include_raw_prompts=False`, snapshot `input_json` and model `messages` are
null. Digests, provenance, decisions, model outputs and later labels remain.
The bundle omits the complete `audit/` directory because that stream and final
summary contain raw inputs. Its manifest explicitly declares that exact actor
context reconstruction and complete deterministic replay are unavailable;
the original run is required. Hashes are identifiers, not substitutes for the
omitted content. This option is not anonymization or removal of quoted content
from model outputs. Actor inputs contain simulated context; credential metadata
is sanitized when the original audit is created, not by rewriting exact prompts.

A full export retains byte-identical original audit files. Pass `audit/` to
`audit.read_events`, then replay using the matching engine build, configuration,
map and recorded inference lifecycle. Replay does not call Ollama. Exporting
records does not itself claim that a different code version will replay them.

## Completion and verification

Files are flushed and fsynced before publication. An `incomplete.json` guard
survives partial writes or failed finalization; consumers must not rely on the
manifest's `complete` field alone. `read_export_manifest(directory)` rejects the
guard, validates the manifest and every listed file's bytes/digest, and verifies
the embedded audit when present. Preexisting destinations remain untouched.
The exporter returns only after final publication and directory synchronization.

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
