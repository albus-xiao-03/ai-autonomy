"""Prepare the selected environment and run the simulator's foreground server."""

import argparse
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

from ai_autonomy.serve_options import add_serve_options


def main():
    root = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    add_serve_options(parser)
    parser.set_defaults(output=None)
    args = parser.parse_args()
    output = (Path(args.output) if args.output is not None else root / "runs").resolve()
    if args.experiment is not None and not args.experiment.strip():
        parser.error("--experiment requires a nonempty TOML path")
    experiment = Path(args.experiment).resolve() if args.experiment is not None else None
    if (
        sys.version_info[:2] not in {(3, 14), (3, 15)}
        or sys.implementation.name != "cpython"
        or sys.platform != "linux"
    ):
        parser.exit(
            1,
            f"prerequisite check failed: detected {sys.implementation.name} "
            f"{sys.version.split()[0]} on {sys.platform}. Use Linux x86_64 CPython 3.14 or 3.15.\n",
        )
    from ai_autonomy.client_build import build_client, npm_preflight
    from ai_autonomy.stages import STOP_SIGNALS, run_stage, supervise_signals
    from ai_autonomy.venv_lease import VenvIdentityChanged

    supervise_signals()
    stage = "prerequisite check"
    try:
        from ai_autonomy.provision import preflight, prepare_runtime

        preflight(root)
        npm = npm_preflight(root)
        stage = "runtime verification"
        build = root / "build" / "launcher"
        build.mkdir(parents=True, exist_ok=True)
        work = Path(tempfile.mkdtemp(dir=build))
        usage_fd = prepare_runtime(root, work, run_stage)
        stage = "client preparation"
        generation = build_client(root, npm, usage_fd)
        stage = "server handoff"
        command = [
            sys.executable,
            "-I",
            "-S",
            "-X",
            f"pycache_prefix={work / 'serve-cache'}",
            str(root / "ai_autonomy/isolated.py"),
            "serve",
            str(work / "runtime.json"),
            "--host",
            args.host,
            "--port",
            str(args.port),
            "--output",
            str(output),
        ]
        if experiment is not None:
            command.extend(["--experiment", str(experiment)])
        env = dict(
            os.environ,
            AI_AUTONOMY_USAGE_FD=str(usage_fd),
            AI_AUTONOMY_CLIENT_GENERATION=generation.name,
        )
        os.chdir(root)
        previous = signal.pthread_sigmask(signal.SIG_BLOCK, STOP_SIGNALS)
        try:
            os.set_inheritable(usage_fd, True)
            os.execve(sys.executable, command, env)
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, previous)
    except VenvIdentityChanged as exc:
        # Re-run preflight using the interpreter now located at the original
        # venv spelling. Its version, scheme and installed pip can all differ.
        try:
            os.execv(sys.executable, [sys.executable, *sys.argv])
        except OSError as restart_error:
            sys.exit(f"venv changed during {stage}: {exc}. Could not restart: {restart_error}")
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as exc:
        sys.exit(f"{stage} failed: {exc}")


if __name__ == "__main__":
    main()
