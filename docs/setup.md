# Setup and local operation

On Debian 13 x86_64, install CPython 3.15.2, Node 26.14.0 and npm 12.2.3.
The launcher also supports CPython 3.14 (tested with 3.14.10). Node 26.3.0 and
26.3.1 work with their bundled npm 11.16.0. Node 24.22.3 and npm 11.21.3 are
also supported. Create a virtual environment with pip in the checkout.
When switching Python minors, choose a fresh venv directory.

```sh
python3.15 -m venv .venv
. .venv/bin/activate
python start.py --manifest scenarios/boston-run.toml
```

The launcher verifies or installs the hash-locked runtime with the selected
interpreter, installs the locked frontend dependencies and builds the production
client. Open the reported browser URL (default `http://127.0.0.1:8000`).
Use **New run** to configure the seed, map, population, roles and horizon.
Setup and prompt previews work offline. Submission verifies the mayor and, when LLM residents are present, the resident model and digest. Model installation, pulls and service configuration
are separate operator steps. The measured R1 CPU profile requires the Ollama
cache setting below. [Reference capacity](capacity-r1.md)

An absolute interpreter and launcher work from any directory:

```sh
/path/to/venv/bin/python /path/to/checkout/start.py --manifest ./my-city.toml --port 8100 --output ./runs
```

The default output is `runs/` in the launcher's checkout. Explicit output and
TOML paths resolve from the calling directory. The filter file resolves from
the TOML directory. Python selection belongs to the process operator.
[Observation filter contract](inference.md#observation-filters)

For a sandbox use `--host 0.0.0.0 --port 8000`. On its host, publish the port
with `sbx port publish <sandbox-name> 8000:8000/tcp4`. Port zero selects an
available port. SIGINT and SIGTERM shut down the foreground server and close
the active run.

## Direct CLI and lock maintenance

A headless installation needs only a prepared Python venv and the checkout.
Install the locked runtime and run the module from the repository root:

```sh
python -m pip install --only-binary=:all: --require-hashes -r requirements.txt
python -m ai_autonomy validate scenarios/boston-run.toml
python -m ai_autonomy check-prompts --manifest scenarios/boston-run.toml
python -m ai_autonomy run --manifest scenarios/boston-run.toml --output runs
python -m ai_autonomy replay runs/RUN_ID
python -m ai_autonomy export runs/RUN_ID runs/RUN_ID-analysis
python -m ai_autonomy export runs/RUN_ID runs/RUN_ID-omitted --omit-prompts
python -m ai_autonomy serve --manifest scenarios/boston-run.toml --host 127.0.0.1 --port 8000
```

For a direct command from another directory, set `PYTHONPATH` to the absolute
checkout. Replay requires the recorded engine build. Full and prompt-omitted
exports require new destination directories. Direct serve pins manual
`web/dist` when present, otherwise the last published launcher generation.
With neither present it serves the API. For client development use
`npm --prefix web run dev` alongside the API.

For development tools use `python -m pip install --require-hashes -r requirements-dev.txt`.
The same requirements files work on both Python minors. The runtime lock selects
the matching native wheels for `pydantic-core` and `websockets`.

The runtime and dev locks derive from `pyproject.toml`. To regenerate them,
prepare separate CPython 3.15 and 3.14 virtual environments on Linux x86_64.
Install pip 26.3 in both. With the 3.15 environment active, set `PY314` to the
3.14 environment's Python executable, then generate and verify the locks.

```sh
PY314=/path/to/python3.14-venv/bin/python
python -m pip install pip==26.3
"$PY314" -m pip install pip==26.3
python tools/lock.py generate --other-python "$PY314"
python tools/lock.py check
"$PY314" tools/lock.py check
```

Check mode verifies direct-input identities and resolves both closures offline
against authenticated wheels after acquisition. Review generated lock changes
before committing. The launcher uses the runtime lock and the pinned
`packaging` parser in `requirements-launcher.txt`.

## Concurrent use and recovery

A direct CLI reader needs read/execute access to its prepared venv and write
access to its chosen output. Linux file locks on the existing venv directory and
`pyvenv.cfg` coordinate use across checkouts. A venv-in-use diagnostic means a
change needs exclusive access. Finish the active command or stop the server
before retrying. On interruption rerun the launcher. It verifies the saved
repair inventory and original wheels before completing the pending install,
then evaluates the current checkout. Preserve the recovery record and restore
any missing or damaged archived artifacts identified in the diagnostic. A
conflicting installed consumer must be reconciled before the proposed change
can proceed. A separate venv also isolates incompatible pins.

Pip can leave a temporary metadata file behind if installation is interrupted.
When a version change retires its `.dist-info` directory, the launcher preserves
recognized, unclaimed temporaries under
`<site-packages>/.ai-autonomy-retained-<transaction>/<original .dist-info>/`
and prints the original and retained paths. The retained file keeps its bytes
and permissions. An unexpected file or a temporary claimed by another package
blocks the change and stays at its original path.

Each launch builds into its own directory under `web/.launcher-builds/`.
Existing servers pin their selected directories. To reclaim disk offline,
exclude new launches, stop every launcher and direct server using this checkout
and wait for stage guardians and their workers to exit. Read the generation
name in `web/.launcher-builds/current`. Preserve that generation, the pointer,
and `web/dist`. Remove only abandoned staging directories and obsolete
unreferenced generations while the checkout is quiescent. Defer cleanup if
ownership is uncertain.

## Selected stack

| Dependency | Exact pin | Purpose |
| --- | --- | --- |
| FastAPI | 0.165.1 | HTTP/WebSocket boundary, separate from engine ownership |
| Pydantic | 2.14.4 | Typed validation and exported JSON Schema |
| httpx | 0.29.0 | Asynchronous Ollama HTTP transport |
| uvicorn | 0.55.0 | ASGI service transport |
| websockets | 17.4 | Explicit WebSocket support without the broad uvicorn standard extra |
| Three.js / `@types/three` | 0.187.0 | Browser rendering and matching declarations |
| TypeScript | 7.0.2 | Browser type checking |
| Vite | 8.4.1 | Browser development/build tooling |
| `@types/node` | 26.6.11 | Node 26 tooling declarations |
| pytest / Ruff | 9.2.0 / 0.17.6 | Existing verification and lint tools |

The Linux x86_64 wheel locks cover both supported CPython minors.
Vite's Node constraint, `^20.19.0 || >=22.12.0`, includes all supported
Node versions. The npm lockfile records the transitive releases selected within
upstream version ranges. [PyPI](https://pypi.org/) · [npm registry](https://registry.npmjs.org/)

HTTP/WS imports do not authorize transport code to mutate simulation state.
The service selects uvicorn's `websockets-sansio` implementation; the older
`websockets` implementation emits a deprecation warning in this version.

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

## Historical R1 compatibility evidence and limits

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

## Historical R1 clean-install check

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
