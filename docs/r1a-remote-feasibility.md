# R1a remote bounded feasibility, experiment v2

**Termination addendum — 2026-12-01 UTC:** the owner terminated R1a development.
The completed results below are preserved. Further investigation, implementation
and qualification are canceled, including all unused allocations. A2–A6 work
is terminated; its acceptance evidence remains NOT_RUN. This supersedes prior
full-run/resume authorization. See the [final decision record](r1a-implementation.md).
No remote configuration or service operation was performed for this decision.

December 1, 2026 (UTC). **The remote compiler screen failed; R1a remains
unimplemented and unaccepted.** The larger output budget produced valid
programs, but neither candidate demonstrated plausible reusable decisions or
cost savings on the frozen inputs. The [plan](../plans/R1a.md) now records the
termination decision; its technical criteria, the
[adopted specification](../specs/R1a.md) and production source are unchanged.
The earlier [CPU v1 failure](r1a-feasibility.md) remains separate evidence.

## Backend and authorization

The owner authorized resume against **`http://192.168.122.1:11434`**, provided
HTTP-only access, and prohibited agent configuration of the remote service.
Development/testing used the advertised **`qwen3:0.6b`, Q4_K_M**, on
**Ollama 0.24.0**. The advertised manifest digest was
`7df6b6e09427a769808717c0a93cadc4ae99ed4eb8bf5ca557c90846becea435`.
Read-only SHOW for the full `sha256-…` selector returned 404; the advertised
tag was selected and frozen before inference. This establishes only the tested
SHOW behavior, not every possible chat selector's behavior.

The remote template, license, normalized defaults and five model detail fields
matched preserved protected local artifacts. The template was 1,723 UTF-8
bytes, SHA-256
`ae370d884f108d16e7cc8fd5259ebc5773a0afa6e078b11f4ed7e39a27e0dfc4`.
The rendered model description named the expected GGUF blob
`7f4030143c1c477224c5434f8272c662a8b042079a0a584f0a27a1684fe2e1fa`.
After setup, `/api/ps` reported size and VRAM size both 2,464,947,216 bytes
and context 16,384. These are HTTP self-reports, including GPU offload, not
trusted host attestation. Other-client load and residency were unmanaged.

Local artifacts resolved the template/default information gap without new
local inference. They cannot prove the remote process incarnation, physical
model bytes or immutable filesystem binding. The experiment and its metadata
observations are explicitly classified `HTTP_SELF_REPORT_UNVERIFIED` and
cache-ineligible. No remote management,
restart, stop, unload, model mutation, filesystem/environment change, additional
daemon or proxy was performed. Ordinary per-request inference options were
retained. Trusted remote binding remains unverified under plan Section 7.

## Frozen candidate and experiment

The new allocation began at **16:10:53.263 UTC**, with a two-hour deadline of
18:10:53.263 and a 200-attempt ceiling, including preparation, setup and cleanup.
It did not reopen or pool the earlier CPU allocation. Its protocol froze the
complete 50 historical citizen inputs, 25 per actor at 1.5× in `[0,3001)`, with
all original input bytes and baseline request options retained.

The candidate `r1a-remote-bounded-decoder/3` combined explicit grammar
instructions with an acyclic decoder schema encoding the existing condition
depth-six and absolute JSON-depth-twelve limits. All accepted condition and
citizen-action alternatives were retained. The unchanged authoritative checker
still enforces full-program bytes, nodes, numeric, permission and other bounds;
the decoder alone does not guarantee full admission validity. Source hashes:

- Candidate: `252dfef29fb653ac3322bb2dc17038500e1be9af6d823cd70ed5aef466b6b968`.
- Prompt: `a0f9b24d75045d95b55e1d73f8b1bd263e229818638a1cddb0755e3ef7150488`.
- Ordered schema: `c406ee77f79c03df8936d30f25103cdbfd45d5e2e75a35b8a7946ef4d1900b3b`.
- Authoritative checker: `c2c28cc32be7f841e5d8988250aea0e871a86afd806346fa3195e3c58fc1ff25`.

One fixed seed-1 initial mayor request with 384 output tokens supplied paid
setup, without executing an action. The 50 baseline192/plan192 pairs alternated
AB/BA order, 25 pairs of each, without filtering or retry. Every request used
context 16,384, eight threads, temperature zero, seed one, thinking and streaming
disabled, and ten-minute keep-alive. The predeclared larger-budget trigger was
a complete failed 192-token screen with at least one invalid program. After
that trigger passed independent review, all 50 plan384 requests ran with only
`num_predict` changed. No output-driven prompt/schema changes occurred.

The larger pass reused the measured remote baseline. There was no verified
process reset or controlled residency campaign, and prompt/backend versions
also differ from CPU v1. These results cannot isolate a hardware effect or
establish final live or controlled qualification.

## Complete results

| Contract | Actual calls | Valid programs | Backend inference cost | Cost / baseline |
| --- | ---: | ---: | ---: | ---: |
| Native single action, 192 tokens | 50 | Not applicable | 16.479760983 s | 1.000000 |
| Plan, 192 tokens | 50 | 22/50 | 32.404307046 s | 1.966309 |
| Plan, 384 tokens | 50 | 50/50 | 39.245417060 s | 2.381431 |

Cost is the exact sum of `prompt_eval_duration + eval_duration`, once per actual
request, excluding load, queue/delivery delay, setup and Python work. All 150
compiler calls had confirmed handoffs and both nonnegative duration fields.
All 28 invalid plan192 responses were incomplete JSON. The 21 baseline choices
that failed source permission checks remain fully charged; no baseline action
outcome was borrowed or executed.

For each candidate, the independently reproduced optimistic joint frontier
contains only **50 calls at the full candidate cost**, failing both requirements
of at most 45 calls and at most 95% of baseline cost. This calculation permits
unknown immediate/use outcomes to preserve a source and ignores wall TTL and
post-action dependency changes optimistically. It still enforces current exact
fixed dependencies, actual generated guards, three consumptions, the simulated
horizon and permanent retirement. It cannot establish actual action acceptance.

The 384-token guard audit explains the zero-reuse result: among 94 same-actor
future pairs strictly less than 360 seconds apart, 88 fail exact fixed dependencies.
All six compatible pairs select default delegation. Five compatible-source
programs test times zero through seven; the sixth tests zero, 1,000 and
9,007,199,254,740,991. None matches the corresponding later snapshot. All 50
immediate choices and 271 branch choices were model-authored `no_action`.
Those choices are permitted; no intelligence or preferred-action criterion was
added. Independent guard evaluation agreed with the checker, with no parser,
wire or dynamic-programming calculation defect found.

This failed screen concerns these generated programs, frozen inputs and
backend observations. It is not a universal bound on other encodings or future
city trajectories. No source was activated, no actual cache hit occurred, and
ordinary cached continuation remains **NOT_RUN**. A1 did not pass; A2–A6 work
is now **TERMINATED**. All 98 production R1a acceptance scenarios remain
**NOT_RUN**.

## Verification and closeout

Temporary component checks passed all 17 tests, including 1,093 exhaustive
operator spines, 256 seeded branching trees, all 13 citizen action alternatives
and all 50 source inputs. Independent checks compared 3,280 operator chains
against the authoritative checker and verified every decoder transition.
All 100 plan bodies fit the context reservation. Thirteen independent mocked
transport tests passed, covering budget/deadline limits, cancellation, partial
response preservation, native wire bytes and forbidden serving/endpoint paths.

Independent QA reconciled exact requests/responses, all cells and ordering,
cost fields, frozen source hashes and both joint frontiers using a separate
forward calculation. A separate source/metadata audit verified 604 allowed
panel metadata GETs and their before/after timing. These checks corroborate
observations without producing a trusted compatibility token. The existing
356-test R1 regression had already passed on the identical production build;
it was not rerun or counted as new R1a integration evidence.

All **151 attempts** are terminal and confirmed: one setup, 100 paired calls
and 50 larger-output calls. Total known backend cost, including setup, is
**93.420250385 seconds**, with no unknown costs. The last response arrived at
16:29:28.260 UTC. The allocation closed at **16:34:30.487 UTC**, within its
ceiling, with no active probe process, local Ollama daemon or remaining probe
connection from this sandbox to the remote endpoint.
Cleanup closed only local clients; the remote service stayed under owner
control. No permanent harness or production change was created.

## Preserved evidence

- Protocol, allocation, exact wire bodies, ledger, analyses and `closeout.json`:
  `.tmp/r1a-remote-g2-v2-d1a7mrfb/`.
- Candidate and component tests: `.tmp/r1a-bounded-decoder-v3-uxlnyrlu/`.
- Independent full-panel and guard audits:
  `.tmp/r1a-independent-remote-panel-_i2tvhn9/`.
- Independent wire and transport checks:
  `.tmp/r1a-independent-remote-wire-9utle4mw/` and
  `.tmp/r1a-independent-remote-budget-i40_m462/`.
- Source/metadata audit: experiment root `metadata-source-review-dblxej8f/`.
- Local/remote model comparison: experiment root `model-comparison-hjc7g3l7/`.

All scratch artifacts remain preserved and ignored by Git. The unchanged
production build is
`a82403e2457970fd9413b1668d0fa79eb35d9d44183faafb651c07ee503f31b5`.
The [implementation record](r1a-implementation.md) preserves the failed gates
and historical pause/resume, and records the final termination decision.
Sections 2.5 and 12 had already stopped broad implementation after this failed
feasibility evidence; the owner's termination now closes all further R1a work.
The unverified remote binding was a separate unmet prerequisite under Section 7.
