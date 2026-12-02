"""Prepare the selected venv from authenticated wheels, under inode-based leases."""

import fcntl
import json
import os
import platform
import shutil
import subprocess
import sys
import sysconfig
import uuid
from pathlib import Path

from .runtime_lock import hash_file, load_runtime, parse_lock, parser_lock
from .venv_lease import PENDING, check_clean, check_identity, entry_gate, identity, open_usage

SHIM = Path(__file__).with_name("isolated.py").resolve()


def pip_env():
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PIP_", "PYTHON"))}
    env["PIP_CONFIG_FILE"] = os.devnull
    return env


def isolated(work, *args):
    return [
        sys.executable,
        "-I",
        "-S",
        "-B",
        "-X",
        f"pycache_prefix={work / 'private-bytecode'}",
        str(SHIM),
        *map(str, args),
    ]


def pip(work, *args):
    return isolated(work, "pip", "--isolated", "--disable-pip-version-check", *args)


def preflight(root):
    if (
        sys.implementation.name != "cpython"
        or sys.version_info[:2] != (3, 14)
        or sys.platform != "linux"
        or platform.machine() != "x86_64"
        or sysconfig.get_config_var("Py_GIL_DISABLED")
    ):
        raise RuntimeError(
            f"detected {platform.python_implementation()} {platform.python_version()} "
            f"{sys.platform}/{platform.machine()}. Use Linux x86_64 CPython 3.14"
        )
    if sys.prefix == sys.base_prefix:
        raise RuntimeError(f"system Python at {sys.executable}. Create and select a venv with pip")
    prefix = Path(sys.prefix).resolve()
    for key in ("purelib", "platlib", "scripts", "data"):
        if not Path(sysconfig.get_path(key)).resolve().is_relative_to(prefix):
            raise RuntimeError(f"pip target {key} escapes venv {prefix}")
    load_runtime(root)
    parser_lock((root / "requirements-launcher.txt").read_bytes())
    # Do not import even pip until synchronized with a previous package writer.
    with entry_gate(prefix):
        fd = open_usage(prefix, fcntl.LOCK_SH)
        try:
            proc = subprocess.run(
                pip(root / ".tmp" / uuid.uuid4().hex, "--version"),
                env=pip_env(),
                capture_output=True,
                check=False,
            )
            if proc.returncode:
                raise RuntimeError(f"pip unavailable in {sys.executable}. Install venv-local pip")
        finally:
            os.close(fd)


def fsync(path):
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def download(root, work):
    selected = {}
    for filename in ("requirements.txt", "requirements-launcher.txt"):
        target = work / filename
        shutil.copyfile(root / filename, target)
        _, group = parse_lock(target.read_bytes())
        selected.update(group)
    # Resolve relative file sources only at lock generation. Fetch exact approved
    # locators so direct-reference provenance does not depend on an index mirror.
    reqs = work / "sources.txt"
    reqs.write_text(
        "".join(f"{w.name} @ {w.url} --hash=sha256:{w.digest}\n" for w in selected.values())
    )
    subprocess.run(
        pip(
            work,
            "download",
            "--no-deps",
            "--only-binary=:all:",
            "--require-hashes",
            "--dest",
            work,
            "-r",
            reqs,
        ),
        env=pip_env(),
        cwd=root,
        check=True,
    )
    for w in selected.values():
        if hash_file(work / w.filename) != w.digest:
            raise ValueError(f"wheel integrity: expected {w.filename} {w.digest}")


def inherited_sites():
    # Include metadata visible to the invoking interpreter, including system sites
    # and recognized editable distributions, without letting these paths run code.
    libs = {Path(sysconfig.get_path(k)).resolve() for k in ("purelib", "platlib")}
    inherited = [
        str(Path(p).resolve())
        for p in sys.path
        if p and Path(p).is_dir() and Path(p).resolve() not in libs
    ]
    return inherited


def inspect(work, folder):
    target = work / "inspection.json"
    environment = work / "inherited.json"
    environment.write_text(json.dumps(inherited_sites()))
    subprocess.run(isolated(work, "inspect", folder, target, environment), check=True)
    return json.loads(target.read_text())


def create_journal(work, prefix, usage, state):
    directory = prefix / (".ai-autonomy-recovery-" + uuid.uuid4().hex)
    directory.mkdir(mode=0o700)
    names = ["requirements.txt", "requirements-launcher.txt", "inherited.json"]
    for lock in names[:2]:
        _, wheels = parse_lock((work / lock).read_bytes())
        names.extend(w.filename for w in wheels.values())
    for name in names:
        shutil.copyfile(work / name, directory / name)
    (directory / "inventory.json").write_text(json.dumps(state, sort_keys=True))
    names.append("inventory.json")
    record = {
        "format": 1,
        "venv": list(identity(usage)),
        "prefix": str(prefix),
        "files": {name: hash_file(directory / name) for name in names},
    }
    record_path = directory / "record.json"
    record_path.write_text(json.dumps(record, sort_keys=True))
    for path in directory.iterdir():
        fsync(path)
    fsync(directory)
    fsync(prefix)
    pending = {
        "format": 1,
        "directory": directory.name,
        "record_sha256": hash_file(record_path),
        "lock_sha256": record["files"]["requirements.txt"],
    }
    marker = directory / "pending"
    marker.write_text(json.dumps(pending))
    fsync(marker)
    os.replace(marker, prefix / PENDING)
    fsync(prefix)
    return directory


def read_journal(prefix, usage):
    from .wheel_inventory import scheme

    try:
        (prefix / PENDING).lstat()
    except FileNotFoundError:
        return None
    marker = json.loads((prefix / PENDING).read_bytes())
    directory = prefix / marker["directory"]
    if (
        marker["format"] != 1
        or directory.parent != prefix
        or directory.is_symlink()
        or not directory.name.startswith(".ai-autonomy-recovery-")
    ):
        raise ValueError("invalid pending package repair directory")

    def authenticate(path, expected):
        if path.is_symlink() or not path.is_file() or hash_file(path) != expected:
            raise ValueError(f"pending repair requires {path.name} sha256 {expected}")

    record = directory / "record.json"
    authenticate(record, marker["record_sha256"])
    data = json.loads(record.read_bytes())
    if (
        data["format"] != 1
        or data["prefix"] != str(prefix)
        or tuple(data["venv"]) != identity(usage)
    ):
        raise ValueError("repair record names a different venv")
    authenticate(directory / "requirements.txt", marker["lock_sha256"])
    for name, digest in data["files"].items():
        if Path(name).name != name:
            raise ValueError("invalid recovery inventory path")
        authenticate(directory / name, digest)
    for name in ("requirements.txt", "requirements-launcher.txt"):
        _, wheels = parse_lock((directory / name).read_bytes())
        for w in wheels.values():
            authenticate(directory / w.filename, w.digest)
    if json.loads((directory / "inventory.json").read_bytes())["scheme"] != scheme():
        raise ValueError("repair installation scheme changed")
    return directory


def apply_journal(root, work, directory, locks, run_stage):
    from .wheel_inventory import PREFIX, confined

    saved = json.loads((directory / "inventory.json").read_text())
    observed = inspect(work, directory)
    targets = saved["repair"]
    if set(observed["repair"]) - set(targets):
        raise ValueError("a previously verified member changed during pending repair")
    # Reconcile the finite, archived set. Never let a partial or externally
    # edited RECORD expand the scope of an uninstall.
    cleanup = set()
    for name in targets:
        authority = set(saved["old"][name]) | set(saved["destinations"][name])
        if not set(observed["old"][name]) <= authority:
            raise ValueError(f"unexpected ownership change in partial installation of {name}")
        cleanup.update(authority)
    for rel in cleanup:
        confined(PREFIX / rel)
    for rel in sorted(cleanup):
        path = PREFIX / rel
        path.unlink(missing_ok=True)
    # Old dist-info directories may have nested license trees. Remove all
    # emptied ancestors up to the metadata root so discovery cannot see a
    # second, nameless distribution after a version transition.
    metadata_dirs = {
        parent
        for rel in cleanup
        for parent in (PREFIX / rel).parents
        if any(part.endswith(".dist-info") for part in parent.parts)
    }
    for parent in sorted(metadata_dirs, key=lambda p: -len(p.parts)):
        try:
            parent.rmdir()
        except FileNotFoundError:
            pass
    _, wheels = parse_lock((directory / "requirements.txt").read_bytes())
    subset = work / "repair-requirements.txt"
    subset.write_text("".join(wheels[n].requirement() + "\n" for n in targets))
    cmd = pip(
        work,
        "install",
        "--force-reinstall",
        "--ignore-installed",
        "--no-compile",
        "--no-deps",
        "--no-index",
        "--find-links",
        directory,
        "--require-hashes",
        "--only-binary=:all:",
        "--prefix",
        PREFIX,
        "-r",
        subset,
    )
    run_stage(cmd, cwd=root, env=pip_env(), locks=locks)
    final = inspect(work, directory)
    if final["repair"]:
        raise ValueError(f"repaired wheel verification failed for {final['repair']}")
    evidence = work / ("recovered-" + uuid.uuid4().hex)
    evidence.mkdir()
    shutil.copyfile(directory / "requirements.txt", evidence / "requirements.txt")
    report = evidence / "runtime.json"
    report.write_text(json.dumps(final))
    subprocess.run(isolated(work, "verify", report), check=True)
    (PREFIX / PENDING).unlink()
    fsync(PREFIX)
    shutil.rmtree(directory)
    fsync(PREFIX)


def prepare_runtime(root, work, run_stage):
    prefix = Path(sys.prefix).resolve()
    with entry_gate(prefix) as gate:
        fd = open_usage(prefix, fcntl.LOCK_SH)
        try:
            recovery = read_journal(prefix, fd)
            if not recovery:
                download(root, work)
                state = inspect(work, work)
            if recovery or state["repair"]:
                os.close(fd)
                fd = None
                try:
                    fd = open_usage(prefix, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError as exc:
                    raise RuntimeError(
                        "venv in use. Stop its readers before repairing packages"
                    ) from exc
                check_identity(gate, prefix / "pyvenv.cfg")
                recovery = read_journal(prefix, fd)
                if recovery:
                    apply_journal(root, work, recovery, (gate, fd), run_stage)
                    download(root, work)
                state = inspect(work, work)
                if state["repair"]:
                    create_journal(work, prefix, fd, state)
                    journal = read_journal(prefix, fd)
                    apply_journal(root, work, journal, (gate, fd), run_stage)
                os.close(fd)
                fd = None
                fd = open_usage(prefix, fcntl.LOCK_SH)
            check_identity(gate, prefix / "pyvenv.cfg")
            check_identity(fd, prefix)
            check_clean(prefix)
            state = inspect(work, work)
            if state["repair"]:
                raise ValueError(f"unverified runtime: {state['repair']}")
            report = work / "runtime.json"
            report.write_text(json.dumps(state, sort_keys=True))
            subprocess.run(isolated(work, "verify", report), check=True)
            return fd
        except BaseException:
            if fd is not None:
                os.close(fd)
            raise
