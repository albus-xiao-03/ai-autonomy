# R1 M0 decisions and unresolved choices

Version: 1.0.0. Date: 2026-11-30. Baseline: the unchanged approved
[plan](../plans/R1.md) and [requirements](../specs/R1.md).

M0 settles configuration and interface foundations only. The bundled
[profile](../scenarios/provisional-v1.json) is **provisional and unqualified**,
not an approved gameplay default or runnable simulation. All R1 capabilities
and AT-01–AT-26 remain in scope. No domain or performance acceptance passes
are claimed here. The next dependency gate is M1.

## Selected foundations

The initial development platform is Debian 13 x86_64, CPython 3.14.10,
Node 24.22.3/npm 11.21.3, Chromium 156.0.8078.114, and Ollama 0.40.19.
[Setup and dependency evidence](setup.md) records exact direct and transitive
pins. This is the selected startup platform; a supported complete workload
requires M10 qualification. FastAPI, Pydantic, httpx, uvicorn, TypeScript,
Vite and Three.js are selected for the proposed architecture. No web service
or renderer is implemented in M0.

[Contracts v1](contracts.md) fixes single-owner transactions, separate actor
and privileged views, identity, snapshot provenance, replay comparison, and
the approved deadline-first scheduler ordering. These are implementation
contracts, not claims that an engine already enforces them. Contract versions
are separate from implementation and profile versions.

Configuration schema v1.0.0 uses strict, frozen Pydantic records, rejects
unknown keys and duplicate JSON keys, and requires every field explicitly.
Nullable fields represent unresolved choices; a missing field is an error.
Nested records and immutable tuples prevent ordinary in-place mutation.
The engine must receive validated configuration and must not use Pydantic
unchecked construction/copy operations to admit external data.

The generated [JSON Schema](../schemas/startup-profile-v1.schema.json) is
Draft 2020-12 with a stable URN. It describes structural constraints. The
[Python validator](../ai_autonomy/config.py) additionally enforces escalation,
hysteresis, endpoint and budget/playback relationships. JSON Schema validation
alone is not runtime admission. Regenerate the schema with:

```sh
uv run --locked python -m ai_autonomy.config schema > schemas/startup-profile-v1.schema.json
uv run --locked python -m ai_autonomy.config validate scenarios/provisional-v1.json
```

Schema v1 is intentionally the **provisional startup** contract. It cannot
label a profile qualified or a planned map bundled. Later component contracts
must add semantic readiness validation; a successful M0 validation does not
permit starting a production run with null tuning or nonexistent map data.
Schema changes require a documented version and regenerated artifact. Existing
recorded configurations retain their original version; never silently fill
unknowns or reinterpret them during replay. M0 does not invent placeholders
for a nonexistent map's entity IDs, server location, or dependency graph.

## Units and initial bounds

- Time is integer simulated seconds, separate from positive finite wall-second
  timeout values. Resolution is one second; horizon and all supplied civic,
  response, restoration and decision durations must be positive.
- Counts and capacities are integer values, never booleans or numeric strings.
  Population must be nonempty; all-rule and all-LLM profiles are legal. The
  bundled proposed default contains 50 of each. Initial FD/PD/EMT counts are
  each at least one. Operational availability is a later scenario invariant.
- Scores and dissatisfaction thresholds are finite 0–100 points. Dissatisfaction
  is interpreted as 100 minus satisfaction in the proposed rule profile.
  Complaint threshold < protest threshold < 100; supplied protest exit threshold
  must be below protest entry. A supplied urgent-request cost is strictly positive.
- Electorate fractions are integer basis points in (0, 10000], avoiding float
  rounding of percentage boundaries. 2000 means 20%. Vote passage remains a
  strict integer majority, not a configurable inclusive 50% comparison. Rounding,
  eligibility, and empty-electorate handling are M8 semantics.
- Money is nonnegative integer USD cents at startup. Unpaid obligations and
  commitments are later ledger records; they are not negative startup cash.
  Periods are positive seconds. A configured zero receipt or zero backup capacity
  is meaningful; a null amount or capacity is unknown, not zero.
- Rates are finite and nonnegative per simulated day; supplied travel speeds and
  organizing reach are positive meters/second and meters. Hazard formulas and
  type-specific rates await M6. All five hazard categories and both independent
  failures remain listed regardless of stochastic occurrence settings.
- Inference concurrency, queue/holding capacity, per-actor outstanding limits,
  context/output budgets, cadence and expiry are positive when supplied. Retry
  counts may be zero. Output budget must leave input context space; actual
  token counting and truncation are M7 work. Ollama endpoints must be HTTP(S)
  origins without embedded credentials, queries, fragments, or API paths.
- Playback is simulated seconds per wall second. Candidate bounds are either
  both unknown or positive and ordered; an initial value must lie within them.
  No supported playback ceiling is established. Null playback values cannot be
  replaced by UI defaults. All numerical qualification targets retain the plan's
  explicitly proposed status, with basis-point rates and positive window/gap
  bounds. Their measurement and final selection are deferred.

The candidate model tag/digest in each role merely identifies the existing
readiness model. It is not a suitability decision. Both role configurations
remain separate, with unknown template/generation versions and budgets.
The seed of 1 and profile/map labels are reproducible development identifiers,
not gameplay or capacity findings. No map asset exists yet.

## Resolution register

Every row from plan Section 5 remains represented below. An owner must record
selected rules/values, units/bounds, version, rationale, evidence, and limitations
before claiming resolution. Null fields and additional constraints not yet
expressible in this schema are covered by the same owners. Changing fixed
configuration requires a new run; playback and other permitted operator controls
follow the contract, never arbitrary runtime profile editing.

| Topic / fields | M0 status | Later owner and required artifact |
| --- | --- | --- |
| Ownership, schema, ordering | Contract v1 selected; implementation pending | M1 transaction/replay evidence; M8 AT-25a–AT-25f |
| Runtime/dependencies | Selected pins and startup compatibility verified | M10 clean complete application setup and reference platform report |
| Startup configuration | Provisional v0.1.0; shape/cross-field validation implemented | Component readiness validators; M10 complete resolved profile |
| Population/mix | Proposed 50 rule + 50 LLM, fixed within a run | M3 driver assignment checks; M7a capacity report; M10 supported profile |
| Clock/horizon | Proposed one-second resolution / 30 days | M1 scheduler and horizon evidence; M10 measured run duration |
| Satisfaction/resident_rules | Proposed initial 70, complaint >40/protest >70 dissatisfaction; variation, weights, persistence/cooldown/exit/reach unknown | M3 rule/experience profile + AT-02; M8 participation evidence |
| Authority limits/debit | Proposed initial 70, bounded 0–100, min(5, positive balance), zero block | M4 exact score representation/debit identity + AT-06a–c |
| Authority causes/recovery | outcome_rules_version null; causal strengths unknown | M5 causal outcome rules + AT-06d; M8 independent AT-14a |
| Dispatch | Proposed one unit/service and equivalent-band preference; staffing, triage, safety, aging, speed/work durations unknown | M4 capability/route/queue rules and AT-04–06c; M5 recovery |
| Vote | Proposed 20% petition, 24h vote, 50% turnout, strict majority; eligibility/rounding unknown | M8 electorate/ballot rules and AT-13 |
| Protest | Proposed 30% for 6h at authority ≤20; location/effect/eligibility unknown | M3/M5 organizing/authority inputs; M8 AT-14a/deadline evidence |
| Forceful removal | Proposed server target; control duration/access/resistance unknown | M6 physical model; M8 citizen causation, control metrics and AT-15 |
| Treasury/borrowing | Integer USD cents; proposed no borrowing; cash, tax base, receipts, costs, periods unknown | M5 affordability/obligations/shortfall priority, ledger profile + AT-08–09b |
| Projects/services/policies | Proposed reserve before work/progress payment; capacity, costs, durations, partial funding, cancellation, relocation, enactment/evaluation unknown | M5 lifecycle/finance rules and AT-07–10 |
| Server/recovery | Dependency rules, backup capacity, funded restoration duration/cost unknown | M6 dependency/exposure/degraded modes + AT-11; M7 stale inference + AT-12 |
| Hazards/utilities | Seven required kinds; rates/propagation version unknown | M6 formulas, overlap, progression, secondary effects, repair + AT-16–17 |
| Observation/communication | Contract separates truth/delivered information/memory; detection, channel delays, uncertainty/conflict and memory limits unknown | M2 projection/channel rules + AT-18–19; M3 organizing reach; M7 exact inputs |
| Boston geography | Proposed compact geography, planned reference only | M2 extent/scale, facilities/counts, connectivity/provenance/licenses and offline evidence; M9/M10 AT-01 |
| Model roles/prompts | Separate role candidates, readiness digest only; templates, generation, context/output unknown | M7a representative model/digest evidence; M7 versioned prompt/action/fallback rules; M10 supported profile |
| Cadence/expiry/queues/playback | All actual capacity/timing limits unknown; fairness/retry/holding/warmup unknown; Section 2.4 numerical targets still proposals | M7a measured C/E/timeouts/concurrency/fairness/playback candidate report; M7 integration; M10 fixed justified AT-26a–c profile |
| Exports/retention | Proposed UTF-8 JSONL + JSON, exact actor inputs; retention unknown | M1 record/finalization schemas; M10 disk sizing, retention, reconstruction and AT-22–23 |
| UI/platform throughput | Startup platform selected; real-time/30 FPS still proposed | M10 reproducible OS/browser/hardware/memory/throughput/support report |

## Validation boundary and evidence

[Acceptance design](acceptance-design.md) owns headless fixture and recorded
response design, including map references/connectivity, civic deadline races,
permissions, and invalid configuration cases. Map graph validation requires M2
assets; actor eligibility and physical removals require their domain milestones.
M0 neither fakes those checks nor marks them passed. Temporary negative checks
exercise the implemented configuration rules. Their exact evidence and milestone
status are recorded in [implementation progress](implementation.md).
