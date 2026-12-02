**Accepted by the project owner · December 2, 2026 · Intended repository file `specs/R1b.md`**

AI Autonomy shall expose an optional hook between an actor’s frozen observation and LLM inference. A researcher supplies the Python object that decides what the model sees and whether to call it. With the hook omitted, the model receives the same actor-visible observation it receives in R1. A threshold experiment, a learned feature extractor and an identity function can use the same hook.

# Baseline and scope

At `main@1f2793d`, `InferenceService._opportunity` checks actor availability, outstanding work and queue capacity before it creates a snapshot and allocates a request. `_body` puts the snapshot’s canonical `input_json` into the Ollama user message. The LLM residents and mayor share this service. Rule residents call `choose_rule` through a separate path. R1a’s application cache was terminated without production integration. R1b depends directly on R1. [Inference](https://github.com/albus-xiao-03/ai-autonomy/blob/1f2793d9513d3a1aedb2e7ec81257726da2d025b/ai_autonomy/inference.py) · [Actor observations](https://github.com/albus-xiao-03/ai-autonomy/blob/1f2793d9513d3a1aedb2e7ec81257726da2d025b/ai_autonomy/observations.py) · [Resident drivers](https://github.com/albus-xiao-03/ai-autonomy/blob/1f2793d9513d3a1aedb2e7ec81257726da2d025b/ai_autonomy/residents.py) · [R1a disposition](https://github.com/albus-xiao-03/ai-autonomy/blob/1f2793d9513d3a1aedb2e7ec81257726da2d025b/docs/r1a-conclusion.md)

Here, **raw** means the canonical decision input R1 has already authorized for this actor at this simulated time. It includes the actor’s permitted self state, delivered observations and memory, available choices and known references. The city’s hidden state, privileged operator view and later outcomes belong outside the hook interface.

# Filter ownership and public interface

**B-01 · Owner requirement.** The simulator shall accept an actual native Python function object or class object. A public decorator shall register the definition when the operator’s specified `.py` file is imported. The operator shall be able to identify the file with one key in a local configuration document, without supplying a symbol name, packaging an entry point, running a service or editing simulator source. The same invocation contract shall be available to an embedding caller that already holds the object.

**B-02 · Owner requirement.** The imported object owns feature extraction, state comparisons, thresholds, gating and any learned policy. The simulator shall supply the observation, apply the returned disposition and record what happened. Omission shall take the original inference path with the original serialized user message. The simulator shall ship a usable baseline with no filter file.

**B-03 · Accepted interface.** Use TOML with `[filter]` and `file = "filters/experiment.py"`, resolved relative to that TOML file. Export `observation_filter`, `Infer` and `Skip` from `ai_autonomy.hooks`. A synchronous function accepts one detached actor-visible observation. A decorated class supplies a zero-argument constructor and the same signature through `__call__`. Bind a fresh class instance per actor per run, so an experiment may keep its own previous observation. Each actor’s first comparison, state updates on skipped observations and choice of reference observation belong to the filter author. Functions that need actor-local or run-local memory should use the class form.

**B-04 · Accepted result contract.** `Infer()` sends the original canonical input. `Infer(view)` sends the supplied finite JSON value as the user observation, serialized once using the documented encoding. `Skip()` suppresses inference for this opportunity. Empty collections, `false` and zero provided as views remain valid payloads. Unrecognized returns and serialization failures are explicit errors. The simulator owns the role instruction, action schema, actor identity, decision window and final validation against the original snapshot.

```python
# In the operator's filters/experiment.py. Accepted public API.
from ai_autonomy.hooks import Infer, observation_filter

@observation_filter
def keep_raw(observation):
    return Infer()
```

```toml
# experiment.toml beside the filters directory
[filter]
file = "filters/experiment.py"
```

# Runtime and evidence

**B-05 · Invocation.** At each otherwise admissible LLM decision opportunity, freeze the R1 snapshot and invoke the bound hook exactly once before request allocation, expiry scheduling or transport. This applies to the LLM mayor and LLM residents at their respective cadences. Existing world-unavailable, busy and full-queue dispositions occur before the hook. Rule residents, dispatch and other simulation systems continue on their existing paths. A role-specific experiment can pass other roles through. A transport retry uses the already frozen result. A skip schedules the actor’s next normal opportunity and leaves the city clock, simulation events and actor eligibility rules in force.

**B-06 · Binding and failure.** Headless and operator-UI runs shall bind the same local configuration and public interface. The accepted usage is `python -m ai_autonomy run --profile scenarios/boston-default-v1.json --experiment experiment.toml` or `python -m ai_autonomy serve --experiment experiment.toml`. A relative command-line path resolves from the caller’s working directory. A browser client may use the server’s configured binding. Only the process operator or embedding caller may select executable Python. For a configured file, fail before simulation start on a missing file, import error, zero or multiple local decorated definitions, or unusable signature. Registrations from other imports and previous runs must not leak into selection. A runtime hook exception or invalid output shall be attributable to its run, actor and opportunity, halt the affected run as an explicit failure and produce zero model attempts for that opportunity. An absent hook is the only implicit raw-input path. Trusted Python executes with the operator’s process permissions.

**B-07 · Provenance and accounting.** Preserve the original snapshot bytes, digest, visibility and evidence links even if the object changes its argument. Record the binding identity and source fingerprint when available, actor, opportunity, snapshot, disposition and effective input identity. Retain the exact effective message in full records for calls and link each real attempt to it. A skip keeps its raw snapshot and has no request, attempt, model output, action or token usage. Distinguish it from a model choosing `no_action`, capacity loss, expiry and hook failure. Existing denominators over eligible opportunities remain interpretable. Reports shall distinguish evaluated hooks, skips, admitted logical requests and physical attempts by actor and role.

**B-08 · Export and replay.** Preserve one decision row per frozen snapshot, including skips. Full exports shall distinguish what the actor could observe from what the model actually received. Prompt-omitted exports shall also omit any new fields that carry raw or effective input content. Version any changed strict schema and retain readability of existing R1 exports. Replay on the matching simulator build shall consume the recorded ordered hook outcomes and effective inputs, with the external file and Ollama absent. Missing or inconsistent required evidence shall fail verification. [Exporter](https://github.com/albus-xiao-03/ai-autonomy/blob/1f2793d9513d3a1aedb2e7ec81257726da2d025b/ai_autonomy/exports.py) · [Replay](https://github.com/albus-xiao-03/ai-autonomy/blob/1f2793d9513d3a1aedb2e7ec81257726da2d025b/ai_autonomy/replay.py) · [Inference accounting](https://github.com/albus-xiao-03/ai-autonomy/blob/1f2793d9513d3a1aedb2e7ec81257726da2d025b/ai_autonomy/telemetry.py)

# Acceptance

| ID | Exercise | Required evidence |
| - | - | - |
| B-AT1 | Run with no binding, then with a decorated identity function on the same controlled opportunities. | Same raw digest, exact Ollama messages, request/attempt counts and resulting actions for recorded model replies. An old JSON scenario works as supplied. |
| B-AT2 | Load separately a native function and a stateful class from a relative path while launched from another directory. Repeat through direct Python binding and UI/headless paths. | File discovery requires no symbol string. Two actors, and a second run, have independent class histories. |
| B-AT3 | Use an external fixture that forwards the first observation, skips a known pair and forwards a changed observation with a reduced view. Force a transport retry. | Recorded sequence matches the fixture. A skipped snapshot appears in the dataset with zero attempts. The retry sends identical bytes and causes no second hook call. |
| B-AT4 | Exercise mayor, LLM resident, rule resident, unavailable actor, busy actor and full queue. Have a fixture mutate its argument, then propose an unauthorized target. | Only the otherwise admissible LLM actors reach the hook. Original evidence is intact, action validation rejects the target and simulation cadence continues after skips. |
| B-AT5 | Supply a missing, empty, ambiguous or broken module, an invalid return and a throwing callable. | Startup and runtime failures are identifiable at the specified boundary. No case silently becomes raw inference, a normal skip or a successful run. |
| B-AT6 | Export a pass/transform/skip run both ways, then remove the filter and disconnect Ollama before replay. | Full data reconstructs raw and sent inputs. Omitted data carries the documented reconstruction limits. Matching-build replay reproduces logical events and the terminal state. An altered recorded disposition fails integrity verification. |

R1b acceptance concerns the hook contract and attributable evidence. Any call reduction, predictive quality or simulation outcome produced by a particular filter is an experimental result. No threshold, gate network, cache or target savings belongs in the simulator’s acceptance test.
