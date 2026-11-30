# R1 implementation progress

Updated 2026-11-30. The project owner instructed: “Start implementation of `R1`
under the exact approved `plans/R1.md`.” This supplies the separate start
instruction required by M0. The approved plan and requirements remain unchanged;
this record tracks execution without rewriting their approval history.

## M0 — complete

The first implementation increment delivers M0's foundations:

- Exact Python and browser dependency manifests and transitive locks, with a
  rechecked Debian/x86_64 startup platform and executable compatibility evidence.
- [Foundational contracts](contracts.md) for identity, ownership, capability
  boundaries, atomic audit/state publication, deadline-first ordering, snapshot
  provenance, replay, and per-actor/per-role inference telemetry.
- A [strict configuration validator](../ai_autonomy/config.py), generated
  [JSON Schema](../schemas/startup-profile-v1.schema.json), and a versioned
  [provisional startup profile](../scenarios/provisional-v1.json).
- An [unresolved-decision register](decisions.md) covering every plan Section 5
  topic, its owning gate and required artifact. Performance and unknown domain
  settings remain explicitly unresolved; no qualified model or playback range
  is claimed.
- [Acceptance/recorded-response fixture design](acceptance-design.md), including
  invalid thresholds, rates, durations, resource bounds, map references,
  connectivity and removal conditions. Map/domain checks remain assigned to
  their later owners, not marked passed in M0.

The profile validator can be used now:

```sh
uv sync --locked
uv run --locked python -m ai_autonomy.config validate scenarios/provisional-v1.json
```

See [setup](setup.md) for the complete pinned tool/dependency instructions.
The validator reports provisional/unqualified status; it does not start a city.
Nullable tuning fields are intentionally unsuitable for a production run until
component readiness and qualification gates resolve them.

## Verification evidence

All checks below were executed on the selected development environment. Scratch
artifacts are local and ignored by Git, preserved according to repository rules.
There is no permanent package-wide test harness.

| Evidence | Result | Preserved artifact |
| --- | --- | --- |
| Clean locked Python install, dependency consistency, lock consistency | Passed; 24 installed packages, 26 lock entries including platform alternatives/project | `.tmp/m0-dependencies-NYslAR/compatibility-report.json` |
| npm locked install, strict TypeScript compilation, Vite production build | Passed | `.tmp/m0-dependencies-NYslAR/` |
| FastAPI/Pydantic/httpx boundary compatibility and WebSocket transport import | Valid request accepted; extra field rejected with HTTP 422; sansio import passed | Same dependency evidence directory |
| Chromium/Three.js WebGL2 compatibility | One rendered draw call in software WebGL2; no FPS qualification | Same dependency evidence directory |
| Profile validation and serialization | 243 checks passed: valid mixes, bounds, cross-field relationships, missing/extra keys throughout, duplicate keys, immutability, CLI and schema regeneration parity | `.tmp/r1-m0-FvI4bqEI/config-results.json` |
| Independent Draft 2020-12 schema verification | 14 checks passed using jsonschema 4.26.0: schema validity, valid profile and negative structural cases | `.tmp/r1-m0-FvI4bqEI/schema-results.json` |
| Source style and installed dependencies | Ruff lint/format, `uv lock --check`, `uv pip check` passed | Commands reproducible from checkout |
| Independent M0 review | No remaining material findings after strict integer/boolean literal validation fix | Reviewed source and documents in this increment |

The dependency probe emitted a temporary bundle-size warning and a deprecated
legacy WebSocket implementation warning; setup documents the tested sansio
transport and limits. Neither warning is hidden as application acceptance.
The code/profile/schema/lock hashes and baseline revision are preserved in
`.tmp/r1-m0-FvI4bqEI/provenance.json` to identify this increment's verification
inputs without pretending a production engine build exists.

## Next gate and remaining scope

M1 is next: authoritative engine lifecycle, deterministic scheduling, entity
registry/tombstones, action validation and atomic commits, append-only audit,
terminal latch, and headless replay. No M1 runtime behavior is implemented or
claimed by this increment.

M2–M3 then supply geography, observation and resident contracts. The early
M7a inference workload gate remains after M1–M3 and before full integrated
qualification; it is not postponed behind M4–M6. Dispatch, finances, hazards,
civic removal, live inference, the complete Three.js client and exports retain
the exact dependency sequence and scope in the approved plan.

No AT-01–AT-26 functional scenario or R1 performance envelope is marked passed.
Full R1 remains incomplete until the plan's Section 7 release gate is satisfied.

## M1 — complete (2026-11-30)

The authoritative owner, serializable entity registry/tombstones, independently
seeded random streams, phase scheduler, immutable identity/horizon, transactional
action validation, durable audit and same-engine replay are implemented. See
[engine](engine.md), [actions](actions.md), and [audit](audit.md).

Independent QA passed 73 checks, recorded in
`.tmp/qa-full-FF1seQD8/M1-verdict.json`. QA found and verified fixes for retained
transaction references mutating committed state, mutable horizon, replay missing
silent state divergence, failed final synchronization appearing complete, and
mismatched engine/audit identities. Owner checks add 69 action checks, 55 audit
checks plus fault regressions, and duplicate-action/pause/stop/replay/RNG/tombstone
component evidence under `.tmp/actions-m1-u7orhlVG/`, `.tmp/m1-audit-ZA1X9YWx/`,
`.tmp/m1-audit-fix-qBdRWohh/`, and `.tmp/r1-full-wZrjLaVN/`.

These are M1 synthetic/component checks for initial portions of AT-12 and
AT-22–AT-26, not claims of completed city scenarios. M2 map, routing, dependency
and observation implementation is now in progress. Earlier “next gate” text
records the M0 checkpoint; this entry supersedes that checkpoint's status.

## M2 — complete (2026-11-30)

The offline Boston map, deterministic routing/dependency queries, run-scoped
physical city, valid witness/camera detection, delayed/local delivery, hypotheses
and frozen actor contexts are implemented. Map and observation/input/snapshot
schemas are delivered. See [geography](geography.md), [city binding](city.md),
and [observations](observations.md).

Independent QA passed 51 tests plus four schema parity checks; evidence is
`.tmp/qa-full-FF1seQD8/M2-verdict.json`. It verifies route costs against an
independent algorithm, references/connectivity, hidden-event isolation, local
perception during communications failure, delayed/conflicting evidence, immutable
snapshot provenance and negative tampering cases. QA corrections prevent cameras
from smelling gas and preserve witnesses' local knowledge when remote reporting
fails. Owner evidence includes 974 map assertions and 13 observation checks in
`.tmp/geography-m2-ct5hf7QC/` and `.tmp/m2-observations-k9lC1oxo/`.

AT-18–AT-19 pass at the M2 component level; integrated domain/live-context
acceptance remains later. The bundled map is version 1.0.0. The M0 provisional
map reference 0.1.0 remains historical and is not silently treated as compatible.
M3 now introduces a new map-compatible resident development scenario.

## M3 — complete (2026-11-30)

Resident initialization, fixed driver assignment, physical daily life, movement,
needs, household finances, factor-based satisfaction, pure filtered-input rules,
complaints/report histories, local organizing and shared civic action interfaces
are implemented. See [resident rules](residents.md) and [runtime settings](runtime.md).
The map-compatible development scenario is explicitly unqualified; LLM residents
retain their driver while M7a/M7 adds their live decisions.

Independent M3 QA passed 36 checks; the broader regression passed 164. Evidence:
`.tmp/qa-full-FF1seQD8/M3-verdict.json` and
`.tmp/qa-full-FF1seQD8/regression-m3/result.txt`. Owner checks passed 30 cases in
`.tmp/residents-m3-17Seo7I4/final-results.json`. QA fixes prevent remote unobserved
home damage changing known displacement/satisfaction, shopping at unavailable
sites, forwarding evidence newer than the frozen decision input, and unrelated
protest-leave actions canceling travel.

An engine-only 100-resident mixed probe advanced 600 simulated seconds in
24.31 wall seconds with approximately 55 MiB peak RSS and 50 active snapshots.
`.tmp/r1-full-wZrjLaVN/m3-engine-probe.json` is development evidence only, with no
live inference, UI, integrated domains or support-envelope claim.

M7a representative inference measurements now proceed alongside M4 dispatch and
M5 finance/government/projects, as specified by the approved dependency sequence.
Civic initiation exists; successful removal predicates remain M8 work.
