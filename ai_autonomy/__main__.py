"""Local R1 run, server, validation, replay and export entry points."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import uuid
from pathlib import Path

from .serve_options import add_serve_options
from .venv_lease import acquire_reader


def main():
    parser = argparse.ArgumentParser(prog="python -m ai_autonomy")
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="serve the operator API and built Three.js client")
    add_serve_options(serve)
    run = commands.add_parser("run", help="run the complete city headlessly with actual Ollama")
    run.add_argument("--manifest", required=True)
    run.add_argument("--output", default="runs")
    validate = commands.add_parser("validate", help="validate all fixed run settings")
    validate.add_argument("manifest")
    checker = commands.add_parser(
        "check-prompts", help="check role instructions offline or probe their declared models"
    )
    checker.add_argument("--manifest", required=True)
    checker.add_argument("--probe-models", action="store_true")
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
    from .engine import OpportunityFailure
    from .hook_binding import HookError

    try:
        execute(args, parser)
    except HookError as exc:
        diagnostic = {"stage": exc.stage, "category": exc.category}
        if exc.actor_id is not None:
            diagnostic["actor_id"] = exc.actor_id
        print(json.dumps(diagnostic), file=sys.stderr)
        raise SystemExit(1) from None
    except OpportunityFailure as exc:
        print(json.dumps(exc.evidence), file=sys.stderr)
        raise SystemExit(1) from None
    except (ValueError, OSError) as exc:
        parser.exit(1, f"{args.command}: {exc}\n")


def execute(args, parser):
    from .audit import canonical

    if args.command == "serve":
        from .operator_server import serve

        serve(args)
    elif args.command in {"validate", "check-prompts"}:
        from .run_manifest import load_manifest

        inputs = load_manifest(args.manifest)
        if args.command == "check-prompts":
            from .prompt_checker import check_prompts

            code, report = asyncio.run(check_prompts(inputs, probe_models=args.probe_models))
            print(canonical(report))
            raise SystemExit(code)
        print(
            canonical(
                {
                    "valid": True,
                    "manifest": str(inputs.path),
                    "sha256": inputs.hashes["toml"],
                    "revision_sha256": inputs.revision_sha256,
                    "configuration": inputs.configuration.model_dump(mode="json"),
                }
            )
        )
    elif args.command == "run":
        from .inference import run_live
        from .simulation import close_run, create_simulation
        from .telemetry import summarize_inference

        async def live():
            run_id = uuid.uuid4().hex
            engine = await create_simulation(
                args.manifest, audit_directory=Path(args.output) / run_id, run_id=run_id
            )
            try:
                await run_live(engine, engine.inference_service)
            except Exception as exc:
                if engine._state.terminal_reason != "system_failure":
                    engine._fail(exc)
                raise
            finally:
                await close_run(engine)
            participation = summarize_inference(engine._state)
            print(
                canonical(
                    {
                        "run_id": run_id,
                        "directory": str(engine.audit.directory),
                        "sim_time": engine.now,
                        "terminal_reason": engine._state.terminal_reason,
                        "complete": engine.audit.manifest["complete"],
                        "participation": {
                            group: {key: row["counts"] for key, row in participation[group].items()}
                            for group in ("actors", "roles")
                        },
                    }
                )
            )

        asyncio.run(live())
    elif args.command == "replay":
        from .replay import ReplayMismatch, replay_directory

        try:
            engine = replay_directory(args.directory)
        except ReplayMismatch as exc:
            parser.exit(1, f"replay failed: {exc}\n")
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
