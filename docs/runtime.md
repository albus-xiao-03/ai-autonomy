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
