# Development scenario configuration

`runtime.py` separates executable component settings from the historical M0
provisional contract. Every accepted setting is serialized into the run manifest;
unknown fields, coercions and invalid cross-field values are rejected. Frozen
settings cannot be changed during a live run.

`ResidentScenario` v0.3.0 uses `boston-compact@1.0.0`, explicitly marks itself
unqualified, and initializes a mixed population through `ResidentSettings`.
`scenarios/resident-development-v1.json` stores its complete values. Scenario/map
identity mismatches fail before constructing the run or its audit directory.
The original provisional profile's planned map version is not silently upgraded.

The development resident candidate retains 50 rule / 50 LLM residents and initial
satisfaction 70. Rule escalation uses dissatisfaction strictly above 40 for
complaints and 70 for protests, persistence 180 seconds, complaint cooldown 600 seconds, exit
threshold 55, and 60-second decision/physical cadence. Walking is 1.4 m/s; local organizing
reach 180 meters. Each resident starts with 100000 integer USD cents, receives 20000 cents
per 86400 simulated seconds, and incurs 10000 cents of basic daily living costs.
These explicit synthetic choices permit stable daily life and persistent failure
scenarios; M3 behavior evidence and later integrated civic/finance checks determine
whether further versioned revisions are necessary. They are not owner-specified
real economic measurements or an inference workload qualification.

`create_resident_simulation` composes geography, observations and resident
components headlessly. It records the exact Python source digest, Python runtime,
configuration and map in audit metadata. At M3, LLM residents keep their assigned
driver and continue physical daily life; their actual decisions await M7a/M7.
They are never silently converted to rule residents. This development constructor
is not the completed R1 run command.

`InferenceRoleSettings` and `InferenceSettings` define explicit candidate
measurement inputs, without cadence/expiry/concurrency/playback defaults. Mayor
and resident roles independently specify model tag/digest, endpoint, generation,
context/output budgets, simulated cadence/expiry and wall timeouts/retry count.
Endpoints cannot embed credentials. Playback must be inside an ordered candidate
range; output must leave room for input; bounded response holding must accommodate
every in-flight request. The first implementation explicitly supports one
outstanding decision per actor. These settings cannot self-declare qualification.
M7a measures candidates, M7 integrates them, and M10 establishes supported profiles.

## Complete R1 configuration

`scenario.RunConfig` composes residents, emergency services, treasury, government,
projects, infrastructure, civic rules, all hazards and both inference roles.
`scenarios/boston-default-v1.json` and `schemas/run-configuration-v1.schema.json`
provide its complete values and shape. `create_simulation` registers every domain,
initializes geography/households/funding/recovery, records an initial fiscal
report, configures inference and starts the headless owner. HTTP and rendering
consume this same engine. Scheduled hazards are validated against map bounds and
must begin after zero and no later than the horizon, before audit creation.

A run may select the bundled map or supply a complete `map_data` object conforming
to `CityMap`. Its ID/version must match `map_id`/`map_version`; all references,
connectivity, required facilities and hidden coverage are validated. Omitting
`map_data` selects the bundled asset and still requires its exact identity. The
resolved immutable geometry is saved with the configuration and in audit metadata.
The CLI accepts the same inline map in a profile, and the browser can load a local
map JSON file before starting. Runtime map edits are not an operator command.

The measured full integrated reference profile is
`boston-cpu-integrated-98r2l@0.10.3`: 98 rule plus two LLM residents, rule/physical
cadence 300 seconds, and initial satisfaction/authority 70. Population remains
one hundred and assignments remain fixed. The earlier 50/50 development profile
is preserved as historical, unsupported workload evidence. The default and
qualification workload contain both resident types; new runs may select all-rule, all-LLM or mixed populations, with at least one resident overall.

Each LLM role has cadence 120 seconds, expiry 360 seconds, context 16,384 tokens,
output budgets 384 tokens for the mayor and 192 for residents, eight CPU threads,
temperature zero, no retries, wall
queue timeout 120 seconds and wall request timeout sixty seconds. Shared limits
are concurrency one, eight queue slots, eight held responses, one outstanding
decision per actor, two selected delivered observations and no selected memory.
Self history and static actionable sites remain in the exact frozen input.
Reference playback spans 1–2 simulated seconds per wall second, initially one.
These fields do not self-certify performance: measured evidence establishes the
supported envelope, and new/modified configurations remain unqualified.

The [capacity report](capacity-r1.md) records completed 1×, 1.5× and 2× windows
on the exact measured source and environment. Each spans 3,360 simulated seconds,
with 25 selected opportunities per inference actor; all 225 reached timely
validation with zero technical loss. Steady achieved pace was 0.9998×, 1.4998×
and 1.8289× respectively. At requested 2×, whole-run pace was 1.7861×, below 90%
of requested speed; the passing 90% gate applies to the predefined steady
window. Daily fiscal boundaries and month-long throughput remain unmeasured by
these short reference runs.

The reference backend must start with `LLAMA_ARG_CACHE_RAM=2048`, limiting its
prompt cache to 2,048 MiB. This is an Ollama child-process setting, separate from
the 16,384-token context and its KV buffer; it is not a model request option.
Changing a parent shell variable does not change an already running daemon.
See [setup](setup.md) for startup and verification instructions.

Version 0.10.1 failed its completed maximum-speed window: three of 25 mayor
responses ended as incomplete JSON at the 192-token cap, producing 12% technical
loss against the fixed 10% limit. Both residents reached timely validation for
all 25 opportunities. Independent QA confirmed the truncation. Repeating those
three exact inputs with a 384-token mayor budget produced complete, schema-valid
responses using 195–207 tokens. The larger budget required three new playback
windows; it did not turn the failed run into a pass. Failed-run
evidence remains in `.tmp/integrated-m10-XtIAVmTi/attempt3/`, and the separate
diagnostic screen is `.tmp/m10-budget-screen-MXnxdoZj/`.

Version 0.10.2 passed its complete 2× and 1.5× windows, but the subsequent 1×
run exposed an environment capacity defect. The model process was killed by
global memory exhaustion with 10,341,344 KiB of anonymous RSS. Its default
8,192 MiB prompt cache competed with the separate 1,792 MiB KV buffer and the
application/browser. The run was stopped and preserved; a low aggregate loss
rate does not qualify that environment. Version 0.10.3 retains every model and
simulation parameter while requiring the bounded backend cache. All three
windows were repeated with one continuous model process and no new OOM event or
unexpected replacement. The actual cache limit and frozen source/configuration
were verified before and after the sequence.

All remaining domain numbers are explicit in their settings and documented in
[resident rules](residents.md), [dispatch](dispatch.md), [government](government.md),
[infrastructure](infrastructure.md), [hazards](hazards.md) and [civic rules](civic.md).
No runtime actor/action endpoint can amend them. Pre-run model or behavior changes
produce a new resolved manifest, never an implicit adaptation during a run.
