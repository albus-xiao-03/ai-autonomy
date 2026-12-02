"""Entry shim executed by the selected interpreter with -I -S and a private pycache."""

import signal
import sys
from pathlib import Path

if __name__ == "__main__":
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGTERM, signal.SIGINT})

import importlib
import importlib.util
import json
import runpy
import sysconfig

ROOT = Path(__file__).resolve().parents[1]


def verify_modules(report):
    import hashlib

    from ai_autonomy.runtime_lock import parse_lock
    from ai_autonomy.wheel_inventory import PREFIX

    work = Path(report).parent
    state = json.loads(Path(report).read_text())
    modules = state["modules"]
    tops = {n.split(".")[0] for n in modules}
    if tops.intersection(sys.modules):
        raise ValueError(
            f"unexpected preloaded runtime modules: {sorted(tops.intersection(sys.modules))}"
        )
    files = {str(PREFIX / f) for paths in state["destinations"].values() for f in paths}
    directories = {str(parent) for f in files for parent in Path(f).parents}

    def verify_origin(name, spec):
        if spec is None:
            raise ValueError(f"missing module {name}")
        if spec.origin not in files and spec.origin is not None:
            raise ValueError(f"unexpected origin for {name}: {spec.origin}")
        if any(
            str(Path(p).resolve()) not in directories for p in spec.submodule_search_locations or ()
        ):
            raise ValueError(f"unexpected package location for {name}")
        return spec.origin or list(spec.submodule_search_locations)

    for top in sorted(tops):
        verify_origin(top, importlib.util.find_spec(top))
    for name in modules:
        importlib.import_module(name)
    origins = {
        n: verify_origin(n, m.__spec__)
        for n, m in sys.modules.copy().items()
        if m is not None and n.split(".")[0] in tops and m.__spec__ is not None
    }
    _, wheels = parse_lock((work / "requirements.txt").read_bytes())
    print(
        json.dumps(
            {
                "runtime_wheels": {n: w.digest for n, w in wheels.items()},
                "module_origins": {n: origins[n] for n in modules},
                "checkout": str(ROOT),
                "checkout_entry_sha256": hashlib.sha256(
                    (ROOT / "ai_autonomy/__main__.py").read_bytes()
                ).hexdigest(),
            }
        ),
        flush=True,
    )


def main():
    if not (sys.flags.isolated and sys.flags.no_site and sys.pycache_prefix):
        raise RuntimeError("runtime shim requires isolated site-free startup and private bytecode")
    sys.dont_write_bytecode = True
    libraries = list(dict.fromkeys(sysconfig.get_path(key) for key in ("purelib", "platlib")))
    sys.path.extend([str(ROOT), *libraries])
    mode, *args = sys.argv[1:]
    if mode == "pip":
        sys.argv = ["pip", *args]
        runpy.run_module("pip", run_name="__main__")
        return
    if mode in ("serve", "verify"):
        if mode == "serve":
            from ai_autonomy.venv_lease import acquire_reader

            acquire_reader()
        verify_modules(args[0])
        if mode == "serve":
            sys.argv = ["ai_autonomy", "serve", *args[1:]]
            runpy.run_module("ai_autonomy", run_name="__main__", alter_sys=True)
        return
    if mode == "inspect":
        from ai_autonomy.runtime_lock import hash_file, parse_lock, parser_lock
        from ai_autonomy.wheel_inventory import inspect

        folder, result, environment = map(Path, args)
        _, wheels = parse_lock((folder / "requirements.txt").read_bytes())
        parser = parser_lock((folder / "requirements-launcher.txt").read_bytes())
        parser_path = folder / parser.filename
        if hash_file(parser_path) != parser.digest:
            raise ValueError(f"parser integrity: expected {parser.filename} {parser.digest}")
        sys.path.insert(0, str(parser_path))
        import packaging

        if not packaging.__file__.startswith(str(parser_path) + "/"):
            raise ValueError("unexpected requirements parser")
        state = folder / "inventory.json"
        saved = json.loads(state.read_text()) if state.exists() else None
        # Base metadata paths were collected at trusted operator startup.
        inherited = json.loads(environment.read_text())
        plan = inspect(wheels, folder, inherited, saved)
        result.write_text(json.dumps(plan, sort_keys=True))
        return
    raise ValueError(f"unknown runtime shim mode {mode}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, KeyError, ImportError) as exc:
        sys.exit(f"runtime {sys.argv[1]}: {exc}")
