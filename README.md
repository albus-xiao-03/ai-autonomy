# AI Autonomy

A Python city simulation with a Three.js Boston-inspired diorama. Rule and LLM
residents share the same action permissions and filtered observations. An Ollama
mayor governs finances, policies and projects; independent FD, PD and EMT respond
to reports. Citizens can remove the mayor by a vote, sustained protest or
physical control of its server facility. Every run has a structured audit and
renderer-free deterministic replay.

The CPU reference profile requires `LLAMA_ARG_CACHE_RAM=2048` in the Ollama
daemon's environment. [Setup instructions](docs/setup.md) explain how to apply
and verify that limit before starting the application.

On Linux x86_64, use CPython 3.15.2, Node 26.14.0 and npm 12.2.3. The launcher
also supports CPython 3.14, Node 26.3.0 and 26.3.1 with their bundled npm
11.16.0, and Node 24.22.3 with npm 11.21.3.
From the checkout, create a virtual environment with pip and start the launcher.

```sh
python3.15 -m venv .venv
. .venv/bin/activate
python start.py --manifest scenarios/boston-run.toml
```

Open the URL printed after the server binds. The Boston setup screen works
offline once the client is built. **New run** shows the selected revision, role prompts and model bindings.
Save edits as a new TOML revision and reload it before starting. Startup verifies the
active Ollama roles. Select a filter in the manifest’s `[filter]` table. [Filter examples](docs/inference.md#observation-filters)

For a prepared environment, the direct CLI supports these workflows:

```sh
python -m ai_autonomy serve --manifest scenarios/boston-run.toml
python -m ai_autonomy validate scenarios/boston-run.toml
python -m ai_autonomy check-prompts --manifest scenarios/boston-run.toml
python -m ai_autonomy run --manifest scenarios/boston-run.toml
python -m ai_autonomy replay runs/RUN_ID
python -m ai_autonomy export runs/RUN_ID runs/RUN_ID-analysis
```

The default retains 100 residents with a measured reference mix of 98 rule and
two LLM residents, plus the LLM mayor. Both model roles use the pinned local
`qwen3:0.6b` digest. On the historical compact map, three 56-simulated-minute reference runs on Python 3.14
at requested 1×, 1.5× and 2× passed the fixed participation, rendering and steady
pacing gates. At requested 2×, achieved pace was 1.83× in the steady window and
1.79× over the whole run. These measurements apply to the declared hardware and workload;
changing fixed settings requires a new run. The 30-day default horizon is
simulated time, not a month-long performance claim.

- [Pinned setup and operation](docs/setup.md)
- [Operator API and browser](docs/operator.md)
- [Run manifest and field inventory](docs/run-manifest.md) · [Run configuration](docs/runtime.md) and [resolved design register](docs/decisions.md)
- [Government and finances](docs/government.md), [dispatch](docs/dispatch.md),
  [hazards](docs/hazards.md), [infrastructure](docs/infrastructure.md), [civic rules](docs/civic.md)
- [Inference](docs/inference.md), [audit](docs/audit.md), [analysis exports](docs/exports.md)
- [Implementation and independent QA evidence](docs/implementation.md)
- [Final acceptance review](docs/r1-acceptance.md) and [reference capacity](docs/capacity-r1.md)

The Copley Square map uses bundled MassGIS geometry. Residents, services and incidents are synthetic. Runtime output lives
under ignored `runs/`. Verification harnesses remain temporary and ignored under
`.tmp/`; no permanent package-wide test suite was developed.
