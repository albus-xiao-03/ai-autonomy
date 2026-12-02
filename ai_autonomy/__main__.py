"""Local R1 run, server, validation, replay and export entry points."""

from __future__ import annotations

import argparse
import asyncio
import json
import uuid
from pathlib import Path

from .serve_options import add_serve_options
from .venv_lease import acquire_reader


def configuration(path):
    from .scenario import RunConfig

    return RunConfig.model_validate_json(Path(path).read_text()) if path else RunConfig()


def main():
    parser = argparse.ArgumentParser(prog="python -m ai_autonomy")
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="serve the operator API and built Three.js client")
    add_serve_options(serve)
    run = commands.add_parser("run", help="run the complete city headlessly with actual Ollama")
    run.add_argument("--profile")
    run.add_argument("--output", default="runs")
    validate = commands.add_parser("validate", help="validate all fixed run settings")
    validate.add_argument("profile")
    replay_command = commands.add_parser(
        "replay", help="verify a finalized run without inference or a renderer"
    )
    replay_command.add_argument("directory")
    export = commands.add_parser("export", help="write a verified analysis/training bundle")
    export.add_argument("directory")
    export.add_argument("destination")
    export.add_argument("--omit-prompts", action="store_true")
    args = parser.parse_args()
    try:
        acquire_reader()
    except (ValueError, OSError, RuntimeError) as exc:
        parser.exit(1, f"venv usage check failed: {exc}\n")
    from .audit import canonical

    if args.command == "serve":
        from .operator_server import serve

        serve(args)
    elif args.command == "validate":
        from .geography import load_map
        from .hazards import validate_hazard_area

        config = configuration(args.profile)
        city = config.map_data or load_map()
        if (config.map_id, config.map_version) != (city.map_id, city.map_version):
            parser.error("configuration and map identities/versions do not match")
        for event in config.scheduled_hazards:
            validate_hazard_area(event, city)
        print(
            canonical(
                {
                    "valid": True,
                    "qualification": config.qualification,
                    "configuration": config.model_dump(mode="json"),
                }
            )
        )
    elif args.command == "run":
        from .inference import run_live
        from .simulation import create_simulation

        async def live():
            run_id = uuid.uuid4().hex
            engine = create_simulation(
                configuration(args.profile),
                audit_directory=Path(args.output) / run_id,
                run_id=run_id,
            )
            try:
                await engine.inference_service.verify_backends()
                await run_live(engine, engine.inference_service)
            except Exception as exc:
                if engine._state.terminal_reason != "system_failure":
                    engine._fail(exc)
                raise
            finally:
                await engine.inference_service.close()
                engine.audit.close()
            print(
                canonical(
                    {
                        "run_id": run_id,
                        "directory": str(engine.audit.directory),
                        "sim_time": engine.now,
                        "terminal_reason": engine._state.terminal_reason,
                        "complete": engine.audit.manifest["complete"],
                    }
                )
            )

        asyncio.run(live())
    elif args.command == "replay":
        from .audit import read_events
        from .geography import CityMap
        from .hazards import inject_hazard
        from .replay import replay
        from .scenario import RunConfig
        from .simulation import create_simulation, source_build

        directory = Path(args.directory)
        records = read_events(directory)
        manifest = json.loads((directory / "manifest.json").read_text())
        metadata = manifest["metadata"]
        if metadata["engine_build"] != source_build():
            parser.error(
                "replay requires the exact recorded Python build; use the recorded revision"
            )
        config = RunConfig.model_validate_json(canonical(metadata["configuration"]))
        city = CityMap.model_validate_json(canonical(metadata["map"]))
        engine = replay(
            lambda: create_simulation(config, city=city, run_id=manifest["run_id"]),
            records,
            input_handlers={
                "hazard": inject_hazard,
                "inference_lifecycle": lambda e, value: e.inference_service.ingest(value),
            },
        )
        print(
            canonical(
                {
                    "matched": True,
                    "run_id": engine._state.run_id,
                    "sim_time": engine.now,
                    "terminal_reason": engine._state.terminal_reason,
                }
            )
        )
    else:
        from .exports import export_run

        print(
            canonical(
                export_run(
                    args.directory, args.destination, include_raw_prompts=not args.omit_prompts
                )
            )
        )


if __name__ == "__main__":
    main()
