# R1a bounded feasibility, candidate v1

**Termination addendum — 2026-12-01 UTC:** the owner terminated R1a development.
This report preserves the completed CPU experiment and its failed gate. The
pause and possible follow-up discussed below are historical; no further work
is scheduled, and unused allocations are canceled. A2–A6 work is terminated;
its acceptance evidence remains NOT_RUN. See the
[final decision record](r1a-implementation.md). Production, specifications,
raw evidence and test artifacts are preserved.

Date: December 1, 2026 (UTC). **The v1 compiler gate failed; R1a is not
implemented or accepted.** The owner requested a clean temporary pause after
the current experiment. Both frozen compiler passes are complete; no ordinary
city continuation or production refactor was started.

This is evidence about one declared prompt/output encoding on the pinned CPU
backend. It does not establish that every implementation of the approved R1a
language, or a different backend, is infeasible. The [approved plan](../plans/R1a.md)
and [adopted specification](../specs/R1a.md) retain their thresholds and gates.

## Backend and experiment identity

- Model: **`qwen3:0.6b`, Q4_K_M**, CPU-only, on **Ollama 0.40.19**.
- Actual full selector: `sha256-7df6b6e09427a769808717c0a93cadc4ae99ed4eb8bf5ca557c90846becea435`.
- GGUF blob: `7f4030143c1c477224c5434f8272c662a8b042079a0a584f0a27a1684fe2e1fa`.
- Context 16,384; eight threads; one active generation;
  `LLAMA_ARG_CACHE_RAM=2048`; temperature zero and original seed/options.
- Unchanged production Python build:
  `a82403e2457970fd9413b1668d0fa79eb35d9d44183faafb651c07ee503f31b5`.
- Probe root: `.tmp/r1a-g2-v1-4b0f92_7/`. The protocol and allocation were
  frozen before execution at 07:23:41.993 UTC, with a 09:23:41.993 UTC deadline
  and 200-attempt ceiling. The final response arrived at 08:13:25.365 UTC.

The complete primary historical ledger supplied 50 citizen opportunities,
25 per actor, at 1.5× in `[0,3001)`. Every input and original baseline message
and option was retained. The common deployment substitution was the verified
full model selector. The baseline and 192-token plan requests alternated pair
order over all 50 inputs. The predeclared 384-token pass used the same 50 inputs,
prompt and schema, changing only `num_predict`. It was triggered by the failed
192-token candidate having invalid outputs. No favorable cells were substituted,
no retries or extra warmups were added, and all paid invalid outputs remain in
the results. The second pass reused the measured baseline; it was a feasibility
screen, not the final qualification campaign or a fresh residency comparison.

## Results and limits

| Request contract | Actual requests | Valid reusable programs | Measured inference cost | Cost / baseline |
| --- | ---: | ---: | ---: | ---: |
| Native single action, 192 tokens | 50 | Not applicable | 310.758476 s | 1.000000 |
| Plan, 192 tokens | 50 | 0 | 461.159429 s | 1.483980 |
| Plan, 384 tokens | 50 | 0 | 695.324275 s | 2.237507 |

Cost is the exact sum of backend `prompt_eval_duration + eval_duration`, once
per actual request. It excludes loading, queue delay, mayor setup and Python
work. All 150 compiler requests have both duration fields, confirmed handoffs,
matching frozen request/response hashes and stable pre/post process identity.
The baseline's 18 source-permission-invalid choices also remain fully charged;
no baseline domain acceptance or world effect was borrowed.

At 192 tokens, 49 programs exceeded the JSON nesting bound and one was
incomplete. At 384 tokens, all 50 exceeded nesting bounds. The checker validates
the whole program before any use. No source was activated and no actual cache
hit or avoided call was demonstrated. Both independently calculated joint
attempt/cost frontiers contain only 50 calls at the candidate's full cost,
failing the unchanged requirements of at most 45 calls and at most 95% of
baseline cost. The required ordinary continuation is **NOT_RUN** because the
compiler gate failed. A2–A6 work is now **TERMINATED**; its acceptance evidence
remains **NOT_RUN**.

The decoder schema permits recursive condition prefixes; the authoritative
parser enforces the adopted depth and size limits. Independent inspection found
no missing comparison alternative, broken reference conversion or false parser
rejection. This encoding's failure remains valid evidence. A decoder that also
encodes the existing finite depth bounds is a possible separately frozen future
candidate; it was not substituted into these measurements. No revised candidate
was executed during that temporary pause. The later authorized resume used the
separate [remote v2 experiment](r1a-remote-feasibility.md).

The earlier G1 screen allowed bounded investigation only: its optimistic
input-only ceiling was six saved calls out of 50 (12%); conditioning on the
recorded accepted choices left four (8%). Neither was an actual hit or a general
bound on a different future trajectory. At the optimistic ceiling, equal-cost
sensitivity allowed only a 1.079545× source-cost multiplier for 5% total savings.

## Deployment and independent verification

The local probe used one unprivileged daemon and one runner, copied root-owned
model files, a private read-only `/srv` mount with protected ancestors, and
separate writable runtime files. The full selector worked. Actual management
API and direct filesystem mutation attempts were denied; all eight protected
files retained their hashes. Process identity included boot ID, PID/start time,
executable, environment and protected snapshot binding. An actual request was
interrupted by restart, and a completed response tied to the old incarnation
was rejected by the probe's identity check. This supports deployment feasibility;
it does not implement the production transaction/cache fencing contract.

The complete allocation used **153 confirmed handoffs**: three setup/fault
requests, 100 paired requests, and 50 larger-output requests. All 153 have a
recorded result. Duration cost is known for 152 requests, totaling
**1,484.876709 seconds as a known lower bound**. Deliberate restart attempt 2 has
unknown cost; it is never imputed as zero or included in the compiler comparison.
No ordinary-city requests occurred.

Independent QA verified all request/response hashes, ordering, metrics and
identity records, and matched the root's reverse dynamic program with an
independent forward calculation. Supporting checks passed:

- 27 temporary program-checker component tests and 18 independent checker checks.
- 10 independent transport-budget checks, including deadline, cancellation,
  partial-byte preservation and exact native HTTP encoding.
- Five named lifecycle/cost fixtures and 200 exhaustive comparisons for the
  joint Pareto calculation.
- All **356 existing R1 regression tests**, unchanged assertions, no real
  backend connections, and unchanged production build before and after.

Earlier harness failures and corrections remain preserved: corpus batch-marker
handling, protected-deployment setup, exact numeric guards, expiry and snapshot
shape checks, cancellation/deadline accounting, wire property order, and the
regression fixture's missing output directory. None was discarded or relabeled
as a successful model result. No permanent test harness was created.

## Evidence and remaining acceptance

- Protocol, allocation, frozen bodies, exact attempt ledger and both root
  analyses: `.tmp/r1a-g2-v1-4b0f92_7/`.
- Independent full-panel results: `.tmp/r1a-independent-g2-panel-4s05l1yh/`.
- Independent encoding assessment:
  `.tmp/r1a-independent-schema-assessment-mzutrfda/review.json`.
- Program checker and frozen hashes: `.tmp/r1a-g2-checker-v4-j5bwgg99/`.
- Passing R1 regression: `.tmp/r1a-regression-retry-6_3lazyq/`.
- Full acceptance inventory: `.tmp/r1a-acceptance-inventory-v2-zbys3efl/`.

The inventory maps all 55 requirements and all 98 R1a scenarios: 20 parents,
37 ordinary subcases, 28 R subcases and 13 C subcases. Every production
acceptance status remains **NOT_RUN**, with the required integration scope and
limited helper evidence recorded separately. Component implementation, practical
benefit, ordinary behavioral effects and supported capacity are not accepted by
this probe. See the [implementation and termination record](r1a-implementation.md)
for the historical clean shutdown, subsequent remote investigation and final
owner decision to terminate development.
