# Actor action boundary, version 1

`ai_autonomy/actions.py` implements the M1 proposal schema and central registry.
It does not execute an action by itself. The authoritative engine owns scheduling,
request identity storage, staged transactions, audit publication and terminal
checks. Domain handlers add physical/resource rules at their owning milestones.

## Proposal and identity

An `ActionProposal` requires schema version `1.0.0`, actor and action type,
logical request ID, snapshot and decision IDs, an ordered tuple of known target
references, typed-domain parameter data, and integer `created_at` / `expires_at`.
The positive decision window is half-open: `[created_at, expires_at)`. All fields
are explicit; extras, numeric-string coercion, boolean timestamps, duplicate
JSON keys, duplicate targets and nonfinite parameter values are rejected.
References cannot contain leading/trailing whitespace.

`ActionProposal.model_validate_json` is the external JSON entry point. It rejects
ambiguous duplicate keys before Pydantic validation. `semantic_digest()` computes
SHA-256 over sorted-key, compact, finite UTF-8 JSON for the entire envelope. A
changed snapshot, decision window, target, parameter or action changes that
fingerprint. `identity_key()` encodes `[actor_id, request_id]`; the containing
world state supplies run scope. The engine checks stored request identities
before deciding whether to return an identical retry's prior disposition or
reject changed-content reuse. A genuinely new request remains distinct.

Proposal objects are frozen, but Pydantic does not recursively freeze dictionary
children. The engine must clone/reparse external inputs on admission and retain
its own copy. Registry validation reparses the envelope and supplies a separate
validated parameter object. Handlers use that object, never unvalidated raw
parameter dictionaries. No mutable proposal object may cross a live transport
boundary into the engine's owned state.

## Registry integration

Trusted domain registration is explicit:

```python
registry.register("no_action", {"resident", "mayor"}, NoActionParameters, handler)
registered, parameters = registry.validate(proposal, state, now)
# Only inside the engine's staged transaction after validation:
registered.handler(transaction, proposal, parameters)
```

Registration requires a unique action name, resident/mayor roles, a strict
Pydantic parameter schema that forbids extra fields, and an internal callable.
`ActionParameters` supplies the required model configuration. The empty
`NoActionParameters` represents a deliberate model no-action; technical fallback
is a separate inference disposition and cannot manufacture such a decision.
`names_for_role()` returns sorted names for actor-view construction. It is not
a generic permission-changing or runtime registration endpoint.

Dispatch's unit assignment capability is not an actor role and cannot be
registered as a public actor capability. Operator commands have a separate
schema/engine path. Neither model output nor report text can register Python,
patch world state, add capabilities or choose another actor's decision.

## Commit-time checks

`validate` performs no state mutation and never invokes a handler. It rejects:

- Terminal, paused or initializing runs, unknown actions, unavailable or removed
  actors, and actions outside the actor's registered role.
- Missing/mismatched actor decision snapshots, altered decision windows,
  proposals before their window or at/after expiry, and actions absent from
  the frozen snapshot's offered action-name list.
- Any target absent from the frozen snapshot's `known_ids`. A hidden existing
  entity and an invented entity receive the same `unknown_target` disposition.
  Later reports do not expand the prior snapshot's knowledge.
- Mayor actions while the server is unavailable or whose snapshot server epoch
  differs from the current epoch. A restored server cannot revive old work.
- Parameters that violate the registered action's closed, strict schema.

The world interface uses `lifecycle`, `entities`, `snapshots`, `mayor_available`
and `server_epoch`. Actor entities declare `kind` and boolean `available`, with
optional removal/tombstone flags. Each snapshot carries actor/decision IDs,
creation/expiry times, known IDs, offered action names and the mayor server epoch.
Snapshot construction and exact serialized-input provenance are engine and
observation responsibilities.

Handlers must validate current location, access, resources, capacities and
other domain prerequisites in the same transaction. Any entity reference inside
parameters must also be declared in `proposal.targets` and validated against its
permitted target kind. The central registry cannot infer the meaning of arbitrary
parameter field names. A known historical target may be valid for a query or
complaint; handlers determine whether a tombstone is actionable without using
world existence to grant new knowledge. Rejection raises `ActionRejected` with
stable `code` and safe `message`; the engine records the no-effect disposition.
Raw model text is not echoed in these actor-facing parameter error messages.

## Temporary verification

The focused temporary harness under `.tmp/actions-m1-u7orhlVG/` passed 69 checks
covering schema closure/duplicates/types, role/snapshot/window/server gates,
unknown-target indistinguishability, deterministic identity, typed domain
parameters and no mutation/handler invocation during validation. These checks
are M1 boundary evidence, not acceptance of later resident/government actions.
No permanent harness was added. Integrated transaction, retry/audit and replay
behavior remains the engine's M1 gate.
