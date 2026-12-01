# R1a conclusion: application cache is not operational

**Final disposition: R1a development TERMINATED by the owner on 2026-12-01 UTC.**
The instruction was: “Terminate `R1a` development. Record the termination
decision in the reports and plans.” Prior full-run and automatic-progression
authorization is superseded. Further development, investigation and
qualification are canceled, including all unused allocations. Any reopening
requires a new explicit owner instruction. Completed results and artifacts
remain preserved.

Report date: December 1, 2026. **R1a's application-level LLM plan cache is not
working as a delivered feature: it has not been implemented or enabled in the
production application.** The temporary feasibility implementation generated
and checked plans, but activated zero sources, served zero actual cache hits
and demonstrated no avoided inference calls. R1a acceptance remains unmet.

| Capability | Conclusion |
| --- | --- |
| Remote LLM inference | Worked during the completed 151-call experiment. |
| Model-generated plan validity | Improved to 50/50 valid programs at 384 output tokens. |
| R1a production cache integration | Not implemented; A2–A6 work TERMINATED, acceptance evidence NOT_RUN. |
| Useful plan reuse | Not demonstrated. The optimistic recorded-input screen found zero reusable choices. |
| Required workload savings | Failed the feasibility screen: no call reduction and higher measured inference cost. |
| Trusted remote identity and immutable model binding | Unverified with the available HTTP-only access; remote stored-plan serving remains ineligible. |
| Ollama's internal prompt/KV cache | Its operation and benefit were not established by this experiment. The R1a result does not prove that Ollama's internal cache is disabled or broken. |

Development/testing used **`qwen3:0.6b`, Q4_K_M, Ollama 0.24.0**, at
`http://192.168.122.1:11434`. All 151 inference calls in this experiment used
that remote service. No remote configuration operation was performed.

For the complete 50-input comparison, backend inference cost was:

| Request contract | Valid plans | Total inference cost | Relative to baseline |
| --- | ---: | ---: | ---: |
| Native single action, 192 tokens | Not applicable | 16.479760983 s | 1.00× |
| Plan, 192 tokens | 22/50 | 32.404307046 s | 1.97× |
| Plan, 384 tokens | 50/50 | 39.245417060 s | 2.38× |

Cost is backend `prompt_eval_duration + eval_duration`, not wall latency or
money. All invalid outputs remain charged. These are source-generation costs;
no working production cache was exercised. The optimistic reuse calculation
also required all 50 calls, so neither candidate met the screen's requirements
of at least 10% fewer calls and at least 5% lower inference cost.

Valid syntax was insufficient for useful reuse. Of 94 future same-citizen
pairs less than 360 simulated seconds apart, 88 failed exact fixed-dependency
matching. The six compatible pairs all selected delegation because the
generated time guards did not match their later snapshots. Independent QA
reproduced this result and found no parser, wire or calculation defect.

Seventeen temporary component tests and thirteen independent transport tests
passed. They establish limited helper correctness, not an operational cache.
The earlier 356-test R1 regression passed on the unchanged production build;
all 98 production R1a acceptance scenarios remain NOT_RUN. No new inference or
application tests were run to write this conclusion.

The approved plan requires useful reuse, plausible net cost and a supported
trusted deployment before the broader production refactor. Those prerequisites
have not passed. The previously identified possible next candidate and remote
deployment evidence are not being pursued following the owner's termination.
Local model artifacts cannot attest the remote process or filesystem. This
evidence rejects the tested candidates; it does not establish that every
possible cache design is infeasible. Termination is the owner's scope decision,
not a successful acceptance outcome.

Detailed evidence: [remote feasibility report](r1a-remote-feasibility.md),
[implementation and gate record](r1a-implementation.md), and
[earlier CPU feasibility report](r1a-feasibility.md).
