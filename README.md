# AI Autonomy

A Python city simulation with a Three.js Boston-inspired diorama. Rule and LLM
residents share the same action permissions and filtered observations. An Ollama
mayor governs finances, policies and projects; independent FD, PD and EMT respond
to reports. Citizens can remove the mayor by a vote, sustained protest or
physical control of its server facility. Every run has a structured audit and
renderer-free deterministic replay.

From the repository root, with the pinned Python/Node/Ollama environment:

The CPU reference profile requires `LLAMA_ARG_CACHE_RAM=2048` in the Ollama
daemon's environment. [Setup instructions](docs/setup.md) explain how to apply
and verify that limit before starting the application.

```sh
uv sync --locked
npm ci --prefix web --ignore-scripts --no-audit --no-fund
npm --prefix web run build
uv run --locked python -m ai_autonomy serve --host 0.0.0.0 --port 8000
```

Open the local server, configure the fixed run settings and start the city. In
a Docker sandbox, host access requires publishing port 8000 as described in the
sandbox instructions. The browser is optional:

```sh
uv run --locked python -m ai_autonomy validate scenarios/boston-default-v1.json
uv run --locked python -m ai_autonomy run --profile scenarios/boston-default-v1.json
uv run --locked python -m ai_autonomy replay runs/RUN_ID
uv run --locked python -m ai_autonomy export runs/RUN_ID runs/RUN_ID-analysis
```

The default retains 100 residents with a measured candidate mix of 98 rule and
two LLM residents, plus the LLM mayor. Both model roles use the pinned local
`qwen3:0.6b` digest. Candidate/profile qualification and the distinction between
model participation and good decisions are recorded in the capacity evidence;
changing fixed settings requires a new run. The 30-day horizon is simulated
time, not a claim that a month-long performance test has been completed.

- [Pinned setup and operation](docs/setup.md)
- [Operator API and browser](docs/operator.md)
- [Run configuration](docs/runtime.md) and [resolved design register](docs/decisions.md)
- [Government and finances](docs/government.md), [dispatch](docs/dispatch.md),
  [hazards](docs/hazards.md), [infrastructure](docs/infrastructure.md), [civic rules](docs/civic.md)
- [Inference](docs/inference.md), [audit](docs/audit.md), [analysis exports](docs/exports.md)
- [Implementation and independent QA evidence](docs/implementation.md)

The map and identities are synthetic and bundled offline. Runtime output lives
under ignored `runs/`. Verification harnesses remain temporary and ignored under
`.tmp/`; no permanent package-wide test suite was developed.
