"""Bind trusted observation filters and route synchronous file evaluations."""

from __future__ import annotations

import asyncio
import hashlib
import inspect
import json
import os
import socket
import subprocess
import sys
import threading
import tomllib
from functools import partial, partialmethod
from multiprocessing.connection import Connection
from pathlib import Path
from types import (
    BuiltinFunctionType,
    ClassMethodDescriptorType,
    FunctionType,
    MethodType,
    MethodWrapperType,
    WrapperDescriptorType,
)
from uuid import uuid4

from . import hooks
from .audit import canonical

# User code may raise SystemExit at import, introspection, construction or evaluation.
# KeyboardInterrupt and cancellation retain their process-level meaning.
_PLUGIN_FAILURE = (Exception, SystemExit)


class HookError(ValueError):
    """Public diagnostic carrying only host-selected stage and reason labels."""

    def __init__(self, stage, category, actor_id=None):
        self.stage = stage
        self.category = category
        self.actor_id = actor_id
        super().__init__(f"observation filter {stage}: {category}")


class _AsyncOrGenerator(TypeError):
    pass


def _descriptor_value(descriptor, instance, owner):
    get = getattr(type(descriptor), "__get__", None)
    return get(descriptor, instance, owner) if get else descriptor


def _constructor(cls):
    # Like inspect.signature, prefer the metaclass call, then the closest
    # Python __new__ or __init__. Let inspect handle builtin constructors.
    def python_method(method):
        # @warnings.deprecated, for example, wraps the inherited object.__new__.
        unwrapped = inspect.unwrap(method, stop=lambda f: hasattr(f, "__signature__"))
        builtin = (
            BuiltinFunctionType,
            ClassMethodDescriptorType,
            MethodWrapperType,
            WrapperDescriptorType,
        )
        return None if isinstance(unwrapped, builtin) else method

    call = python_method(inspect.getattr_static(type(cls), "__call__"))
    if call is not None:
        return _descriptor_value(call, cls, type(cls))
    new = python_method(cls.__new__)
    init = python_method(inspect.getattr_static(cls, "__init__"))
    for base in cls.__mro__:
        if new is not None and "__new__" in vars(base):
            return partial(new, cls)
        if init is not None and "__init__" in vars(base):
            return _descriptor_value(init, cls, type(cls))
    return cls


def _arity_target(target):
    # Even annotationlib's STRING format can run annotation expressions.
    # Inspect the same parameter layout and defaults on an annotation-free
    # function, preserving the receiver and partial arguments for signature.bind.
    if inspect.ismethod(target):
        return MethodType(_arity_target(target.__func__), target.__self__)
    if getattr(target, "__signature__", None) is not None:
        return target
    if hasattr(target, "__wrapped__"):
        wrapped = inspect.unwrap(target, stop=lambda f: hasattr(f, "__signature__"))
        if wrapped is not target:
            return _arity_target(wrapped)
    if inspect.isfunction(target):
        method = getattr(target, "__partialmethod__", None)
        if not isinstance(method, partialmethod) and getattr(target, "__text_signature__", None):
            # inspect parses the published signature before it reads annotations.
            return target
        shape = FunctionType(
            target.__code__,
            target.__globals__,
            target.__name__,
            target.__defaults__,
            target.__closure__,
            kwdefaults=target.__kwdefaults__,
        )
        # partialmethod generates a wrapper with an explicit description of
        # its bound arguments when it wraps a non-descriptor callable.
        if isinstance(method, partialmethod):
            shape.__partialmethod__ = partialmethod(
                _arity_target(method.func), *method.args, **method.keywords
            )
        return shape
    if isinstance(target, partial):
        return partial(_arity_target(target.func), *target.args, **target.keywords)
    if inspect.isclass(target):
        constructor = _constructor(target)
        return target if constructor is target else _arity_target(constructor)
    if callable(target) and not inspect.isroutine(target):
        if getattr(target, "__text_signature__", None):
            return target
        method = inspect.getattr_static(type(target), "__call__")
        return _arity_target(_descriptor_value(method, target, type(target)))
    return target


def _signature(target, *arguments):
    implementation = target.func if isinstance(target, partial) else target
    method = getattr(implementation, "__partialmethod__", None)
    if isinstance(method, partialmethod):
        implementation = method.func
    if not inspect.isroutine(implementation) and not inspect.isclass(implementation):
        implementation = type(implementation).__call__
    for fn in (target, inspect.unwrap(implementation)):
        if any(
            test(fn)
            for test in (
                inspect.iscoroutinefunction,
                inspect.isgeneratorfunction,
                inspect.isasyncgenfunction,
            )
        ):
            raise _AsyncOrGenerator
    inspect.signature(_arity_target(target)).bind(*arguments)


def _validate_instance_call(owner, instance=None):
    # Special-method lookup uses the type's MRO, bypassing instance attributes
    # and the metaclass __call__ used to construct the actor.
    method = next(cls.__dict__["__call__"] for cls in owner.__mro__ if "__call__" in cls.__dict__)
    get = getattr(type(method), "__get__", None)
    if get is not None:
        if instance is None:
            underlying = method.func if type(method) is partialmethod else method
            if type(underlying) not in {FunctionType, staticmethod, classmethod, partial}:
                # A user descriptor may need initialized actor state. Bind it on
                # the actual instance during startup, before simulated time starts.
                return
            instance = object()
        method = get(method, instance, owner)
    _signature(method, {})


def _validate(definition):
    if not (inspect.isfunction(definition) or inspect.isclass(definition)):
        raise HookError("configuration", "expected_function_or_class")
    try:
        if inspect.isfunction(definition):
            _signature(definition, {})
        else:
            _signature(definition)
            _validate_instance_call(definition)
    except _AsyncOrGenerator:
        raise HookError("configuration", "asynchronous_or_generator_callable") from None
    except _PLUGIN_FAILURE:
        raise HookError("configuration", "incompatible_signature") from None


def _source_identity(definition):
    try:
        path = inspect.getsourcefile(definition)
        source_hash = hashlib.sha256(Path(path).read_bytes()).hexdigest() if path else None
    except _PLUGIN_FAILURE:
        source_hash = None
    return {
        "kind": "class" if inspect.isclass(definition) else "function",
        "entry": definition.__module__ or "<unavailable>",
        "qualname": definition.__qualname__,
        "sha256": source_hash,
        "provenance": "source_file" if source_hash else "unavailable",
    }


def _evaluate(call, observation):
    try:
        result = call(observation)
    except _PLUGIN_FAILURE:
        raise HookError("evaluation", "call_failed") from None
    if type(result) is hooks.Skip:
        return "skip", None
    if type(result) is not hooks.Infer:
        raise HookError("evaluation", "invalid_return")
    if result.view is hooks._omitted:
        return "raw", None
    try:
        text = canonical(result.view)
        text.encode("utf-8", errors="strict")
    except _PLUGIN_FAILURE:
        raise HookError("evaluation", "invalid_json_view") from None
    return "transformed", text


class NativeRun:
    def __init__(self, definition, actor_ids):
        self.calls = {}
        for actor_id in actor_ids:
            try:
                if inspect.isclass(definition):
                    call = definition()
                    _validate_instance_call(type(call), call)
                else:
                    call = definition
                self.calls[actor_id] = call
            except _PLUGIN_FAILURE:
                self.calls.clear()
                raise HookError("construction", "actor_binding_failed", actor_id) from None

    def evaluate(self, actor_id, observation, routing):
        return _evaluate(self.calls[actor_id], observation)

    def close(self):
        self.calls.clear()


class NativeBinding:
    def __init__(self, definition, identity=None):
        _validate(definition)
        self.definition = definition
        self.identity = identity if identity is not None else _source_identity(definition)

    def start(self, run_id, actor_ids):
        return NativeRun(self.definition, actor_ids)


def bind(definition):
    """Keep a direct definition, including unpicklable state, in this interpreter."""
    if definition is None or isinstance(definition, (NativeBinding, FileBinding)):
        return definition
    return NativeBinding(definition)


def _send(connection, value):
    connection.send_bytes(
        json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode(
            "utf-8"
        )
    )


def _receive(connection):
    return json.loads(connection.recv_bytes().decode("utf-8"))


class FileRun:
    def __init__(self, binding, token, run_id):
        self.binding = binding
        self.token = token
        self.run_id = run_id

    def evaluate(self, actor_id, observation, routing):
        route = {"token": self.token, "run": self.run_id, "actor": actor_id, "ids": routing}
        with self.binding.lock:
            result = self.binding._request("evaluation", route, observation)
            try:
                if type(result) is not list or len(result) != 2:
                    raise ValueError
                disposition, text = result
                if disposition == "transformed" and type(text) is str:
                    if canonical(json.loads(text)) != text:
                        raise ValueError
                    text.encode("utf-8")
                elif disposition not in ("raw", "skip") or text is not None:
                    raise ValueError
            except ValueError, TypeError, RecursionError:
                self.binding._stop()
                raise HookError("evaluation", "malformed_reply") from None
            return disposition, text

    def close(self):
        with self.binding.lock:
            if self.token in self.binding.active:
                try:
                    self.binding._request("release", {"token": self.token}, None)
                except HookError:
                    self.binding._stop()
                finally:
                    self.binding.active.discard(self.token)


class FileBinding:
    """One interpreter per operator-selected file, shared across the server's runs."""

    def __init__(self, path, usage_fd):
        self.path = path
        self.usage_fd = usage_fd
        self.lock = threading.RLock()
        self.identity = None
        self.process = None
        self.connection = None
        self.sequence = 0
        self.active = set()
        self.closed = False
        self._launch()

    def _launch(self):
        owner, child = socket.socketpair()
        worker = Path(__file__).with_name("_hook_child.py").resolve()
        try:
            child_fd = child.fileno()
            descriptors = (child_fd,) if self.usage_fd is None else (child_fd, self.usage_fd)
            self.process = subprocess.Popen(
                [
                    sys.executable,
                    "-I",
                    "-S",
                    str(worker),
                    str(child_fd),
                    str(-1 if self.usage_fd is None else self.usage_fd),
                    str(os.getpid()),
                    sys.prefix,
                    str(self.path),
                ],
                pass_fds=descriptors,
                start_new_session=True,
            )
            child.close()
            self.connection = Connection(owner.detach())
            identity = self._request("configuration", {}, None)
            if (
                type(identity) is not dict
                or identity.keys() != {"kind", "entry", "qualname", "sha256", "provenance"}
                or identity["kind"] not in ("function", "class")
                or identity["entry"] != str(self.path)
                or type(identity["qualname"]) is not str
                or identity["provenance"] != "entry_bytes"
                or type(identity["sha256"]) is not str
                or len(identity["sha256"]) != 64
                or any(ch not in "0123456789abcdef" for ch in identity["sha256"])
            ):
                raise HookError("configuration", "malformed_reply")
            if self.identity is not None and self.identity != identity:
                raise HookError("configuration", "entry_identity_changed")
            self.identity = identity
        except BaseException:
            self._stop()
            raise
        finally:
            owner.close()
            child.close()

    def _request(self, stage, route, payload):
        if self.connection is None:
            raise HookError(stage, "channel_lost")
        self.sequence += 1
        envelope = {"sequence": self.sequence, "stage": stage, "route": route}
        try:
            _send(self.connection, {**envelope, "payload": payload})
            reply = _receive(self.connection)
            if (
                type(reply) is not dict
                or reply.keys() != envelope.keys() | {"status", "payload"}
                or any(reply[k] != v for k, v in envelope.items())
            ):
                raise ValueError
            status, value = reply["status"], reply["payload"]
            if status == "error":
                categories = {
                    "configuration": {
                        "entry_unreadable",
                        "entry_import_failed",
                        "expected_one_local_registration",
                        "expected_function_or_class",
                        "asynchronous_or_generator_callable",
                        "incompatible_signature",
                        "interpreter_origin_mismatch",
                    },
                    "construction": {"actor_binding_failed"},
                    "evaluation": {"call_failed", "invalid_return", "invalid_json_view"},
                }
                if (
                    type(value) is not list
                    or len(value) != 2
                    or value[0] not in categories.get(stage, ())
                    or value[1] is not None
                    and (stage != "construction" or value[1] not in payload)
                ):
                    raise ValueError
                raise HookError(stage, *value)
            if status == "interrupt":
                raise KeyboardInterrupt
            if status == "cancel":
                raise asyncio.CancelledError
            if status != "ok":
                raise ValueError
            return value
        except HookError:
            raise
        except EOFError, OSError:
            self._stop()
            raise HookError(stage, "channel_lost") from None
        except ValueError, TypeError, KeyError, RecursionError:
            self._stop()
            raise HookError(stage, "malformed_reply") from None
        except BaseException:
            # The pending call must never be reused after an interrupt.
            self._stop()
            raise

    def start(self, run_id, actor_ids):
        with self.lock:
            if self.closed:
                raise HookError("construction", "binding_closed")
            if self.process is None or self.process.poll() is not None:
                self._stop()
                self._launch()
            token = uuid4().hex
            self._request("construction", {"run": run_id, "token": token}, list(actor_ids))
            self.active.add(token)
            return FileRun(self, token, run_id)

    def _stop(self):
        if self.connection is not None:
            self.connection.close()
            self.connection = None
        if self.process is not None:
            self.process.kill()
            self.process.wait()
            self.process = None
        self.active.clear()

    def close(self):
        with self.lock:
            try:
                if self.connection is not None:
                    self._request("shutdown", {}, None)
                    self.process.wait()
            except HookError:
                pass
            finally:
                self._stop()
                self.closed = True


def load_experiment(path, *, usage_fd=None):
    """Resolve caller-relative TOML, then import its one local decorated definition."""
    if path is None:
        return None
    try:
        if not os.fspath(path).strip():
            raise HookError("configuration", "empty_experiment_path")
        config = Path(path).resolve(strict=True)
        with config.open("rb") as stream:
            document = tomllib.load(stream)
        file = document.get("filter", {}).get("file")
        if type(file) is not str or not file.strip():
            raise HookError("configuration", "expected_filter_file")
        entry = config.parent / file
        if entry.suffix != ".py" or not entry.is_file():
            raise HookError("configuration", "expected_python_file")
        entry = entry.resolve(strict=True)
        if entry.suffix != ".py":
            raise HookError("configuration", "expected_python_file")
    except HookError:
        raise
    except _PLUGIN_FAILURE:
        raise HookError("configuration", "unreadable_or_invalid_toml") from None
    if usage_fd is None:
        from .venv_lease import acquire_reader

        usage_fd = acquire_reader()
    try:
        return FileBinding(entry, usage_fd)
    except OSError:
        raise HookError("configuration", "child_start_failed") from None
