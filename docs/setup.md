# Setup and local operation

The pinned environment is Debian 13 on x86_64, CPython 3.14.10, Node.js 24.22.3,
npm 11.21.3, uv 0.13.10 and Chromium 156.0.8078.114 as the initial
development platform. The environment was checked on 2026-11-30. Other platforms
and browser versions have not been evaluated. Functional setup and measured
workload support are separate; the reference report supplies hardware, browser,
model participation, playback and frame-rate limits. See the completed
[reference capacity report](capacity-r1.md) and [independent acceptance](r1-acceptance.md).

## Install the pinned dependencies

Use the runtime installation instructions and exact system package versions in
[DEVELOPMENT.md](../DEVELOPMENT.md) when preparing an equivalent Debian sandbox.
That document's environment-only restriction describes the earlier task; the
owner's implementation and full-run instructions authorize the complete R1 build.
Its old
`requirements-dev.txt` remains a record of the initial tooling environment.
For this checkout use the project lock instead:

```sh
python3 --version
uv --version
node --version
npm --version
chromium --version
uv sync --locked
uv pip check --python .venv/bin/python
npm ci --prefix web --ignore-scripts --no-audit --no-fund
```

Run these commands from the repository root. `.python-version` selects the
exact Python patch version; `pyproject.toml` restricts compatibility to Python
3.14 and requires the selected uv version. Node/npm versions are recorded in
`web/package.json`; verify them explicitly because npm engine mismatches are
normally warnings. Use a fresh login shell if an installed tool is absent from
PATH. No shell completions belong in the persistent environment file.

`uv.lock` locks Python runtime and development dependencies, their source URLs
and artifact hashes. `web/package-lock.json` locks browser dependencies and
transitive packages with integrity hashes, including optional packages for
other platforms. Lock entries for another platform do not imply support for it.
`npm ci --ignore-scripts` is sufficient for the tested dependency stack; the
selected native Vite dependency is distributed as an optional platform package.
Dependency changes require an intentional manifest and lock update followed by
compatibility checks. Do not run an unlocked update as part of normal setup.

The Python project is a uv virtual project (`package = false`). Run modules from
the checkout with `.venv/bin/python` or `uv run --locked python`. No permanent
package-wide test harness is included.

## Run the complete application

```sh
npm --prefix web run build
uv run --locked python -m ai_autonomy validate scenarios/boston-default-v1.json
uv run --locked python -m ai_autonomy serve --host 0.0.0.0 --port 8000
```

The built client and API share port 8000. Open the server in a browser and use
New run to select the fixed seed, map, population, model roles, horizon, finances
and behavior. Advanced configuration exposes the complete strict JSON object.
Each role with LLM actors must match its actual Ollama model digest before live
progression. Select the bundled map or load a validated local map JSON file;
custom profiles can supply the same geometry in `map_data`.
The diorama is bundled offline; only configured model endpoints require HTTP.

For hot reload, run the Python server and `npm --prefix web run dev`; Vite
proxies `/api` and WebSockets to port 8000. In a Docker sandbox, host access
requires `sbx port publish <sandbox-name> 8000:8000/tcp4` on the host. The server
binds all interfaces with the command above; it does not publish the port itself.

Headless operation uses the same full engine and actual role inference:

```sh
uv run --locked python -m ai_autonomy run --profile scenarios/boston-default-v1.json --output runs
uv run --locked python -m ai_autonomy replay runs/RUN_ID
uv run --locked python -m ai_autonomy export runs/RUN_ID runs/RUN_ID-analysis
uv run --locked python -m ai_autonomy export runs/RUN_ID runs/RUN_ID-redacted --omit-prompts
```

Replay requires the exact recorded Python source build and configuration, and
does not contact Ollama. It verifies the complete audit before advancing the
same engine with recorded arrivals, timeouts, actions and controls. Export
destinations must be new directories. Prompt-omitted analysis intentionally
cannot reproduce exact model input or independently replay the original run.
See [operator API](operator.md), [runtime settings](runtime.md), and
[exports](exports.md). The default horizon is thirty simulated days; performance
reference windows are shorter and documented separately.

## Selected stack

| Dependency | Exact pin | Purpose |
| --- | --- | --- |
| FastAPI | 0.165.0 | HTTP/WebSocket boundary, separate from engine ownership |
| Pydantic | 2.14.4 | Typed validation and exported JSON Schema |
| httpx | 0.29.0 | Asynchronous Ollama HTTP transport |
| uvicorn | 0.55.0 | ASGI service transport |
| websockets | 17.4 | Explicit WebSocket support without the broad uvicorn standard extra |
| Three.js / `@types/three` | 0.187.0 | Browser rendering and matching declarations |
| TypeScript | 7.0.2 | Browser type checking |
| Vite | 8.4.0 | Browser development/build tooling |
| `@types/node` | 24.19.4 | Node 24 tooling declarations |
| pytest / Ruff | 9.2.0 / 0.17.6 | Existing verification and lint tools |

The choices use package metadata retrieved from
[PyPI](https://pypi.org/) and the [npm registry](https://registry.npmjs.org/),
then executable compatibility checks. Vite's declared Node constraint is
`^20.19.0 || >=22.12.0`, which includes the selected Node runtime. The Python
resolver selected CPython 3.14-compatible artifacts. Only the Linux x86_64
installation was executed. HTTP/WS imports do not authorize transport code to
mutate simulation state. The service selects uvicorn's `websockets-sansio`
implementation; the older `websockets` implementation emits a
deprecation warning in this version.

## Local Ollama

Ollama 0.40.19 was rechecked at `http://127.0.0.1:11434`. Its installed readiness
candidate remains `qwen3:0.6b`, Q4_K_M, 522,653,767 bytes, manifest digest
`7df6b6e09427a769808717c0a93cadc4ae99ed4eb8bf5ca557c90846becea435`.
The process currently runs independently of this project. Follow
[DEVELOPMENT.md](../DEVELOPMENT.md) for pinned installation and startup details;
check `/api/version` and `/api/tags` instead of relying on an old process ID.

Both roles use this exact model in the current measured candidate. M7a's
representative workload and actual complaint-linked policy evidence are distinct
from full integrated M10 qualification. Model tags are mutable: each run verifies
the digest. A technically valid response does not imply good political judgment.
Endpoint credentials and unrelated host settings never belong in logs.

The CPU reference profile requires a bounded prompt cache in the Ollama daemon's
environment. Start that daemon with:

```sh
LLAMA_ARG_CACHE_RAM=2048 ollama serve
```

The value is MiB and limits the bundled llama.cpp server's prompt cache. It does
not reduce the 16,384-token model context, change output budgets or replace the
separate KV buffer. Ollama inherits this variable when launching its model child.
Set it in the actual service environment if Ollama is managed by a service;
exporting it in another shell cannot update an already running daemon. After a
controlled restart and a real request, verify that the runner log reports a
2,048 MiB prompt-cache limit. The installed `llama-server --help` documents
`--cache-ram` and `LLAMA_ARG_CACHE_RAM`; checking only the parent environment is
insufficient evidence that a child applied the setting.

The pinned sources document [Ollama's environment inheritance](https://github.com/ollama/ollama/blob/v0.40.19/llm/llama_server.go#L509-L539)
and the bundled [cache limit option and environment variable](https://github.com/ggml-org/llama.cpp/blob/52f6e0247a5a7b0aecaa8e70ac128f6942899c4c/common/arg.cpp#L1698-L1706).
The activation screen verified real cache eviction, a fresh runner lifetime RSS
high-water mark of 4,609,016 KiB and unchanged OOM counters. Its original temporary
process-discovery monitor missed the runner; that invalid zero-RSS result remains
preserved alongside the corrected direct-PID samples and kernel high-water mark.
Those diagnostic checks do not replace the full workload qualification.

The default 8,192 MiB prompt cache caused a kernel-confirmed global OOM kill in
the reference sandbox after earlier windows had passed. That failed environment
remains recorded and is not supported. The revised 0.10.3 reference keeps all
model, context, output, driver and timing settings, requires the 2,048 MiB cache,
and passed all three fresh windows with the warm backend retained between them.
Independent postflight verified one continuous runner, actual cache activation,
unchanged source/model identity and no new OOM event. The
[capacity report](capacity-r1.md) defines the measured scope; a cache setting
alone does not establish support for another workload or environment.

## Compatibility evidence and limits

Temporary checks and build products are preserved in
`.tmp/m0-dependencies-NYslAR/`; none are part of the permanent test suite.

- `uv sync --locked` installed into a fresh `clean-python` environment, and
  `uv pip check` passed for all 24 installed packages. `uv lock --check` passed.
- `npm ci --prefix web --ignore-scripts --no-audit --no-fund` installed the
  locked Linux dependencies successfully.
- A strict Pydantic request accepted valid data and rejected an extra field
  through FastAPI with HTTP 422. An asynchronous httpx ASGI request succeeded;
  uvicorn's WebSocket and recommended sansio transports imported successfully.
- TypeScript's strict check and a Vite production build of a temporary Three.js
  probe passed. Chromium 156 rendered a Three.js revision 187 mesh through
  WebGL2, reporting one draw call. The probe used software SwiftShader with
  headless-container flags, not a production browser support recommendation.
- Vite emitted a bundle-size warning for the temporary Three.js probe
  (525.43 kB minified, 130.04 kB gzip). No application bundle sizing or FPS
  acceptance follows from this probe.

All fixtures, probes and working reports belong in new paths under `.tmp/` and
must be preserved. A permanent package-wide harness still requires the explicit
request required by [CONSTRICTION.md](../CONSTRICTION.md). Current acceptance and
profile evidence is recorded in
[implementation progress](implementation.md) and the [decision register](decisions.md).

## Complete application clean-install check

Independent QA repeated setup in a fresh ignored source copy and Python
environment after the complete application and custom-map support were present.
`uv sync --locked`, dependency consistency, a fresh `npm ci`, strict TypeScript
checking and the Vite production build passed. The complete static/API/WebSocket
application loaded the bundled offline map, all 100 default residents, the three
emergency services and server facility. It checked actual Ollama tags and the
pinned digest for both roles, then finalized an operator-stop audit. Inference
generation was held in this installation check; sustained live qualification is
reported separately.

Evidence is `.tmp/qa-full-FF1seQD8/clean-setup/clean-result.json`, with copied-source
hashes and install/build transcripts in the same directory. That clean copy used
build `2d155944e6d3865d59eb3169ca8cef059de1a110bcd6131e623bba496dba8851`;
subsequent capacity-warning/readout fixes changed source but no dependency or
installation contract. The final production build and focused regressions were
run after those fixes.
