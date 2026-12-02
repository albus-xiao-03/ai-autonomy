"""Regenerate or verify the reference runtime and development wheel locks."""

import argparse
import json
import os
import platform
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


def pip(*args):
    subprocess.run(
        [
            sys.executable,
            "-Im",
            "pip",
            "--isolated",
            "--disable-pip-version-check",
            *map(str, args),
        ],
        env={**os.environ, "PIP_CONFIG_FILE": os.devnull},
        check=True,
    )


def resolve(direct, report, extra):
    pip(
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


def download(wheels, work):
    dest = work / "wheels"
    dest.mkdir(exist_ok=True)
    requirements = work / "download.txt"
    requirements.write_text(
        "".join(f"{w.name} @ {w.url} --hash=sha256:{w.digest}\n" for w in wheels.values())
    )
    pip(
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


def verify_set(root, work, dev, wheels, digest):
    check_inputs(root, dev, digest, wheels)
    direct, _ = inputs(root, dev)
    dest = download(wheels, work)
    selected = resolve(direct, work / "offline.json", ["--no-index", "--find-links", dest])
    if {n: w.digest for n, w in selected.items()} != {n: w.digest for n, w in wheels.items()}:
        raise ValueError(f"offline closure differs from lock (dev={dev})")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["generate", "check"])
    parser.add_argument("--constraints", type=Path, help="seed versions for a deliberate migration")
    args = parser.parse_args()
    from importlib.metadata import version

    if (
        sys.prefix == sys.base_prefix
        or sys.version_info[:2] != (3, 14)
        or platform.machine() != "x86_64"
        or sys.platform != "linux"
        or version("pip") != "26.3"
    ):
        parser.error("use a separate Linux x86_64 CPython 3.14 venv with pip==26.3")
    (ROOT / ".tmp").mkdir(exist_ok=True)
    work = Path(tempfile.mkdtemp(dir=ROOT / ".tmp", prefix="wheel-resolution-"))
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
            wheels = resolve(direct, group / "report.json", extra)
            if any(wheels.get(n) != w for n, w in runtime.items()):
                raise ValueError("development resolution overrides runtime")
            generated[filename] = render(
                [w for n, w in wheels.items() if n not in runtime], digest, dev
            )
        else:
            digest, additions = parse_lock((ROOT / filename).read_bytes(), dev)
            if additions.keys() & runtime.keys():
                raise ValueError("duplicate runtime pin in development lock")
            wheels = runtime | additions
        verify_set(ROOT, group, dev, wheels, digest)
        if not dev:
            runtime = wheels
    group = work / "launcher"
    group.mkdir()
    tooling = "requirements-launcher.txt"
    if args.mode == "generate":
        parser_wheels = resolve({"packaging": "26.4"}, group / "report.json", [])
        contents = render(parser_wheels.values(), sha256(b"packaging==26.4").hexdigest())
        generated[tooling] = contents
    else:
        contents = (ROOT / tooling).read_text()
    tool = parser_lock(contents.encode())
    download({tool.name: tool}, group)
    for filename, contents in generated.items():
        (ROOT / filename).write_text(contents)
    print(f"Verified runtime and development closure. Resolver evidence: {work}")


if __name__ == "__main__":
    main()
