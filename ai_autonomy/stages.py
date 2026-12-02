"""Keep Linux resource locks until a mutating command's whole process tree drains."""

from __future__ import annotations

import ctypes
import os
import select
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

STOP_SIGNALS = {signal.SIGINT, signal.SIGTERM}


class LaunchInterrupted(SystemExit):
    pass


def _interrupt(number, frame):
    # Raise only once. Cleanup code may need to wait for a stubborn descendant.
    for sig in STOP_SIGNALS:
        signal.signal(sig, signal.SIG_IGN)
    raise LaunchInterrupted(128 + number)


def supervise_signals():
    for sig in STOP_SIGNALS:
        signal.signal(sig, _interrupt)


def _children():
    path = Path(f"/proc/self/task/{os.getpid()}/children")
    return [int(pid) for pid in path.read_text().split()]


def _signal_children(group, sig):
    try:
        os.killpg(group, sig)
    except ProcessLookupError:
        pass
    # setsid() escapes a process group but does not escape the subreaper.
    for pid in _children():
        try:
            os.kill(pid, sig)
        except ProcessLookupError:
            pass


def _drain(worker, control):
    result = None
    stopping = None
    while True:
        try:
            pid, status = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            return result if result is not None and result >= 0 else 1
        if pid:
            if pid == worker.pid:
                result = worker.returncode = os.waitstatus_to_exitcode(status)
            continue
        if stopping is None:
            if result is None and not select.select([control], [], [], 0.05)[0]:
                continue
            stopping = time.monotonic()
        hard = time.monotonic() - stopping >= 0.5
        _signal_children(worker.pid, signal.SIGKILL if hard else signal.SIGTERM)
        time.sleep(0.025)


def _guardian(control, cmd, cwd, env, locks):
    os.setsid()
    # Do not retain the launcher's pipe ends, unrelated locks or files in the
    # independent supervisor. The listed locks reference the original flock.
    retained = {0, 1, 2, control.fileno(), *locks}
    for name in os.listdir("/proc/self/fd"):
        fd = int(name)
        if fd not in retained:
            try:
                os.close(fd)
            except OSError:
                pass
    for sig in STOP_SIGNALS:
        signal.signal(sig, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, STOP_SIGNALS)
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(36, 1, 0, 0, 0) != 0:  # PR_SET_CHILD_SUBREAPER
        raise OSError(ctypes.get_errno(), "could not establish stage subreaper")
    control.sendall(b"R")
    if control.recv(1) != b"G":
        return 1
    worker = subprocess.Popen(cmd, cwd=cwd, env=env, close_fds=True, process_group=0)
    try:
        return _drain(worker, control)
    except BaseException:
        # Never release a stage lock while adopted descendants survive.
        while True:
            try:
                _signal_children(worker.pid, signal.SIGKILL)
                os.waitpid(-1, 0)
            except ChildProcessError:
                break
        raise


def run_stage(cmd, *, cwd, env, locks):
    """Execute with the supplied locked descriptions held across parent loss."""
    parent, child = socket.socketpair()
    previous = signal.pthread_sigmask(signal.SIG_BLOCK, STOP_SIGNALS)
    pid = None
    try:
        pid = os.fork()
        if pid == 0:
            parent.close()
            try:
                code = _guardian(child, cmd, cwd, env, locks)
            except BaseException as exc:  # noqa: BLE001 -- independent supervisor exits here
                print(f"stage guardian failed: {exc}", file=sys.stderr, flush=True)
                code = 1
            os._exit(code)
        child.close()
        signal.pthread_sigmask(signal.SIG_SETMASK, previous)
        if parent.recv(1) != b"R":
            raise RuntimeError("stage guardian failed before command startup")
        parent.sendall(b"G")
        # EOF signals that the guardian has finished and closed its descriptors.
        parent.recv(1)
        _, status = os.waitpid(pid, 0)
        pid = None
        if os.waitstatus_to_exitcode(status):
            raise subprocess.CalledProcessError(os.waitstatus_to_exitcode(status), cmd)
    finally:
        signal.pthread_sigmask(signal.SIG_BLOCK, STOP_SIGNALS)
        parent.close()
        child.close()
        if pid:
            try:
                os.waitpid(pid, 0)
            except ChildProcessError:
                pass
        signal.pthread_sigmask(signal.SIG_SETMASK, previous)
