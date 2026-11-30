# M0 development setup

M0 selects Debian 13 on x86_64, CPython 3.14.10, Node.js 24.22.3,
npm 11.21.3, uv 0.13.10 and Chromium 156.0.8078.114 as the initial
development platform. The existing environment was rechecked on 2026-11-30.
This is a compatibility selection, not an R1 workload qualification. Other
platforms and browser versions have not been evaluated. M10 owns clean full
application setup, performance and supported-platform acceptance.

## Install the pinned dependencies

Use the runtime installation instructions and exact system package versions in
[DEVELOPMENT.md](../DEVELOPMENT.md) when preparing an equivalent Debian sandbox.
That document's environment-only restriction describes the earlier task; the
owner's implementation start instruction now authorizes M0. Its old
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

The Python project is currently a uv virtual project (`package = false`). Run
modules from the checkout with `.venv/bin/python` or `uv run --locked python`.
A distribution backend and service/browser entry points will be introduced
with their implementation milestones. M0 does not provide a running city,
HTTP server, browser application, or permanent package-wide test harness.

## Selected stack

| Dependency | Exact pin | Purpose |
| --- | --- | --- |
| FastAPI | 0.165.0 | Future HTTP/WebSocket boundary, separate from engine ownership |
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
mutate simulation state. Use uvicorn's `websockets-sansio` implementation when
the service is introduced; the older `websockets` implementation emits a
deprecation warning in this version.

## Local Ollama

Ollama 0.40.19 was rechecked at `http://127.0.0.1:11434`. Its installed readiness
candidate remains `qwen3:0.6b`, Q4_K_M, 522,653,767 bytes, manifest digest
`7df6b6e09427a769808717c0a93cadc4ae99ed4eb8bf5ca557c90846becea435`.
The process currently runs independently of this project. Follow
[DEVELOPMENT.md](../DEVELOPMENT.md) for pinned installation and startup details;
check `/api/version` and `/api/tags` instead of relying on an old process ID.

This candidate is not selected as a supported mayor or resident model. M7a must
measure representative combined workloads; M7 and M10 must qualify the
integrated profile. Model tags are mutable: record and verify the actual digest
for each run. M0 has made no live-model quality, throughput or participation
claim. Endpoint credentials and unrelated host settings must never enter logs.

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
request required by [CONSTRICTION.md](../CONSTRICTION.md). The remaining milestone
gates and unresolved profile choices are tracked alongside the M0 contracts.
