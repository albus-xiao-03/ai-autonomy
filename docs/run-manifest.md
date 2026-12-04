# File-backed run settings

The operator selects a TOML file at process startup. All paths in it are relative to the file. The local resolver checks each scenario field for explicit presence before validating its value. The original bytes and their hashes identify a reviewed revision.

| Settings in the entry file | Owner and units | Consumer |
| --- | --- | --- |
| `format_version`, `scenario.schema_version`, scenario ID, version, qualification | Versioned format and scenario identity | Resolver, audit and export |
| `map.file`, `map.frame`, `map.sha256`, `scenario.map_id`, `scenario.map_version` | Relative reference, coordinate frame, raw SHA-256, geographic identity | Map loader, travel, observations and operator map |
| `prompts.resident`, `prompts.mayor` | Relative UTF-8 file references | Role-specific request construction and verification |
| `filter` | Selection of unbound, file-backed or embedding-host definition | Trusted process binding and recorded hook outcomes |
| `scenario.time_origin`, `seed`, `horizon_seconds` | Simulation epoch, quoted decimal unsigned 64-bit seed, simulated seconds | Engine clock, horizon and named deterministic random streams |
| `scenario.residents` | Population counts, initial health, needs, satisfaction, income and cash, home assignment, activity, preference draws, cadence, decision thresholds and walking rate | Resident initialization, economy and rule decisions |
| `scenario.services` | FD, PD and EMT counts, staffing, queue aging and reassessment, travel speed, work and report durations, urgency cost | Dispatch initialization, routing and service |
| `scenario.finance`, `scenario.government` | Treasury, tax, department and infrastructure costs in cents, authority in points, enactment/evaluation/notice durations in seconds | Treasury, commitments, policy handlers |
| `scenario.infrastructure`, `scenario.projects` | Damage, crew and site capacities, costs in cents, repair and build work in seconds, crew speed in m/s | Infrastructure recovery, project reservation and completion |
| `scenario.civic` | Petition/quorum/protest basis points, time in seconds, radius in meters, force eligibility and authority | Civic notices, participation and votes |
| `scenario.hazards`, `scenario.scheduled_hazards` | Check and progression intervals, probability, duration, center/radius in map meters, onset in simulation seconds, severity | Environmental schedule and exposure |
| `scenario.inference` | Global, endpoint, logical and holding capacities, cadence, context/output tokens, provider options, wall and simulated deadlines, attempts, visible record limits and playback range | Inference opportunity, transport and clock owner |
| `scenario.inference.mayor`, `scenario.inference.resident` | Per-role endpoint, selected exact model name, catalog digest and allowed aliases | Preflight and the physical chat request |

Empty histories, no outstanding tasks, one outstanding decision per actor, monotonic phase ordering, fundamental unit conversions, the structured chat framing and response schema are protocol rules. The initialization derives each resident's occupants list, local position and graph access from its configured home and the map. Facilities, routing costs and dependencies come from the selected map. Recovery budget and backup purchase depend on configured costs and available funds. Output directory, host and port are process options.


## Launch and migration

Copy the example, the two prompt files and the map into your configuration workspace. Keep the relative references or update them and use `sha256sum` to pin the map. For a JSON profile, move its settings into the corresponding `[scenario]` tables and quote the seed. Export any embedded map as its own JSON asset, set its file, SHA-256 and frame, and carry its ID and version into the scenario. The example supplies the fields added for file-backed startup. Migrate a separate experiment's filter into the same TOML. [Editable example](../scenarios/boston-run.toml) · [Input schema](../schemas/run-input-v1.schema.json)

```sh
python -m ai_autonomy validate scenarios/boston-run.toml
python -m ai_autonomy check-prompts --manifest scenarios/boston-run.toml
python start.py --manifest scenarios/boston-run.toml
python -m ai_autonomy run --manifest scenarios/boston-run.toml --output runs
```

Validation, prompt inspection and setup work offline. Checking with `--probe-models` sends unconstrained samples to the selected models. Start probes the declared mayor endpoint and also checks the resident tuple when the population includes LLM residents. Both prompt files are required in every case. A successful Start records both tuples and their verification evidence.

The default `[filter]` selects `mode = "none"`. For a file-backed filter select `mode = "file"`, relative `file` and the file's `sha256`. For embedding select `mode = "native"`, populate `[filter.identity]` from `ai_autonomy.hook_binding.bind(definition).identity`, and pass that definition to the factory. Use the literal string `"unavailable"` for a native source digest reported as null. The server opens the operator-selected definition for its lifetime. The browser can save new revisions beside the selected file and retains that process binding. [Filter examples](inference.md#observation-filters)

## Review, save and replay

The setup dialog shows the exact role text, its raw digest, map identity, TOML, reviewed input hash and resolved settings. To change a role's model, choose **List installed models**, select an entry, save and reload. Changing the endpoint requires editing the endpoint and pool origins in the TOML, saving and reloading before listing that endpoint. Model choices replace the tuple and clear aliases. A structured seed or model change reserializes the TOML and removes comments in the new copy. A TOML-only edit preserves the editor text. Browser textareas normalize typed line endings. Hashes always describe the bytes actually saved.

Each successful start archives the raw files in `inputs/` and commits the versioned input identity in batch 1. The revision hash covers references, role assignments, original TOML, map and role file hashes and the canonical resolved configuration hash. It is independent of the working directory. The hash of the raw map differs from the canonical JSON geometry hash used in city state. Verification evidence includes activation and the catalog entries for accepted model names and aliases. An inactive resident role has an empty catalog and an unprobed status. Matching-build replay reads only the fixed archived input filenames, in-process simulation rules and recorded outcomes. The full audit can verify raw bytes and reconstruct the run. The omitted-content export carries hashes and joins for inspection. Historical recordings require their recorded Python build.

The resident `home_assignment` selects homes in map order or cycles through `home_ids` in the specified order. Each resident starts at that site's position. Residents initialize in rule-then-LLM population order. Each preference draws one index uniformly from `preference_choices` on `preference_rng_stream`. Repeated choices supply integer weights. The first resident tick falls at `first_tick_seconds + floor(index * cadence_seconds / population)`. Time zero is midnight on simulation day one. The configured map starts with its sites occupied by the assigned residents, existing facilities operational, no repairs or projects in progress, and funded backup capacity purchased when affordable. Event ordering, maximum one outstanding decision per actor, parser and action semantics are fixed by the build. Each physical attempt uses the role's explicit backend seed. Setting `threads = "auto"` delegates thread selection to Ollama. Backend service parallelism is configured on the host.

## Scenario field inventory

The following fields use the exact path within the TOML's `scenario` table. Bounds apply before initialization. Geographic positions and accesses are additionally checked against the selected map. Playback values are ratios, probabilities are fractions, and fields ending in `_seconds`, `_meters`, `_basis_points`, `_tokens` or `_cents` use the named units. Timeouts prefixed with `wall_` use elapsed wall time. Schema identifiers and versioned derivation names select the corresponding protocol.

| Field | Type and allowed values | Owner and runtime consumer |
| --- | --- | --- |
| `civic.attendance_radius_meters` | number, exclusiveMinimum 0 | CivicSettings, civic process handlers |
| `civic.force_base_resistance` | integer, minimum 0 | CivicSettings, civic process handlers |
| `civic.force_control_seconds` | integer, exclusiveMinimum 0 | CivicSettings, civic process handlers |
| `civic.force_minimum_participants` | integer, exclusiveMinimum 0 | CivicSettings, civic process handlers |
| `civic.notice_delay_seconds` | integer, exclusiveMinimum 0 | CivicSettings, civic process handlers |
| `civic.petition_basis_points` | integer, maximum 10000, exclusiveMinimum 0 | CivicSettings, civic process handlers |
| `civic.protest_authority_max` | number, minimum 0, maximum 100 | CivicSettings, civic process handlers |
| `civic.protest_basis_points` | integer, maximum 10000, exclusiveMinimum 0 | CivicSettings, civic process handlers |
| `civic.protest_seconds` | integer, exclusiveMinimum 0 | CivicSettings, civic process handlers |
| `civic.quorum_basis_points` | integer, maximum 10000, exclusiveMinimum 0 | CivicSettings, civic process handlers |
| `civic.vote_seconds` | integer, exclusiveMinimum 0 | CivicSettings, civic process handlers |
| `finance.departments_cost_cents` | integer, minimum 0 | FinanceSettings, ledger and budgeting |
| `finance.emergency_cost_cents` | integer, minimum 0 | FinanceSettings, ledger and budgeting |
| `finance.facilities_cost_cents` | integer, minimum 0 | FinanceSettings, ledger and budgeting |
| `finance.infrastructure_cost_cents` | integer, minimum 0 | FinanceSettings, ledger and budgeting |
| `finance.initial_authority` | number, minimum 0, maximum 100 | FinanceSettings, ledger and budgeting |
| `finance.initial_cash_cents` | integer, minimum 0 | FinanceSettings, ledger and budgeting |
| `finance.maximum_tax_cents` | integer, minimum 0 | FinanceSettings, ledger and budgeting |
| `finance.period_seconds` | integer, exclusiveMinimum 0 | FinanceSettings, ledger and budgeting |
| `finance.report_delay_seconds` | integer, exclusiveMinimum 0 | FinanceSettings, ledger and budgeting |
| `finance.server_cost_cents` | integer, minimum 0 | FinanceSettings, ledger and budgeting |
| `finance.service_failure_authority_loss` | number, maximum 100, exclusiveMinimum 0 | FinanceSettings, ledger and budgeting |
| `finance.service_recovery_authority_gain` | number, maximum 100, exclusiveMinimum 0 | FinanceSettings, ledger and budgeting |
| `finance.tax_per_resident_cents` | integer, minimum 0 | FinanceSettings, ledger and budgeting |
| `government.communication_delay_seconds` | integer, exclusiveMinimum 0 | GovernmentSettings, policy enactment |
| `government.enactment_cost_cents` | integer, minimum 0 | GovernmentSettings, policy enactment |
| `government.enactment_seconds` | integer, exclusiveMinimum 0 | GovernmentSettings, policy enactment |
| `government.evaluation_seconds` | integer, exclusiveMinimum 0 | GovernmentSettings, policy enactment |
| `government.maintenance_cents_per_point` | integer, exclusiveMinimum 0 | GovernmentSettings, policy enactment |
| `government.minimum_authority` | number, minimum 0, maximum 100 | GovernmentSettings, policy enactment |
| `government.policy_duration_seconds` | integer, exclusiveMinimum 0 | GovernmentSettings, policy enactment |
| `government.simultaneous_enactments` | integer, exclusiveMinimum 0 | GovernmentSettings, policy enactment |
| `hazards.autonomous_probability_per_check` | number, minimum 0, maximum 1 | HazardSettings, environmental consequences |
| `hazards.check_seconds` | integer, exclusiveMinimum 0 | HazardSettings, environmental consequences |
| `hazards.maximum_duration_seconds` | integer, maximum 2592000, exclusiveMinimum 0 | HazardSettings, environmental consequences |
| `hazards.maximum_radius_meters` | number, maximum 10000, exclusiveMinimum 0 | HazardSettings, environmental consequences |
| `hazards.minimum_duration_seconds` | integer, exclusiveMinimum 0 | HazardSettings, environmental consequences |
| `hazards.minimum_radius_meters` | number, maximum 10000, exclusiveMinimum 0 | HazardSettings, environmental consequences |
| `hazards.progress_seconds` | integer, exclusiveMinimum 0 | HazardSettings, environmental consequences |
| `hazards.report_delay_seconds` | integer, exclusiveMinimum 0 | HazardSettings, environmental consequences |
| `hazards.witness_radius_meters` | number, exclusiveMinimum 0 | HazardSettings, environmental consequences |
| `horizon_seconds` | integer, exclusiveMinimum 0 | RunConfig, map resolution and engine initialization |
| `inference.concurrency` | integer, exclusiveMinimum 0 | Inference settings, role admission and transport |
| `inference.endpoint_pools.<pool>.concurrency` | integer, exclusiveMinimum 0 | Inference settings, role admission and transport |
| `inference.endpoint_pools.<pool>.origins` | list of string, minItems 1 | Inference settings, role admission and transport |
| `inference.holding_capacity` | integer, exclusiveMinimum 0 | Inference settings, role admission and transport |
| `inference.initial_playback` | number, exclusiveMinimum 0 | Inference settings, role admission and transport |
| `inference.mayor.backend_seed` | integer, minimum 0, maximum 2147483647 | Inference settings, role admission and transport |
| `inference.mayor.cadence_seconds` | integer, exclusiveMinimum 0 | Inference settings, role admission and transport |
| `inference.mayor.context_tokens` | integer, exclusiveMinimum 0 | Inference settings, role admission and transport |
| `inference.mayor.endpoint` | string | Inference settings, role admission and transport |
| `inference.mayor.expiry_seconds` | integer, exclusiveMinimum 0 | Inference settings, role admission and transport |
| `inference.mayor.keep_alive` | string, pattern ^(?:0\|-1\|[1-9][0-9]*(?:ms\|s\|m\|h))$ | Inference settings, role admission and transport |
| `inference.mayor.maximum_retries` | integer, minimum 0 | Inference settings, role admission and transport |
| `inference.mayor.model` | string, minLength 1 | Inference settings, role admission and transport |
| `inference.mayor.model_aliases` | list of string | Inference settings, role admission and transport |
| `inference.mayor.model_digest` | string, pattern ^[a-f0-9]{64}$ | Inference settings, role admission and transport |
| `inference.mayor.output_tokens` | integer, exclusiveMinimum 0 | Inference settings, role admission and transport |
| `inference.mayor.temperature` | number, minimum 0, maximum 2 | Inference settings, role admission and transport |
| `inference.mayor.template_version` | 1.0.0 | Inference settings, role admission and transport |
| `inference.mayor.threads` | positive integer or auto | Inference settings, role admission and transport |
| `inference.mayor.wall_queue_timeout_seconds` | number, exclusiveMinimum 0 | Inference settings, role admission and transport |
| `inference.mayor.wall_request_timeout_seconds` | number, exclusiveMinimum 0 | Inference settings, role admission and transport |
| `inference.memory_limit` | integer, minimum 0 | Inference settings, role admission and transport |
| `inference.observation_limit` | integer, exclusiveMinimum 0 | Inference settings, role admission and transport |
| `inference.outstanding_per_actor` | integer, minimum 1, maximum 1 | Inference settings, role admission and transport |
| `inference.playback_max` | number, exclusiveMinimum 0 | Inference settings, role admission and transport |
| `inference.playback_min` | number, exclusiveMinimum 0 | Inference settings, role admission and transport |
| `inference.profile_id` | string, minLength 1 | Inference settings, role admission and transport |
| `inference.profile_version` | string, pattern ^[0-9]+\.[0-9]+\.[0-9]+$ | Inference settings, role admission and transport |
| `inference.qualification` | unqualified | Inference settings, role admission and transport |
| `inference.queue_capacity` | integer, exclusiveMinimum 0 | Inference settings, role admission and transport |
| `inference.resident.backend_seed` | integer, minimum 0, maximum 2147483647 | Inference settings, role admission and transport |
| `inference.resident.cadence_seconds` | integer, exclusiveMinimum 0 | Inference settings, role admission and transport |
| `inference.resident.context_tokens` | integer, exclusiveMinimum 0 | Inference settings, role admission and transport |
| `inference.resident.endpoint` | string | Inference settings, role admission and transport |
| `inference.resident.expiry_seconds` | integer, exclusiveMinimum 0 | Inference settings, role admission and transport |
| `inference.resident.keep_alive` | string, pattern ^(?:0\|-1\|[1-9][0-9]*(?:ms\|s\|m\|h))$ | Inference settings, role admission and transport |
| `inference.resident.maximum_retries` | integer, minimum 0 | Inference settings, role admission and transport |
| `inference.resident.model` | string, minLength 1 | Inference settings, role admission and transport |
| `inference.resident.model_aliases` | list of string | Inference settings, role admission and transport |
| `inference.resident.model_digest` | string, pattern ^[a-f0-9]{64}$ | Inference settings, role admission and transport |
| `inference.resident.output_tokens` | integer, exclusiveMinimum 0 | Inference settings, role admission and transport |
| `inference.resident.temperature` | number, minimum 0, maximum 2 | Inference settings, role admission and transport |
| `inference.resident.template_version` | 1.0.0 | Inference settings, role admission and transport |
| `inference.resident.threads` | positive integer or auto | Inference settings, role admission and transport |
| `inference.resident.wall_queue_timeout_seconds` | number, exclusiveMinimum 0 | Inference settings, role admission and transport |
| `inference.resident.wall_request_timeout_seconds` | number, exclusiveMinimum 0 | Inference settings, role admission and transport |
| `infrastructure.backup_capacity_seconds` | integer, minimum 0 | InfrastructureSettings, recovery crews and funding |
| `infrastructure.backup_cost_cents` | integer, minimum 0 | InfrastructureSettings, recovery crews and funding |
| `infrastructure.check_seconds` | integer, exclusiveMinimum 0 | InfrastructureSettings, recovery crews and funding |
| `infrastructure.crew_capacity` | integer, exclusiveMinimum 0 | InfrastructureSettings, recovery crews and funding |
| `infrastructure.crew_speed_meters_per_second` | number, exclusiveMinimum 0 | InfrastructureSettings, recovery crews and funding |
| `infrastructure.preauthorized_budget_cents` | integer, minimum 0 | InfrastructureSettings, recovery crews and funding |
| `infrastructure.repair_cost_cents` | integer, exclusiveMinimum 0 | InfrastructureSettings, recovery crews and funding |
| `infrastructure.repair_work_seconds` | integer, exclusiveMinimum 0 | InfrastructureSettings, recovery crews and funding |
| `infrastructure.report_delay_seconds` | integer, exclusiveMinimum 0 | InfrastructureSettings, recovery crews and funding |
| `infrastructure.structure_failure_damage` | number, maximum 100, exclusiveMinimum 0 | InfrastructureSettings, recovery crews and funding |
| `map_id` | string, maxLength 128, pattern ^[a-z][a-z0-9_-]*$ | RunConfig, map resolution and engine initialization |
| `map_version` | string, pattern ^[0-9]+\.[0-9]+\.[0-9]+$ | RunConfig, map resolution and engine initialization |
| `projects.capacity` | integer, exclusiveMinimum 0 | ProjectSettings, public works |
| `projects.construction_cost_cents` | integer, exclusiveMinimum 0 | ProjectSettings, public works |
| `projects.construction_seconds` | integer, exclusiveMinimum 0 | ProjectSettings, public works |
| `projects.demolition_cost_cents` | integer, exclusiveMinimum 0 | ProjectSettings, public works |
| `projects.demolition_seconds` | integer, exclusiveMinimum 0 | ProjectSettings, public works |
| `projects.new_building_operating_cost_cents` | integer, minimum 0 | ProjectSettings, public works |
| `projects.progress_seconds` | integer, exclusiveMinimum 0 | ProjectSettings, public works |
| `projects.relocation_cost_per_resident_cents` | integer, minimum 0 | ProjectSettings, public works |
| `projects.report_delay_seconds` | integer, exclusiveMinimum 0 | ProjectSettings, public works |
| `qualification` | unqualified | RunConfig, map resolution and engine initialization |
| `residents.cadence_seconds` | integer, exclusiveMinimum 0 | ResidentSettings, household initialization and daily activity |
| `residents.complaint_cooldown_seconds` | integer, exclusiveMinimum 0 | ResidentSettings, household initialization and daily activity |
| `residents.complaint_threshold` | number, minimum 0, maximum 100 | ResidentSettings, household initialization and daily activity |
| `residents.daily_incident_interval_seconds` | integer, exclusiveMinimum 0 | ResidentSettings, household initialization and daily activity |
| `residents.daily_incident_probability` | number, minimum 0, maximum 1 | ResidentSettings, household initialization and daily activity |
| `residents.daily_incident_residents_per_case` | integer, exclusiveMinimum 0 | ResidentSettings, household initialization and daily activity |
| `residents.exit_threshold` | number, minimum 0, maximum 100 | ResidentSettings, household initialization and daily activity |
| `residents.first_tick_seconds` | integer, exclusiveMinimum 0 | ResidentSettings, household initialization and daily activity |
| `residents.home_assignment` | map_order_round_robin or listed_round_robin | ResidentSettings, household initialization and daily activity |
| `residents.home_ids` | list of string | ResidentSettings, household initialization and daily activity |
| `residents.income_cents` | integer, minimum 0 | ResidentSettings, household initialization and daily activity |
| `residents.income_period_seconds` | integer, exclusiveMinimum 0 | ResidentSettings, household initialization and daily activity |
| `residents.initial_activity` | rest or work or shop | ResidentSettings, household initialization and daily activity |
| `residents.initial_cash_cents` | integer, minimum 0 | ResidentSettings, household initialization and daily activity |
| `residents.initial_fatigue` | number, minimum 0, maximum 100 | ResidentSettings, household initialization and daily activity |
| `residents.initial_health` | number, maximum 100, exclusiveMinimum 0 | ResidentSettings, household initialization and daily activity |
| `residents.initial_hunger` | number, minimum 0, maximum 100 | ResidentSettings, household initialization and daily activity |
| `residents.initial_satisfaction` | number, minimum 0, maximum 100 | ResidentSettings, household initialization and daily activity |
| `residents.living_cost_cents` | integer, minimum 0 | ResidentSettings, household initialization and daily activity |
| `residents.llm_count` | integer, minimum 0 | ResidentSettings, household initialization and daily activity |
| `residents.organizing_radius_meters` | number, exclusiveMinimum 0 | ResidentSettings, household initialization and daily activity |
| `residents.persistence_seconds` | integer, exclusiveMinimum 0 | ResidentSettings, household initialization and daily activity |
| `residents.preference_choices` | list of string from vote, protest, force, minItems 1 | ResidentSettings, household initialization and daily activity |
| `residents.preference_rng_stream` | string, minLength 1 | ResidentSettings, household initialization and daily activity |
| `residents.protest_threshold` | number, minimum 0, maximum 100 | ResidentSettings, household initialization and daily activity |
| `residents.rule_count` | integer, minimum 0 | ResidentSettings, household initialization and daily activity |
| `residents.tick_offsets` | evenly_spaced_in_population_order | ResidentSettings, household initialization and daily activity |
| `residents.walk_meters_per_second` | number, exclusiveMinimum 0 | ResidentSettings, household initialization and daily activity |
| `scenario_id` | string | RunConfig, map resolution and engine initialization |
| `scenario_version` | string | RunConfig, map resolution and engine initialization |
| `scheduled_hazards[].center.x` | number, minimum -100000, maximum 100000 | HazardCommand, initial event queue |
| `scheduled_hazards[].center.z` | number, minimum -100000, maximum 100000 | HazardCommand, initial event queue |
| `scheduled_hazards[].duration_seconds` | integer, maximum 2592000, exclusiveMinimum 0 | HazardCommand, initial event queue |
| `scheduled_hazards[].hazard_kind` | earthquake or storm or snowstorm or heavy_rain or hurricane or power_outage or gas_leak | HazardCommand, initial event queue |
| `scheduled_hazards[].onset` | integer, minimum 0 | HazardCommand, initial event queue |
| `scheduled_hazards[].radius_meters` | number, maximum 10000, exclusiveMinimum 0 | HazardCommand, initial event queue |
| `scheduled_hazards[].schema_version` | 1.0.0 | HazardCommand, initial event queue |
| `scheduled_hazards[].severity` | number, maximum 1, exclusiveMinimum 0 | HazardCommand, initial event queue |
| `schema_version` | 1.0.0 | RunConfig, map resolution and engine initialization |
| `seed` | string, 0–18446744073709551615, quoted decimal | RunConfig, map resolution and engine initialization |
| `services.aging_seconds` | integer, exclusiveMinimum 0 | ServiceSettings, dispatch |
| `services.channel_delay_seconds` | integer, exclusiveMinimum 0 | ServiceSettings, dispatch |
| `services.emt_units` | integer, minimum 1 | ServiceSettings, dispatch |
| `services.fd_units` | integer, minimum 1 | ServiceSettings, dispatch |
| `services.incident_progress_seconds` | integer, exclusiveMinimum 0 | ServiceSettings, dispatch |
| `services.pd_units` | integer, minimum 1 | ServiceSettings, dispatch |
| `services.reassess_seconds` | integer, exclusiveMinimum 0 | ServiceSettings, dispatch |
| `services.staffing_per_unit` | integer, minimum 1 | ServiceSettings, dispatch |
| `services.travel_meters_per_second` | number, exclusiveMinimum 0 | ServiceSettings, dispatch |
| `services.urgent_cost_points` | number, maximum 100, exclusiveMinimum 0 | ServiceSettings, dispatch |
| `services.work_seconds` | integer, exclusiveMinimum 0 | ServiceSettings, dispatch |
| `time_origin` | day_one_midnight | RunConfig, map resolution and engine initialization |
