# Development environment and evaluation

The environment recipes and toolchain measurements below document the historical R1 build. Use the [setup guide](docs/setup.md) for the current pip locks and `python start.py` workflow.

Evaluated on 2026-11-30 against `CONSTRICTION.md` and `specs/R1.md`.
This document records the initial working constraints, project objectives,
environment configuration and readiness evaluation. That earlier task did not
authorize implementation or project planning, and created no application,
architecture, scenario or permanent test suite. The owner subsequently authorized
the full R1 implementation; current results are in
[implementation evidence](docs/implementation.md). The backend memory correction
below updates the operating assumptions for that work.

## Working constraints

`CONSTRICTION.md` remains authoritative for agents and delegated agents:

- Work on the current branch. Do not run `git config`, `git push`, `git branch`,
  `git checkout`, or `git switch`, or perform equivalent changes through tools,
  APIs, scripts, or direct Git metadata edits. Configuration, branch management,
  and publication belong to the user.
- Inspection of the current branch, `git pull`, local staging and commits, and
  `.gitignore` updates are permitted. A local reset requires explicit permission
  for that reset. Preserve unrelated changes, including staged changes.
- Give each changed implementation or associated documentation file its own
  descriptive local commit; inspect its staged diff before committing.
- Branch metadata may be inspected. Reading another branch's files, tree,
  patches, or implementation history requires permission for the current task.
- Put scratch scripts, probes, temporary harnesses, and working reports in fresh
  paths under repository-root `.tmp/`, excluded from commits. Preserve these
  files after use; do not delete, overwrite, rename, or repurpose earlier work.
  Ordinary tool caches, installed dependencies, build products, and runtime
  output follow their tool conventions.
- Existing tests and temporary harnesses are permitted. A permanent package-wide
  harness requires a request and separate development without consulting the
  temporary harnesses.
- Prefer shallow structure, focused modules, nearby helpers, and existing naming
  conventions. Reserve the root for project-wide files and established entry
  points; keep reorganizations within scope.
- Stop a prohibited operation and explain the conflict while continuing
  independent work. Plan approval does not override reserved permissions.

Additional constraints during the original evaluation were environment setup only,
with no implementation or planning. All temporary work from that evaluation is
preserved under `.tmp/environment-20261130-HQ7fOM/`.

The sandbox is in **clone mode**, initially clean on `main`. Local commits remain
inside this clone and do not automatically update the host checkout. No branch
change, Git configuration change, publication, or other-branch inspection is part
of this evaluation.

Shell configuration persists through `/etc/sandbox-persistent.sh`. Store only
environment exports or core tool initialization there, never shell completions.
Use a fresh `bash -l -c '…'` when a shell has stale PATH or configuration.
Network-policy blocks must be handled according to their actual response body;
do not bypass them. No policy changes were needed for this setup.

## Project objectives

R1 defines a new, independent city simulation. Python owns authoritative world
state and time; Three.js presents a Boston-derived diorama; Ollama supplies actual
decisions for an AI mayor and LLM residents alongside rule-driven residents.
The city includes independent FD/PD/EMT dispatch, civilian policy, exact financial
accounting, funded construction and demolition, and a physically vulnerable
mayor server room. Earthquakes, storms, snowstorms, heavy rainfall, hurricanes,
power outages, and gas leaks have distinct modeled consequences.

Actors have limited observations. The mayor cannot command emergency units;
each valid urgent dispatch request costs authority. Satisfaction, authority,
finances, and mayor availability are separate measures. Citizens can independently
remove the mayor by voting, sustained protest, or forceful takeover/disabling,
ending the run without a successor. Operator controls permit environmental events
and playback control, without choosing autonomous actors' decisions.

Versioned structured logs, exact decision inputs, recorded inference lifecycle
events, headless execution, and deterministic replay support analysis and future
training preparation. All functional groups and AT-01 through AT-26 are required
for release; a demonstration of only a subset does not satisfy R1. Section 13
values are proposed defaults, not decisions resolved by this evaluation.

## Initial state and environment requirements

The initial tracked files were `.gitignore`, `CONSTRICTION.md`, `LICENSE`, and
`specs/R1.md`. There were no implementation files, dependency manifests, map
assets, scenario configuration, tests, or acceptance evidence.

R1 requires Python (TECH-01), Three.js (UI-01), configurable local Ollama inference
(TECH-02), pinned runtime/dependency versions and setup instructions in the
implementation (TECH-08), headless engine operation (NFR-01), and a measured
reference environment (NFR-04). It does not select a Python or Node version,
framework, bundler, transport, database, GPU, model, or package manager.

The versions below are environment selections only. No application dependency
stack or model-role assignment has been selected.

| Component | Initial status | Prepared environment |
| --- | --- | --- |
| OS/architecture | Debian 13 trixie, x86_64 | Same sandbox; only evaluated platform |
| CPU/memory | 20 logical CPUs, approximately 11.24 GiB RAM, no swap | CPU inference verified; no GPU device exposed |
| Storage | Approximately 47 GiB free on repository volume, 18 GiB on root overlay | Enough for installed tools and smoke model; no run-log retention sizing yet |
| Python | CPython 3.14.10 at `/usr/bin/python3` | `.venv/` created with this interpreter |
| Python package manager | uv 0.13.10 | Retained; `UV_LINK_MODE=copy` avoids cross-filesystem hardlink warnings |
| Python tools | Absent from project | pytest 9.2.0 and Ruff 0.17.6; all six packages pinned in `requirements-dev.txt` |
| Node.js / npm | Absent, including in a fresh login shell | Node.js 24.22.3; npm 11.21.3 |
| Three.js | Absent | 0.187.0 in the isolated scratch tooling environment |
| Browser | Absent | Chromium 156.0.8078.114 with software WebGL2 available |
| Browser probe driver | Absent | playwright-core 1.65.1, using system Chromium |
| Ollama | Absent | 0.40.19 installed under `/usr/local`; local server running |
| Local model | Absent | `qwen3:0.6b`, Q4_K_M, 522,653,767 bytes; readiness check only |
| Native build/extraction tools | make present; gcc/zstd absent | build-essential and zstd installed as supporting setup tools |
| Docker | 29.10.1 CLI present | Not required or used by this setup; daemon not evaluated |

The model manifest digest recorded after download is
`7df6b6e09427a769808717c0a93cadc4ae99ed4eb8bf5ca557c90846becea435`.
Model tags can change; this digest identifies the downloaded smoke model and
must be checked when reproducing this environment. Its suitability for the mayor
or residents has not been evaluated.

## Installed configuration

The following exports were added to `/etc/sandbox-persistent.sh` and checked in
a fresh login shell. They bound this sandbox's inference service for a small
CPU readiness check; they are not resolved simulation defaults.

```sh
export OLLAMA_HOST=127.0.0.1:11434
export OLLAMA_NUM_PARALLEL=1
export OLLAMA_MAX_LOADED_MODELS=1
export OLLAMA_MAX_QUEUE=16
export OLLAMA_CONTEXT_LENGTH=2048
export OLLAMA_KEEP_ALIVE=5m
export OLLAMA_NO_CLOUD=1
export UV_LINK_MODE=copy
```

Ollama uses its normal `/home/agent/.ollama/models` storage. The endpoint is
`http://127.0.0.1:11434` inside the sandbox; no hosted inference account is needed.
Ollama is a detached process, not a systemd service. It must be restarted after
the sandbox process environment restarts. Startup output and its original PID
are in the evaluation directory as `ollama-serve.log` and `ollama-serve.pid`.
Confirm the live process before using a saved PID.

The Python environment is activated explicitly with `. .venv/bin/activate`, or
accessed through `.venv/bin/python`. Node tooling lives at
`.tmp/environment-20261130-HQ7fOM/node-tools/`, with an exact-version
`package.json` and `package-lock.json`; there is no application package manifest.
`.tmp/`, `.venv/`, and `node_modules/` are ignored by Git.

No frontend/backend server ports, CORS rules, database, cloud credentials,
map-service keys, or application environment-variable names have been invented.
For a service intentionally exposed to the host, it must bind `0.0.0.0` (IPv4)
and the user must publish its selected port on the host, for example
`sbx port publish ai-autonomy.lab PORT:PORT/tcp4`. No host port is needed for the
completed checks. A host-side Ollama would instead be reached through
`host.docker.internal`, subject to network policy.

## Reproducing the tool environment

These commands describe environment setup in a clean equivalent Debian sandbox,
not application startup. The preinstalled Python and uv versions above are part
of that environment baseline. System-package availability may change; retain the
version record rather than silently substituting versions.

```sh
sudo apt-get update
sudo apt-get install -y --no-install-recommends \
  nodejs-24=24.22.3-0 npm=11.21.3-2 \
  chromium=156.0.8078.114-1~deb13u1 \
  zstd=1.5.7+dfsg-1+deb13u1+dhi0 \
  build-essential=12.12+deb13u0+dhi1

uv venv .venv --python /usr/bin/python3
uv pip sync --python .venv/bin/python requirements-dev.txt
uv pip check --python .venv/bin/python

mkdir -p .tmp
AI_ENV_WORK=$(mktemp -d "$PWD/.tmp/environment-XXXXXX")
npm install --prefix "$AI_ENV_WORK/node-tools" --save-exact --ignore-scripts \
  three@0.187.0 playwright-core@1.65.1

curl --fail-with-body -L \
  https://github.com/ollama/ollama/releases/download/v0.40.19/ollama-linux-amd64.tar.zst \
  -o "$AI_ENV_WORK/ollama-linux-amd64.tar.zst"
printf '%s  %s\n' \
  8eb99f9dd91c82f4c51a2c891415bfbdf07bd43f627d82514c47dfd613d2070f \
  "$AI_ENV_WORK/ollama-linux-amd64.tar.zst" | sha256sum -c -
sudo tar --zstd -xf "$AI_ENV_WORK/ollama-linux-amd64.tar.zst" -C /usr/local
```

Apply the exports above in the persistent environment file once, then start
Ollama in a fresh login shell with `bash -l -c 'ollama serve'`. An already running
server occupies the port; check `/api/version` before starting another process.
From another shell, `bash -l -c 'ollama pull qwen3:0.6b'` downloads the readiness
model. Inspect `/api/tags` to verify its digest. Do not delete old evaluation
directories when repeating checks.

The installation choices were checked against the official
[Ollama Linux instructions](https://docs.ollama.com/linux),
[Ollama generation API](https://docs.ollama.com/api/generate),
[model listing](https://ollama.com/library/qwen3:0.6b), and
[Node release information](https://nodejs.org/en/about/previous-releases).

## Required project configuration inventory

This inventory identifies configuration required by R1; it does not define
schemas, endpoints, architecture, implementation work, or resolved tuning.
Except for the tool/service settings above, these are unconfigured because the
application does not exist. Proposed values remain in R1 Section 13.

| Area | Required configuration or recorded metadata | R1 references |
| --- | --- | --- |
| Reproducibility and clock | Engine/build and schema versions, dependency pins, run ID, seed, map/model configuration, start time and horizon, logical resolution, playback rate, simultaneous-event ordering, recorded external inputs and inference lifecycle | CORE-01, CORE-05–08, TECH-08, NFR-02 |
| Resident population | Counts, fixed driver assignments, identities/locations, homes, needs, health, initial satisfaction and factors, civic eligibility | RES-01–02, RES-07, OPS-01 |
| Resident behavior | Complaint/protest thresholds, persistence, cooldowns, hysteresis/exit conditions, daily actions, organizing reach and communication, rule versions, memory and observation bounds | RES-03–11 |
| Inference | Ollama endpoint; separate mayor/resident model assignments and identities; generation parameters; prompt/template versions; context/output limits; per-role cadence; concurrency and pending-work bounds; timeout, bounded retries, fallback, expiry/cancellation and pause handling | TECH-02–05, CORE-07–08, LOG-04 |
| Emergency response | FD/PD/EMT units, capabilities, readiness/staffing/capacity, coverage/routes, priority categories, response bundles/durations, reassessment and safe reassignment, lifecycle and communication rules | EMS-01–08, EMS-14–15 |
| Authority and urgency | Initial value, limits, recovery conditions and effects, urgency-request debit and zero-balance behavior, idempotent request identity and delivery rules | CIV-01–02, EMS-09–13 |
| Finance and policy | Currency and exact representation, treasury and explicit funding sources, accounts, recurring revenue/cost schedules, taxes/charges, operating allocations, maintenance/relief, commitment/payment/cancellation rules, shortfall effects, policy scope/delays/duration/effects | FIN-01–07, GOV-01–07 |
| Construction and demolition | Eligible sites, occupancy/relocation, scope, cost/reservation/spending schedule, nonzero duration, resource/access prerequisites, work capacity and progress, pause/cancel/completion effects | BLD-01–05 |
| Removal processes | Fixed eligibility, petition threshold, electorate capture/rounding, voting period/quorum/passage/effective time; protest participation/persistence/geographic conditions; forceful access/resistance/control prerequisites; simultaneous-condition termination handling | REM-01–07, CIV-03 |
| Server facility | Location, power/communications/structure/access dependencies, degraded-operation rules, backup capacity, repair funding/duration, restoration path, observation buffering and pending-response disposition | SRV-01–07 |
| Hazards and failures | Required categories, seeded occurrence, exposure/area, onset/severity/duration/progression, propagation/overlap, affected dependencies, unknown/suspected/confirmed cause handling, repair resources and access | HAZ-01–08 |
| Observation boundaries | Camera locations/coverage/status, witness conditions, department reporting, access classifications, latency/outages, uncertainty/staleness/duplicates/conflicts, observation and receipt times, exact actor decision snapshots | OBS-01–09 |
| Geography and assets | Boston scope and recognizable cues, scale/simplifications, road connectivity, civic/residential/emergency sites, utilities, source/license metadata, bundled offline geography and separate initialization data | MAP-01–05 |
| Operator and presentation | Pre-run choices, environmental injection parameters, permitted playback controls, versioned engine/frontend interface, reconnect/duplicate-command rules, information-view labels, inspection controls and required status panels | OPS-01–07, UI-01–06, TECH-06 |
| Logging and exports | Schema versions, IDs/sequence/time/correlation, actor-visible versus privileged classifications, append-only storage destination, finalization/incomplete state, manifest/summary, retention/export policy, raw-prompt options and secret exclusion | LOG-01–08 |
| Reference workload and validation | Declared OS/browser/hardware/model sizes/population; memory, throughput, FPS, inference latency and queue depth; separate simulation/wall time; valid bounds for thresholds, rates, durations, capacities, map connectivity, resources and removal conditions | NFR-04–06, AT-26 |

## Verification and remaining limits

- Python: pinned packages synchronized successfully; `uv pip check` reports no
  dependency incompatibilities. pytest and Ruff executables report the pinned
  versions. No simulation tests exist or were claimed to run.
- Browser: Node imported Three.js revision 187. Chromium created WebGL2 through
  ANGLE SwiftShader and Three.js rendered two triangles with an expected red
  center pixel `[255, 0, 0, 255]` and GL error 0. The final probe had no console or
  page JavaScript errors. This is software rendering,
  not evidence of the proposed 30 FPS application target.
- Inference: Ollama `/api/version`, model pull, `/api/tags`, and an actual
  schema-constrained `/api/generate` succeeded. The returned JSON was
  `{"status":"ready"}`. The cold request took approximately 2.88 seconds, including
  2.62 seconds loading, with 33 input and 10 output tokens. This short probe is
  not a representative workload benchmark. `/api/ps` reported zero VRAM usage
  and a 2048-token context.
- Environment: required downloads succeeded without a firewall-policy change.
  Fresh-shell exports and Git ignore rules were verified. The downloaded Ollama
  archive matched the SHA-256 published in its release asset metadata.

Detailed evidence remains in the ignored evaluation directory: `system-packages.tsv`,
`apt-install.log`, `ollama-release.json`, `ollama-models.json`,
`inference-request.json`, `inference-response.json`, `inference-check.json`, and
`node-tools/browser-attempt-03/result.json`. Failed browser attempts were also
preserved. Chromium's Unix-domain socket length limit required running its probe
from a scratch browser-temp directory with `TMPDIR=/proc/self/cwd`; actual
temporary data remained under `.tmp/`, including XDG configuration and caches.
Browser processes and the probe HTTP
server were closed; Ollama remains available.

At the end of the original evaluation, application startup, default city loading,
actual actor inference integration, deterministic replay, all acceptance
scenarios, and the reference performance
profile remained unverified because implementation had not started. Hardware
adequacy for 50 LLM residents plus the mayor was unknown; no production model,
inference cadence, performance guarantee, or release acceptance is implied by
these environment checks.

## R1 backend memory correction

Full application testing subsequently exposed a capacity failure that the small
readiness probe could not reveal. The model runner's default 8,192 MiB prompt
cache grew alongside its 1,792 MiB KV buffer and the browser/application. A global
OOM kill occurred during the minimum-speed run after the maximum and intermediate
windows had individually passed. Those historical results do not qualify the
complete environment.

The revised CPU reference starts the same Ollama binary with a bounded prompt
cache:

```sh
LLAMA_ARG_CACHE_RAM=2048 ollama serve
```

The bundled llama.cpp server documents this setting in MiB. Actual activation was
verified in the child log as a 2,048 MiB cache limit; context 16,384, KV buffer
1,792 MiB and eight CPU threads remained unchanged. The daemon's existing
environment was otherwise preserved. `LLAMA_ARG_CACHE_RAM=2048` is also exported
in `/etc/sandbox-persistent.sh`, and a fresh login shell was checked. No shell
completion was added. A running daemon must be restarted to inherit a changed
environment; setting another shell alone is insufficient.

The temporary activation and varied-input evidence is under
`.tmp/ollama-cache-screen-amcnoi11/`. All three full reference windows were then
repeated without resetting the warm backend between them. Independent review
confirmed the same model process, cache activation, unchanged source identity
and no new OOM kill or unexpected runner death. The completed
[capacity report](docs/capacity-r1.md) records the exact 56-simulated-minute
workload, 1×/1.5×/2× measurements and their limits. At requested 2×, steady pace
passed its predefined gate at 1.8289×; whole-run pace was 1.7861×.
See [setup](docs/setup.md), [runtime profile](docs/runtime.md) and
[implementation evidence](docs/implementation.md). The original readiness
settings and measurements above remain historical evidence, not current
workload guarantees.
