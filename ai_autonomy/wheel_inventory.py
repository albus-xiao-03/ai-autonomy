"""Inspect authenticated wheel payload, installation ownership and repair destinations."""

import os
import sys
import sysconfig
from collections import defaultdict
from configparser import ConfigParser
from email.parser import BytesParser
from hashlib import sha256
from importlib import machinery, metadata
from pathlib import Path
from zipfile import ZipFile

from .dependency_projection import distribution, project
from .runtime_lock import hash_file, normalized

PREFIX = Path(sys.prefix).resolve()
IMPORT_SUFFIXES = sorted(machinery.all_suffixes(), key=len, reverse=True)


def scheme():
    return {
        k: str(Path(sysconfig.get_path(k)).resolve())
        for k in ("purelib", "platlib", "scripts", "data")
    }


def confined(path):
    path = Path(os.path.abspath(path))
    if path == PREFIX or not path.is_relative_to(PREFIX) or path.resolve() != path:
        raise ValueError(f"unsafe installation path {path}")
    if path.exists() and (not path.is_file() or path.stat().st_nlink != 1):
        raise ValueError(f"unsafe package replacement {path}")
    return str(path.relative_to(PREFIX))


def payload(wheel, folder):
    from packaging.tags import sys_tags
    from packaging.utils import parse_wheel_filename

    path = folder / wheel.filename
    if hash_file(path) != wheel.digest:
        raise ValueError(f"integrity failure: expected {wheel.filename} sha256 {wheel.digest}")
    name, version, _, tags = parse_wheel_filename(path.name)
    if name != wheel.name or str(version) != wheel.version or tags.isdisjoint(sys_tags()):
        raise ValueError(f"incompatible wheel {path.name}")
    paths = scheme()
    files = {}
    modules = set()
    with ZipFile(path) as archive:
        (info,) = {n.split("/")[0] for n in archive.namelist() if n.endswith(".dist-info/WHEEL")}
        headers = BytesParser().parsebytes(archive.read(info + "/WHEEL"))
        meta = BytesParser().parsebytes(archive.read(info + "/METADATA"))
        if normalized(meta["Name"]) != name or meta["Version"] != wheel.version:
            raise ValueError(f"incorrect wheel metadata in {path.name}")
        base = "purelib" if headers["Root-Is-Purelib"].lower() == "true" else "platlib"
        for member in archive.infolist():
            if member.is_dir():
                continue
            parts = Path(member.filename).parts
            if not parts or ".." in parts or Path(member.filename).is_absolute():
                raise ValueError("invalid archive member")
            if parts[0].endswith(".data"):
                target = Path(paths[parts[1]]).joinpath(*parts[2:])
            else:
                target = Path(paths[base], *parts)
            rel = confined(target)
            if rel in files:
                raise ValueError(f"duplicate wheel member {rel}")
            # pip regenerates RECORD for the installed scheme.
            files[rel] = (
                None
                if member.filename == info + "/RECORD"
                else sha256(archive.read(member)).hexdigest()
            )
            if parts[0] != info and not parts[0].endswith(".data"):
                if len(parts) > 1 and parts[0].isidentifier():
                    modules.add(parts[0])
                elif len(parts) == 1 and parts[0].endswith(".py"):
                    modules.add(parts[0][:-3])
                for suffix in machinery.EXTENSION_SUFFIXES:
                    if member.filename.endswith(suffix):
                        modules.add(member.filename[: -len(suffix)].replace("/", "."))
                        break
        if info + "/entry_points.txt" in archive.namelist():
            parser = ConfigParser(interpolation=None)
            parser.optionxform = str
            parser.read_string(archive.read(info + "/entry_points.txt").decode())
            for group in ("console_scripts", "gui_scripts"):
                for script in parser[group] if parser.has_section(group) else ():
                    files[confined(Path(paths["scripts"]) / script)] = None
        generated = {
            confined(Path(paths[base], info, f))
            for f in ("INSTALLER", "REQUESTED", "direct_url.json")
        }
    return (
        files,
        generated,
        modules,
        {
            "version": wheel.version,
            "requires": meta.get_all("Requires-Dist") or [],
            "extras": meta.get_all("Provides-Extra") or [],
            "origin": {
                "url": wheel.url,
                "archive_info": {"hashes": {"sha256": wheel.digest}},
            },
        },
    )


def installed(wheels, inherited, saved):
    owners = defaultdict(set)
    local = {}
    visible = {}
    libraries = list(dict.fromkeys(scheme()[key] for key in ("purelib", "platlib")))
    # The resolver shim has no inherited sites on its import path. Read their
    # metadata separately, in normal shadowing order, without executing .pth.
    for dist in metadata.distributions(path=libraries + inherited):
        try:
            name = normalized(dist.metadata["Name"])
        except KeyError, TypeError:
            # pip may have created (or we may have partly removed) dist-info
            # without a METADATA file when the previous installation stopped.
            incomplete = Path(dist._path).resolve()
            authorized = saved and any(
                confined(incomplete / "METADATA")
                in (set(saved["old"][key]) | set(saved["destinations"][key]))
                for key in saved["repair"]
            )
            if authorized:
                continue
            raise ValueError(f"unidentified installed distribution at {incomplete}") from None
        base = Path(dist.locate_file("")).resolve()
        visible.setdefault(name, distribution(dist))
        listed = dist.files
        # Include inherited tools and alternate directory spellings when
        # determining whether a metadata temporary is actually unclaimed.
        for entry in listed or ():
            if entry.name.endswith(".tmp"):
                path = Path(dist.locate_file(entry)).resolve()
                if path.is_relative_to(PREFIX):
                    owners[str(path.relative_to(PREFIX))].add(name)
        if str(base) not in libraries:
            continue
        if name in local:
            raise ValueError(f"ambiguous local providers for {name}")
        if listed is None and name in wheels:
            local[name] = None
            continue
        scripts = (
            {ep.name for ep in dist.entry_points if ep.group in {"gui_scripts", "console_scripts"}}
            if name in wheels
            else set()
        )
        files = set()
        for entry in listed or ():
            path = Path(os.path.abspath(dist.locate_file(entry)))
            if (
                name in wheels
                and not path.is_relative_to(base)
                and (path.parent != Path(scheme()["scripts"]) or path.name not in scripts)
            ):
                raise ValueError(f"unsafe non-library destination claimed by {name}: {path}")
            if path.is_relative_to(PREFIX):
                rel = str(path.relative_to(PREFIX))
                owners[rel].add(name)
                files.add(rel)
            elif name in wheels:
                raise ValueError(f"{name} claims a destination outside the venv")
        local[name] = files
    return local, visible, owners


def module_path(path):
    """Return the import name as a relative path, including package initializers."""
    for suffix in IMPORT_SUFFIXES:
        if path.name.endswith(suffix) and path.name != suffix:
            stem = path.name.removesuffix(suffix)
            return path.parent if stem == "__init__" else path.with_name(stem)
    return None


def verify_import_paths(imports, libraries, targets, known, owners):
    # A regular package owns its whole subtree. A namespace package can share
    # distinct children, but a new initializer or module could replace it.
    packages = set()
    modules = set()
    for target in targets:
        path = PREFIX / target
        for base in libraries:
            if path.is_relative_to(base):
                relative = path.relative_to(base)
                packages.update(relative.parents)
                if module := module_path(relative):
                    modules.add(module)
    packages.discard(Path("."))
    tops = {n.partition(".")[0] for n in imports}
    for base in libraries:
        for top in tops:
            paths = list(base.glob(top + ".*"))
            directory = base / top
            if directory.is_symlink():
                raise ValueError(f"symlinked package directory {directory}")
            if directory.is_dir():
                paths.extend(directory.rglob("*"))
            for path in paths:
                if path.is_symlink():
                    raise ValueError(f"symlinked package content {path}")
                if "__pycache__" in path.parts or path.is_dir() or not path.exists():
                    continue
                rel = confined(path)
                if rel in known:
                    continue
                relative = path.relative_to(base)
                name = module_path(relative) or relative
                parents = set(name.parents)
                if (
                    len(owners.get(rel, ())) != 1
                    or name in packages
                    or name in modules
                    or not parents.intersection(packages)
                    or parents.intersection(modules)
                ):
                    raise ValueError(f"unexpected content in import path: {path}")


def inspect(wheels, folder, inherited, saved=None):
    local, visible, owners = installed(wheels, inherited, saved)
    old, files, generated, proposed = {}, {}, {}, {}
    repair = []
    imports = set()
    for name, wheel in wheels.items():
        files[name], generated[name], roots, proposed[name] = payload(wheel, folder)
        imports.update(roots)
        recorded = local.get(name)
        archived = (
            set(saved["old"][name]) | set(saved["destinations"][name])
            if saved and name in saved["repair"]
            else set()
        )
        if name in local and recorded is None and not archived:
            raise ValueError(f"missing installed file inventory for {name}")
        old[name] = sorted(recorded or ())
        expected = files[name]
        # RECORD can legitimately include __pycache__ for precompiled sources.
        extra = {rel for rel in recorded or () if "__pycache__" not in Path(rel).parts}
        matches = (
            recorded is not None
            and visible[name]["version"] == wheel.version
            and extra <= expected.keys() | generated[name]
        )
        for rel in expected.keys() | generated[name] | set(old[name]) | archived:
            target = PREFIX / rel
            confined(target)
            permitted = owners[rel] <= {name}
            if not permitted or (target.exists() and not (owners[rel] or rel in archived)):
                raise ValueError(f"package ownership conflict for {rel} ({name})")
            if rel in expected:
                matches = matches and (
                    rel in recorded
                    and target.is_file()
                    and (expected[rel] is None or hash_file(target) == expected[rel])
                )
        if not matches:
            repair.append(name)
    destinations = {n: sorted(files[n].keys() | generated[n]) for n in files}
    all_targets = [p for paths in destinations.values() for p in paths]
    if len(all_targets) != len(set(all_targets)):
        raise ValueError("two selected wheels claim the same installation path")
    known = set(all_targets).union(*(paths for paths in old.values()))
    if saved:
        known.update(p for n in saved["repair"] for p in saved["old"][n])
    libraries = {Path(scheme()[key]) for key in ("purelib", "platlib")}
    verify_import_paths(imports, libraries, all_targets, known, owners)
    baseline, conditional = project(visible, proposed, repair, saved and saved["baseline"])
    return {
        "repair": sorted(repair),
        "claimed_metadata_temps": sorted(
            rel
            for rel, names in owners.items()
            if names and rel.endswith(".tmp") and Path(rel).parent.name.endswith(".dist-info")
        ),
        "old": old,
        "destinations": destinations,
        "modules": sorted(imports),
        "baseline": baseline,
        "scheme": scheme(),
        "inherited": inherited,
        "conditional_requirements": conditional,
    }
