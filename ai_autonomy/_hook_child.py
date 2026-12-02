"""Isolated file-binding interpreter, invoked by absolute path with -I -S."""

from __future__ import annotations

import asyncio
import ctypes
import hashlib
import importlib.util
import inspect
import os
import signal
import site
import sys
import threading
import time
from importlib.machinery import ModuleSpec
from multiprocessing.connection import Connection
from pathlib import Path
from types import ModuleType
from uuid import uuid4


def _parent_lifetime(parent):
    if sys.platform == "linux":
        # Set the death signal, then close the fork/prctl race before loading Python.
        if ctypes.CDLL(None, use_errno=True).prctl(1, signal.SIGKILL, 0, 0, 0) != 0:
            raise OSError(ctypes.get_errno(), "PR_SET_PDEATHSIG")
    else:

        def watch():
            while os.getppid() == parent:
                time.sleep(0.1)
            os._exit(1)

        threading.Thread(target=watch, daemon=True).start()
    if os.getppid() != parent:
        os._exit(1)


def _release_package(name):
    for key in tuple(sys.modules):
        if key == name or key.startswith(name + "."):
            del sys.modules[key]


def _load_entry(path, package_name):
    from ai_autonomy import hooks
    from ai_autonomy.hook_binding import _PLUGIN_FAILURE, HookError, NativeBinding

    try:
        source = path.read_bytes()
    except OSError:
        raise HookError("configuration", "entry_unreadable") from None
    package = ModuleType(package_name)
    package.__path__ = [str(path.parent)]
    package.__spec__ = ModuleSpec(package_name, loader=None, is_package=True)
    package.__spec__.submodule_search_locations = package.__path__
    sys.modules[package_name] = package

    leaf = path.stem if path.stem.isidentifier() else f"_entry_{uuid4().hex}"
    name = package_name if path.name == "__init__.py" else f"{package_name}.{leaf}"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    collected = []
    token = hooks._collector.set(collected)
    try:
        exec(compile(source, str(path), "exec", dont_inherit=True), module.__dict__)  # noqa: S102 -- operator-selected Python
    except _PLUGIN_FAILURE:
        raise HookError("configuration", "entry_import_failed") from None
    finally:
        hooks._collector.reset(token)
    local = {id(obj): obj for obj in collected if getattr(obj, "__module__", None) == name}
    if len(local) != 1:
        raise HookError("configuration", "expected_one_local_registration")
    definition = next(iter(local.values()))
    return NativeBinding(
        definition,
        {
            "kind": "class" if inspect.isclass(definition) else "function",
            "entry": str(path),
            "qualname": definition.__qualname__,
            "sha256": hashlib.sha256(source).hexdigest(),
            "provenance": "entry_bytes",
        },
    )


def main():
    fd, usage_fd, parent, prefix, entry = sys.argv[1:]
    _parent_lifetime(int(parent))
    if int(usage_fd) >= 0:
        os.set_inheritable(int(usage_fd), False)
    checkout = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(checkout))
    from ai_autonomy import hooks
    from ai_autonomy.hook_binding import _PLUGIN_FAILURE, HookError, _receive, _send

    channel = Connection(int(fd))
    os.set_inheritable(channel.fileno(), False)
    package_name = "_ai_autonomy_experiment_" + uuid4().hex
    runs = {}
    binding = None
    try:
        while True:
            request = _receive(channel)
            payload = request.pop("payload")
            stage, route = request["stage"], request["route"]
            status = "ok"
            value = None
            try:
                if stage == "configuration":
                    # Site startup is deliberately restricted to the research interpreter.
                    site.main()
                    if (
                        Path(sys.prefix).resolve() != Path(prefix).resolve()
                        or Path(hooks.__file__).resolve() != checkout / "ai_autonomy/hooks.py"
                        or sys.modules.get("ai_autonomy.hooks") is not hooks
                    ):
                        raise HookError(stage, "interpreter_origin_mismatch")
                    binding = _load_entry(Path(entry), package_name)
                    value = binding.identity
                elif stage == "construction":
                    runs[route["token"]] = binding.start(route["run"], payload)
                elif stage == "release":
                    runs.pop(route["token"]).close()
                elif stage == "evaluation":
                    value = runs[route["token"]].evaluate(route["actor"], payload, route["ids"])
                elif stage == "shutdown":
                    for run in runs.values():
                        run.close()
                    runs.clear()
                    binding = None
                    _release_package(package_name)
                else:
                    return
            except HookError as exc:
                status, value = "error", [exc.category, exc.actor_id]
            except KeyboardInterrupt:
                status = "interrupt"
            except asyncio.CancelledError:
                status = "cancel"
            except _PLUGIN_FAILURE:
                # Unexpected internal errors and plugin import tricks break the channel.
                # Never copy plugin exception text or a traceback into public diagnostics.
                return
            _send(channel, {**request, "status": status, "payload": value})
            if stage == "shutdown" or stage == "configuration" and status != "ok":
                return
    except EOFError, OSError:
        return
    finally:
        _release_package(package_name)
        channel.close()


if __name__ == "__main__":
    main()
    os._exit(0)
