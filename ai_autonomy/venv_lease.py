"""Coordinate readers and package writers across checkouts on a local Linux venv."""

import fcntl
import os
import sys
from contextlib import contextmanager
from pathlib import Path

PENDING = ".ai-autonomy-repair.json"
_reader = None


class VenvIdentityChanged(RuntimeError):
    """The selected venv path was replaced during entry."""


def identity(fd):
    stat = os.fstat(fd)
    return stat.st_dev, stat.st_ino


def check_identity(fd, path):
    try:
        stat = path.stat()
    except (FileNotFoundError, NotADirectoryError) as exc:
        raise VenvIdentityChanged(f"venv path disappeared at {path}") from exc
    if identity(fd) != (stat.st_dev, stat.st_ino):
        raise VenvIdentityChanged(f"venv identity changed at {path}")


@contextmanager
def entry_gate(prefix):
    gate = os.open(prefix / "pyvenv.cfg", os.O_RDONLY)
    try:
        fcntl.flock(gate, fcntl.LOCK_EX)
        check_identity(gate, prefix / "pyvenv.cfg")
        yield gate
    finally:
        os.close(gate)


def open_usage(prefix, mode):
    fd = os.open(prefix, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, mode)
        check_identity(fd, prefix)
        return fd
    except BaseException:
        os.close(fd)
        raise


def check_clean(prefix):
    try:
        (prefix / PENDING).lstat()
    except FileNotFoundError:
        return
    with (prefix / PENDING).open("rb"):
        pass
    raise RuntimeError(f"pending package repair in {prefix}. Run start.py to recover")


def reader_fd():
    return _reader


def acquire_reader():
    global _reader
    if _reader is not None or sys.prefix == sys.base_prefix:
        return _reader
    prefix = Path(sys.prefix).resolve()
    inherited = os.environ.pop("AI_AUTONOMY_USAGE_FD", None)
    if inherited is not None:
        # Keep the same open-file description across exec. Taking the gate here
        # can deadlock when a competing launcher already holds it.
        fd = int(inherited)
        check_identity(fd, prefix)
        fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        os.set_inheritable(fd, False)
        check_clean(prefix)
        _reader = fd
        return fd
    with entry_gate(prefix) as gate:
        fd = open_usage(prefix, fcntl.LOCK_SH)
        try:
            check_identity(gate, prefix / "pyvenv.cfg")
            check_clean(prefix)
        except BaseException:
            os.close(fd)
            raise
        _reader = fd
    return fd
