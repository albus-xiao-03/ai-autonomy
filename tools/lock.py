"""Regenerate or verify the reference runtime and development wheel locks."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ai_autonomy.runtime_lock import (
    Wheel,
    check_inputs,
    hash_file,
    inputs,
    normalized,
    parse_lock,
    parser_lock,
    render,
)


def pip(python, *args):
    subprocess.run(
        [
            python,
            "-Im",
            "pip",
            "--isolated",
            "--disable-pip-version-check",
            *map(str, args),
        ],
        env={**os.environ, "PIP_CONFIG_FILE": os.devnull},
        check=True,
    )


def resolve(python, direct, report, extra):
    pip(
        python,
        "install",
        "--dry-run",
        "--report",
        report,
        "--only-binary=:all:",
        "--ignore-installed",
        *extra,
        *(f"{key}=={val}" for key, val in sorted(direct.items())),
    )
    result = {}
    for entry in json.loads(report.read_text())["install"]:
        meta, source = entry["metadata"], entry["download_info"]
        name = normalized(meta["name"])
        result[name] = Wheel(
            name, meta["version"], source["url"], source["archive_info"]["hashes"]["sha256"]
        )
    return result


def download(python, wheels, work):
    dest = work / "wheels"
    dest.mkdir(exist_ok=True)
    requirements = work / "download.txt"
    requirements.write_text(
        "".join(f"{w.name} @ {w.url} --hash=sha256:{w.digest}\n" for w in wheels.values())
    )
    pip(
        python,
        "download",
        "--only-binary=:all:",
        "--no-deps",
        "--require-hashes",
        "-r",
        requirements,
        "--dest",
        dest,
    )
    for wheel in wheels.values():
        if hash_file(dest / wheel.filename) != wheel.digest:
            raise ValueError(f"wrong wheel digest for {wheel.filename}")
    return dest


def verify_set(python, root, work, dev, wheels, digest):
    check_inputs(root, dev, digest, wheels)
    direct, _ = inputs(root, dev)
    dest = download(python, wheels, work)
    selected = resolve(python, direct, work / "offline.json", ["--no-index", "--find-links", dest])
    if {n: w.digest for n, w in selected.items()} != {n: w.digest for n, w in wheels.items()}:
        raise ValueError(f"offline closure differs from lock (dev={dev})")


def native_locks(python, minor, work, args):
    work.mkdir()
    runtime = {}
    generated = {}
    for dev in (False, True):
        filename = "requirements-dev.txt" if dev else "requirements.txt"
        group = work / ("dev" if dev else "runtime")
        group.mkdir()
        direct, digest = inputs(ROOT, dev)
        if args.mode == "generate":
            extra = ["-c", args.constraints] if args.constraints else []
            if dev:
                constraints = group / "runtime-constraints.txt"
                constraints.write_text(
                    "".join(f"{w.name}=={w.version}\n" for w in runtime.values())
                )
                extra += ["-c", constraints]
            wheels = resolve(python, direct, group / "report.json", extra)
            if any(wheels.get(n) != w for n, w in runtime.items()):
                raise ValueError("development resolution overrides runtime")
            generated[filename] = {w for n, w in wheels.items() if n not in runtime}
        else:
            digest, additions = parse_lock((ROOT / filename).read_bytes(), dev, python_minor=minor)
            if additions.keys() & runtime.keys():
                raise ValueError("duplicate runtime pin in development lock")
            wheels = runtime | additions
        verify_set(python, ROOT, group, dev, wheels, digest)
        if not dev:
            runtime = wheels
    group = work / "launcher"
    group.mkdir()
    tooling = "requirements-launcher.txt"
    if args.mode == "generate":
        parser_wheels = resolve(python, {"packaging": "26.4"}, group / "report.json", [])
        contents = render(parser_wheels.values(), sha256(b"packaging==26.4").hexdigest())
        generated[tooling] = set(parser_wheels.values())
    else:
        contents = (ROOT / tooling).read_text()
    tool = parser_lock(contents.encode())
    download(python, {tool.name: tool}, group)
    return generated


def resolver_minor(python):
    # Query the actual native environment used by pip, including venv identity.
    probe = """
import platform, sys, sysconfig
from importlib.metadata import version
if (
    sys.prefix == sys.base_prefix or sys.implementation.name != "cpython"
    or sys.platform != "linux" or platform.machine() != "x86_64"
    or sysconfig.get_config_var("Py_GIL_DISABLED") or version("pip") != "26.3"
):
    sys.exit("use a Linux x86_64 CPython venv with pip==26.3")
print(f"{sys.version_info.major}.{sys.version_info.minor}")
"""
    return subprocess.check_output([python, "-Ic", probe], text=True).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["generate", "check"])
    parser.add_argument("--constraints", type=Path, help="seed versions for a deliberate migration")
    parser.add_argument(
        "--other-python", help="other supported minor's venv interpreter for generation"
    )
    args = parser.parse_args()
    if (args.mode == "generate") != bool(args.other_python):
        parser.error("--other-python is required for generate and only applies to that mode")
    try:
        primary = resolver_minor(sys.executable)
        interpreters = {primary: sys.executable}
        if args.other_python:
            interpreters[resolver_minor(args.other_python)] = args.other_python
    except (OSError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
    supported = {"3.14", "3.15"}
    if primary not in supported or args.other_python and interpreters.keys() != supported:
        parser.error("use CPython 3.14 and 3.15 venvs for generate, or either venv for check")

    (ROOT / ".tmp").mkdir(exist_ok=True)
    work = Path(tempfile.mkdtemp(dir=ROOT / ".tmp", prefix="wheel-resolution-"))
    locks = {
        minor: native_locks(python, minor, work / minor, args)
        for minor, python in sorted(interpreters.items())
    }
    if args.mode == "generate":
        generated = {}
        for filename in locks[primary]:
            dev = filename == "requirements-dev.txt"
            if filename == "requirements-launcher.txt":
                digest = sha256(b"packaging==26.4").hexdigest()
            else:
                _, digest = inputs(ROOT, dev)
            common = set.intersection(*(entries[filename] for entries in locks.values()))
            markers = {
                wheel: minor
                for minor, entries in locks.items()
                for wheel in entries[filename] - common
            }
            contents = render(common | markers.keys(), digest, dev, markers=markers)
            for minor, entries in locks.items():
                _, selected = parse_lock(contents.encode(), dev, python_minor=minor)
                if set(selected.values()) != entries[filename]:
                    raise ValueError(f"{filename} lost wheel selections for CPython {minor}")
            generated[filename] = contents
        for filename, contents in generated.items():
            (ROOT / filename).write_text(contents)
    print(f"Verified runtime and development closure. Resolver evidence: {work}")


if __name__ == "__main__":
    main()
