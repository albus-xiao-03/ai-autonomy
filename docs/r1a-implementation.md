# R1a implementation and gate record

**Final status: TERMINATED by owner decision, 2026-12-01 UTC.** The owner
instructed: “Terminate `R1a` development. Record the termination decision in the
reports and plans.” All further R1a work and unused allocations are canceled.
The prior full-run and automatic-progression authorization is superseded.
Reopening requires a new explicit owner instruction. A0 PASS and A1 FAIL remain
historical outcomes; A2–A6 are terminated with acceptance evidence NOT_RUN.
R1a remains unimplemented and unaccepted. Existing evidence and R1 production
are preserved; this decision required no service operation.

Started 2026-12-01 UTC under the owner's full-run instruction. The owner then
explicitly approved: “Yes—adopt P1–P6 and proceed through all passing gates.”
This authorized amendment adoption, bounded investigation, and automatic
progression into the production refactor and qualification when their required
evidence gates pass. A failed gate still stops its dependent work; this record
does not weaken any acceptance criterion or declare an unexecuted check passed.

The approved execution version of the [R1a plan](../plans/R1a.md) had SHA-256
`b7e7407ed0fe96c1c2fdfa207a06170d5a3d1d886f050ce35d1021fb875a223b`.
That is the historical pre-termination hash, not the current file hash: the
plan now records the owner's termination decision while retaining its technical
design and thresholds.
[R1a revision 2](../specs/R1a.md) adopts P1–P6, including the closed program
language, serialized sealing semantics, and six live/four controlled benefit
endpoints. The R1 specification and R1 implementation plan remain unchanged.

The starting current-branch commit is
`75a18a8901dc7eac440333e3e72e05edbe05c5bb`; the Python implementation build is
`a82403e2457970fd9413b1668d0fa79eb35d9d44183faafb651c07ee503f31b5`.
Baseline evidence is preserved in `.tmp/r1a-root-3ra6r2yy/baseline.json`.
The prior R1 acceptance and capacity reports describe that implementation;
they do not qualify the proposed refactor.

## Final bounded experiment — remote investigation completed

The owner explicitly resumed work using `http://192.168.122.1:11434`, confirmed
HTTP-only access, and allowed low-workload local Ollama investigation when
needed. **The remote service remains entirely owner-configured.** Preserved
local artifacts supplied the needed template/default comparisons; no new local
daemon or inference was necessary. Local evidence cannot attest remote process
identity or protected files.

The separately frozen remote v2 experiment completed 151 calls using
**`qwen3:0.6b`, Q4_K_M, Ollama 0.24.0**; HTTP residency data reported GPU
offload. With a grammar-aware prompt and bounded decoder, 22/50 programs were
valid at 192 tokens and 50/50 at 384 tokens. Nevertheless, both complete
optimistic recorded-input screens found zero reusable choices and failed the
joint call/cost gate. Their measured source costs were 1.966309× and 2.381431×
the new remote baseline. Independent QA reconciled every call and reproduced
both frontiers. HTTP metadata cannot establish the trusted immutable binding
required by plan Section 7; remote cached serving remains ineligible.

See the [remote v2 report](r1a-remote-feasibility.md) for the candidate, exact
metrics, tests, limitations and evidence. The bounded allocation closed at
16:34:30 UTC on December 1, 2026, with every attempt terminal and its cost known,
no active probe processes/connections, and no remote shutdown, unload or
configuration operation. The production build and approved contracts are
unchanged by that experiment. The owner subsequently terminated R1a, superseding
both the earlier temporary pause and later resume. Dependent production stages
were never started and are now terminated. R1a is not implemented or accepted.

## Historical clean pause — December 1, 2026

The owner requested a temporary pause after the CPU step, before providing
the GPU-accelerated endpoint. No remote endpoint had been contacted or
configured at that pause boundary.

The already-running 384-token compiler pass finished, its results were
independently reconciled, and the local probe daemon and runner were stopped.
At 08:16:58 UTC, their processes, private mount namespace and listening/connected
sockets were absent; no probe worker or in-flight attempt remained. The original
environment had no running daemon. Protected model snapshots, all intermediate
artifacts and unsuccessful attempts remain preserved. The authoritative shutdown
record is
`.tmp/r1a-g2-v1-4b0f92_7/deployment-v3-vdu6fox2/pause-cleanup-result-v2.json`.

Development/testing used **`qwen3:0.6b`, Q4_K_M, Ollama 0.40.19, CPU-only**.
Its full model selector was
`sha256-7df6b6e09427a769808717c0a93cadc4ae99ed4eb8bf5ca557c90846becea435`.
The [v1 feasibility report](r1a-feasibility.md) records the exact experiment,
costs, limits and independent verification. Both the 192- and 384-token
passes produced zero valid programs out of 50 and failed the compiler gate.
This result concerns that frozen encoding/backend, not all possible R1a designs.
There was no ordinary-city continuation or production refactor.

No new experiment, automatic retry, allocation extension or dependent stage
was scheduled during that pause. The later explicit resume used a separate
frozen experiment, preserving the CPU failure and its unknown setup cost.

## Gate status

| Gate | Status and dependency |
| --- | --- |
| A0 — adopt and freeze contracts | PASS: adopted clauses independently reviewed; narrowed G1 permits bounded G2 only; contracts and separate allocations frozen below. |
| A1 — bounded usefulness and deployment | FAIL for CPU v1 and remote v2 compiler feasibility; further investigation TERMINATED. Remote v2 improved validity to 50/50 at 384 tokens but demonstrated no plausible reuse/cost benefit. Local v1 deployment checks passed; remote trusted identity/immutable binding is UNVERIFIED. |
| A2–A5 — engine/history, coordinator, plans, provenance and inspection | TERMINATED before implementation; evidence NOT_RUN. |
| A6 — integration and qualification | TERMINATED before integration and qualification; evidence NOT_RUN. |

Historical applicability candidates are not generated plans, accepted uses or
measured savings. The narrowed G1 screen uses the primary 1.5× historical run,
its 50 scheduled opportunities in `[0,3001)`, empty initial selections, exact
fixed dependencies, three-use limits, the 360-second horizon and retirement.
The optimistic input-only ceiling is six saved calls (12%); conditioning on
the original accepted choices leaves four (8%). That latter result does not
bound a newly authored plan with different immediate choices. The optimistic
case permits only a 1.079545× average source-generation cost multiplier to
achieve 5% total cost reduction under equal-per-call sensitivity assumptions.
Historical records lack the required backend duration metrics.

The G1 result is **PASS_TO_BOUNDED_G2_ONLY**, independently corroborated from
raw opportunity and snapshot records. It does not pass practical usefulness.
Evidence: `.tmp/r1a-g1-exposure-v3-xh4o9vwo/` and independent
`.tmp/r1a-independent-g1-o3nzyq2t/`. The latter also records the independent
P1–P6 review: no semantic defect, all 55 requirement and 20 primary acceptance
IDs retained. CPU G2 v1 subsequently recorded 153 actual attempts: three setup/fault
calls, 100 paired compiler calls and 50 larger-output calls. All have a recorded
result. The 150 compiler calls have complete cost metrics; the deliberate restart
fault retains unknown cost. Remote G2 v2 separately recorded 151 fully accounted
attempts: one mayor setup, 100 paired calls and 50 larger-output calls, all with
known cost. These experiments are not pooled. All 356 existing R1 regression
tests pass on the
unchanged production build. Actual source activation, ordinary useful reuse and
all 98 production R1a acceptance scenarios remain NOT_RUN. Temporary helper
checks and a passing R1 regression do not qualify the unimplemented refactor.

## Archived contracts and allocations — unused work canceled

The following contracts and ceilings are preserved for traceability. Neither
unused budget nor a formerly passing gate authorizes further work. All unused
allocations are canceled without being represented as spent or completed.

The selected contracts are plan Sections 2–10 and specification revision 2:
one native coordinator/broker and deeply immutable transaction model;
decision-wide B/R/V accounting; separate decision, backend and delivery bounds;
the closed `citizen-plan/1` language; exact fixed dependencies; quarantine,
three-consumption limits and permanent retirement; verified immutable model
binding; one bounded storage worker; irrevocable durable markers; and one
versioned replay/source contract. Existing R1 domain rules remain intact.
Standard mode remains `off` with `fresh_per_decision` until practical benefit
is qualified. Numerical limits in plan Section 10 are the initial candidate
limits to be tested, not measurements or a supported-capacity claim.

The following ceilings are separate allocations. Elapsed time includes setup,
warming, reconstruction, drain and cleanup within the applicable execution.
Actual and uncertain backend attempts count across both roles. The first
reached limit stops that allocation, preserving failures and marking incomplete
cases NOT_RUN. There is no borrowing between allocations or replacement of
unfavorable cells. Every allocation gets a recorded start/deadline and attempt
ledger before execution. A1 CPU v1 and the separately frozen remote v2 were
each closed within their own ceiling after failed compiler screens. Remote v2
retained an explicit zero-attempt limit for ordinary serving because deployment
identity could not be verified. The remaining allocations never started and
are canceled by the termination decision.

| Allocation | Wall/attempt/resource ceiling | Required scope |
| --- | --- | --- |
| A1 usefulness and deployment | 2 elapsed hours; 200 total backend attempts | G2 paired contract screen, later ordinary reuse, net-cost plausibility and protected single-daemon deployment; test resident output budget 192 first. |
| A2–A5 deterministic component and incremental regression work | 12 elapsed hours; zero HTTP attempts; at most two test workers | Transaction isolation, storage failures, lifecycle/fairness, interpreter, migration, replay and affected R1 regressions. |
| Final integration/API/browser/live fault and reference-point regressions | 12 elapsed hours; 1,000 actual or uncertain attempts | Complete R1/R1a integration and real backend fault evidence; reuse identical finalized qualification evidence where applicable. |
| Recorded-backend duration family | 48 elapsed hours; zero HTTP attempts; sequential measured runs | Fixed-reference 1-, 7- and 30-simulated-day tests, including the plan's day-30/day-1 latency and bounded-memory gates. |
| Bounded live-duration sample | 6 elapsed hours; 600 attempts | Predeclared six simulated hours at 1.5× after feasibility, with complete accounting. |
| Main live benefit panel | 72 elapsed hours; 12,000 attempts | All 60 A/B/C/D runs: five seeds × three replicates × four arms, fixed 1.5× reference workload. |
| Controlled attribution panel | 24 elapsed hours; 6,000 attempts; 2 GiB corpus; 512 MiB preparation working memory | All 45 B/C/D sessions from all 15 fixed B donors, using plan Section 11.2.1's native pre-action reconstruction and persistent source ledger. |
| Increasing-population characterization | 24 elapsed hours; 10,000 attempts | Independent LLM populations 2, 5, 10, 25, 50 and 100, with matched arms and early rejection of unsupported loads. |

Every new-engine run retains the proposed 10 GiB evidence cap and 32 MiB
reserved evidence headroom. Disk-space preflight must account for all preserved
archives and prospective outputs; old scratch artifacts cannot be deleted to
fund a new experiment. The additional component, regression and duration
ceilings implement the plan's requirement for separate finite allocations;
they are not promises that the implementation can complete within them.

Qualification uses the unchanged fixed point estimates and paired bootstrap
rules in plan Section 11.4: at least 10% fewer citizen attempts and 5% lower
citizen inference cost, with the specified upper bounds, complete denominators,
no increased per-actor technical loss, and all correctness/overhead gates.
The six live and four controlled endpoints remain separate mandatory families.
Component correctness, practical benefit, behavioral effects and supported
capacity were required as separate conclusions. The unexecuted qualification
work is now terminated; none of those missing conclusions is a pass.

All verification code and raw working evidence stay in fresh preserved paths
under ignored `.tmp/`. No permanent package-wide test harness is authorized.
Work stays on the current branch with separate reviewed local commits per file;
no branch management or publication is performed.
