"""Preserve unclaimed pip metadata temporaries when retiring an obsolete dist-info."""

import os
import re
import stat
from pathlib import Path

from .runtime_lock import hash_file


def fsync(path):
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _inode(path):
    info = path.lstat()
    return [info.st_dev, info.st_ino]


def _pip_temporary(path):
    # pip's adjacent NamedTemporaryFile uses the target basename, eight
    # tempfile characters and ".tmp". Interruption can leave a partial write.
    match = re.fullmatch(r"(INSTALLER|METADATA|RECORD)[a-z0-9_]{8}\.tmp", path.name)
    if not match or not path.parent.name.endswith(".dist-info"):
        return False
    with path.open("rb") as candidate:
        if match[1] == "INSTALLER":
            return b"pip\n".startswith(candidate.read(5))
        target = path.with_name(match[1])
        if target.is_symlink() or not target.is_file():
            return False
        with target.open("rb") as installed:
            while block := candidate.read(65536):
                if installed.read(len(block)) != block:
                    return False
    return True


def plan_retention(prefix, journal_id, extras, claimed):
    """Seal source identities and reserve empty private destinations before any install."""
    from .wheel_inventory import confined, scheme

    libraries = {Path(scheme()[key]) for key in ("purelib", "platlib")}
    files = {}
    for path in sorted(extras):
        rel = confined(path)
        if rel in claimed:
            raise ValueError(f"package ownership conflict in obsolete metadata: {path}")
        if path.parent.parent not in libraries or not _pip_temporary(path):
            raise ValueError(f"unowned content in obsolete package metadata: {path}")
        fsync(path)
        fsync(path.parent)
        files[rel] = {"inode": _inode(path), "sha256": hash_file(path)}
    # A valid-looking file may belong to an operator. Preserve its inode and
    # bytes under its original metadata directory name, on the same filesystem.
    roots = {}
    for rel, record in files.items():
        source = prefix / rel
        base = source.parent.parent
        if base not in roots:
            root = base / (".ai-autonomy-retained-" + journal_id)
            root.mkdir(mode=0o700)
            roots[base] = root
            fsync(base)
        directory = roots[base] / source.parent.name
        directory.mkdir(mode=0o700, exist_ok=True)
        fsync(directory)
        fsync(roots[base])
        record["directory_inode"] = _inode(directory)
        record["destination"] = str((directory / source.name).relative_to(prefix))
    return files


def retain_metadata(prefix, files, extras, claimed):
    """Authenticate both sides of every move before resuming the sealed transaction."""
    unexpected = extras - {prefix / rel for rel in files}
    if unexpected:
        raise ValueError(f"unowned content in obsolete package metadata: {min(unexpected)}")
    pending = []
    for rel, record in files.items():
        original = prefix / rel
        retained = prefix / record["destination"]
        if (
            rel in claimed
            or record["destination"] in claimed
            or not original.is_relative_to(prefix)
            or not retained.is_relative_to(prefix)
            or retained.resolve() != retained
            or original.resolve() != original
            or _inode(retained.parent) != record["directory_inode"]
        ):
            raise ValueError(f"metadata retention ownership or directory changed: {original}")
        existing = [p for p in (original, retained) if p.exists()]
        if not existing or any(
            not stat.S_ISREG(p.lstat().st_mode)
            or _inode(p) != record["inode"]
            or p.stat().st_nlink != len(existing)
            or hash_file(p) != record["sha256"]
            for p in existing
        ):
            raise ValueError(f"metadata retention identity changed: {original} -> {retained}")
        if original in existing:
            pending.append((original, retained, retained in existing))
    for original, retained, linked in pending:
        # link() cannot overwrite a destination. Either one or both names may
        # exist on retry. The retained link is durable before removing the old one.
        if not linked:
            os.link(original, retained, follow_symlinks=False)
        fsync(retained)
        fsync(retained.parent)
        original.unlink()
        fsync(original.parent)
    for rel, record in files.items():
        print(
            f"Retained unclaimed metadata {prefix / rel} at {prefix / record['destination']}",
            flush=True,
        )
